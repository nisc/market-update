import asyncio
import json
import os
from typing import Dict, List

from openai import AsyncOpenAI

from src import config


class NewsSummarizer:
    """Two-step AI summarizer: topic creation then story mapping."""

    def __init__(self, api_key: str = None, model: str | None = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or config.DEFAULT_MODEL
        if self.api_key:
            self.client = AsyncOpenAI(api_key=self.api_key)
        else:
            self.client = None

    def summarize(self, news_items: List[Dict[str, str]], stream: bool = True):
        """
        Two-step summarization: Topic Creation generates topics,
        Story Mapping maps stories to topics in parallel.

        Args:
            news_items: List of news dictionaries
            stream: If True, yields progress updates

        Yields/Returns:
            Topic creation chunks, then story mapping progress,
            then final (json, usage)
        """
        if not self.client:
            error_msg = "Error: OPENAI_API_KEY not found."
            if stream:
                yield error_msg, None
                return
            else:
                return error_msg, None

        if not news_items:
            no_news_msg = "No news items to summarize."
            if stream:
                yield no_news_msg, None
                return
            else:
                return no_news_msg, None

        # Step 1: Topic Creation - Generate topic metadata with streaming
        topics_json = ""

        # Get or create event loop for async operations
        try:
            loop = asyncio.get_event_loop()
            print("DEBUG: Got existing event loop")
        except RuntimeError:
            # No event loop exists (e.g., in Streamlit), create one
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            print("DEBUG: Created new event loop")

        # Collect chunks from async generator
        async def _collect_chunks():
            """Collect all chunks from async generator."""
            chunks = []
            async_gen = self._generate_topics_streaming(news_items)
            try:
                async for chunk in async_gen:
                    chunks.append(chunk)
            except StopAsyncIteration:
                pass
            return chunks

        chunks = loop.run_until_complete(_collect_chunks())

        if stream:
            # Stream chunks as they were collected (yield one by one)
            for chunk in chunks:
                topics_json += chunk
                yield chunk, None
        else:
            # Non-streaming: just collect all chunks
            topics_json = "".join(chunks)

        # Parse the topics data
        try:
            topics_data = json.loads(topics_json)
        except json.JSONDecodeError as e:
            error_msg = f"Error parsing topics JSON: {e}"
            if stream:
                yield error_msg, None
                return
            else:
                return error_msg, None

        if "error" in topics_data:
            if stream:
                yield topics_data["error"], None
                return
            else:
                return topics_data["error"], None

        # Step 2: Story Mapping - Map stories to topics in parallel batches
        try:
            print("DEBUG: Starting Story Mapping")

            # Signal to UI that topic creation is done and story mapping begins
            if stream:
                yield "STORY_MAPPING_STARTING", None

            print("DEBUG: About to run story mapping async")
            final_json, total_usage = loop.run_until_complete(
                self._map_stories_to_topics_async(news_items, topics_data, stream)
            )
            print("DEBUG: Story mapping completed")

            if stream:
                yield final_json, total_usage
            else:
                return final_json, total_usage
        except Exception as e:
            error_msg = f"Error in Story Mapping: {e}"
            print(f"DEBUG: {error_msg}")
            import traceback

            traceback.print_exc()
            if stream:
                yield error_msg, None
            else:
                return error_msg, None

    async def _generate_topics_streaming(self, news_items: List[Dict[str, str]]):
        """Topic Creation: Generate topic metadata with streaming."""
        prompt = config.build_topic_prompt(news_items)

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": config.SYSTEM_PROMPT_TOPIC_CREATION,
                    },
                    {"role": "user", "content": prompt},
                ],
                stream=True,
            )

            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    content_chunk = chunk.choices[0].delta.content
                    yield content_chunk

        except Exception as e:
            yield f"Error in topic creation: {e}"

    async def _map_stories_to_topics_async(
        self,
        news_items: List[Dict[str, str]],
        topics_data: Dict,
        stream: bool,
    ):
        """Story Mapping: Map stories to topics using parallel async calls."""
        print(f"DEBUG: Story mapping starting with {len(news_items)} items")

        # Split news items into batches for parallel processing
        # Batch size of 15 balances API limits with parallelism
        batch_size = 15
        batches = [
            news_items[i : i + batch_size]
            for i in range(0, len(news_items), batch_size)
        ]

        print(f"DEBUG: Created {len(batches)} batches")

        # Create async tasks for each batch
        tasks = [
            self._map_batch_to_topics(batch, topics_data["topics"], idx)
            for idx, batch in enumerate(batches)
        ]

        print(f"DEBUG: Created {len(tasks)} tasks, about to gather")

        # Execute all batches in parallel, continue even if some fail
        results = await asyncio.gather(*tasks, return_exceptions=True)

        print(f"DEBUG: Gather completed with {len(results)} results")

        # Aggregate results from all batches
        topic_bullets = {topic["name"]: [] for topic in topics_data["topics"]}
        total_usage = None
        errors = []

        for idx, result in enumerate(results):
            # Handle exceptions from failed batches
            if isinstance(result, Exception):
                error_msg = f"Batch {idx + 1} failed: {result}"
                errors.append(error_msg)
                print(error_msg)
                continue

            # Type guard: result is now a dict (not Exception)
            if not isinstance(result, dict):
                continue

            # Handle API errors returned in result dict
            if "error" in result:
                errors.append(f"Batch {idx + 1}: {result['error']}")
                continue

            # Merge bullets from this batch into topic buckets
            for topic_name, bullets in result.get("bullets", {}).items():
                if topic_name in topic_bullets:
                    topic_bullets[topic_name].extend(bullets)

            # Capture usage from first successful batch
            if result.get("usage") and not total_usage:
                total_usage = result["usage"]

        # Build final JSON
        for topic in topics_data["topics"]:
            topic["bullets"] = topic_bullets.get(topic["name"], [])

        final_json = json.dumps(topics_data, indent=2)

        if errors and stream:
            print(f"Warning: {len(errors)} batches had errors")

        return final_json, total_usage

    async def _map_batch_to_topics(
        self, batch: List[Dict], topics: List[Dict], batch_idx: int
    ) -> Dict:
        """Map a single batch of stories to topics."""
        prompt = config.build_story_mapping_prompt(batch, topics)

        try:
            print(f"DEBUG: Batch {batch_idx} starting API call")

            # Direct async API call
            response = await self.client.chat.completions.create(
                model=self.model,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": config.SYSTEM_PROMPT_STORY_MAPPING,
                    },
                    {"role": "user", "content": prompt},
                ],
                stream=False,
                timeout=60.0,  # 60 second timeout per batch
            )

            print(f"DEBUG: Batch {batch_idx} API call completed")

            result = json.loads(response.choices[0].message.content)
            result["usage"] = response.usage
            return result

        except Exception as e:
            print(f"DEBUG: Batch {batch_idx} error: {e}")
            return {"error": str(e)}
