import json
import os
import re
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from src import components as ui
from src import config
from src import storage
from src import ui_helpers
from src.finance_summarizer.news_fetcher import get_market_news
from src.finance_summarizer.summarizer import NewsSummarizer

# Load environment variables
load_dotenv()


def main():
    # Page config
    st.set_page_config(
        page_title="Market Update",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Load and apply custom CSS
    with open("assets/styles.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

    # Load persisted data if session state is empty
    if "news_data" not in st.session_state:
        loaded_data = storage.load_data()
        if loaded_data:
            # Also restore the saved slider value if available
            if "hours" in loaded_data:
                st.session_state["saved_hours"] = loaded_data["hours"]
            st.session_state["news_data"] = loaded_data
            # Also restore refresh timings if available (optional, but good for completeness)
            # For now, we focus on news_data as that's what drives the UI

    # Sidebar
    st.sidebar.title("Settings")
    st.sidebar.markdown("---")

    # Model selector
    model = st.sidebar.selectbox(
        "Model",
        config.MODEL_OPTIONS,
        index=0,  # Default to gpt-5-nano for maximum cost savings
    )

    # Sticky header section
    header_container = st.container()
    with header_container:
        # Marker for CSS targeting
        st.markdown('<div class="sticky-header-marker"></div>', unsafe_allow_html=True)

        # Two-column layout: title on left, stacked controls right-aligned
        title_col, _, controls_col = st.columns([2, 2, 1.5])

        with title_col:
            st.markdown(ui.render_market_update_title(), unsafe_allow_html=True)
            if st.session_state.get("news_data"):
                last_updated = st.session_state["news_data"]["timestamp"].strftime(
                    "%I:%M %p"
                )
            else:
                last_updated = "Never"
            st.caption(f"Last updated: {last_updated}")

        with controls_col:
            refresh_clicked = st.button(
                "🔄 Refresh",
                type="primary",
                key="refresh_btn",
                use_container_width=True,
            )

            hours = st.slider(
                "News Time Range (hours)",
                min_value=1,
                max_value=72,
                value=st.session_state.get("saved_hours", 12),
                step=1,
                label_visibility="collapsed",
            )

    # Initialize summarizer
    # Check for API key before initializing summarizer
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        st.warning("⚠️ OPENAI_API_KEY not set. Please set it in your .env file.")
        # Prevent summarizer from being initialized if API key is missing
        summarizer = None
    else:
        summarizer = NewsSummarizer(api_key, model=model)

    if refresh_clicked:
        if not summarizer:
            st.error("Cannot fetch news: OpenAI API key is missing.")
        else:
            # Custom status container
            status_placeholder = st.empty()

            def update_status(text, state="running"):
                status_placeholder.markdown(
                    ui.render_status(text, state), unsafe_allow_html=True
                )

            # Inject timer script (needs to run after status container is created)
            # We append it to the first status update
            update_status("Starting refresh...")
            components.html(ui.render_timer(), height=0, width=0)

            start_time = datetime.now()

            # Step 1: Fetch
            fetch_start = datetime.now()
            update_status("Step 1/3: Fetching news...")
            news_items = get_market_news(hours=hours)

            if news_items:
                # Step 2: Summarize
                summary_start = datetime.now()
                update_status(
                    f"Step 2/3: Generating topics from {len(news_items)} articles..."
                )

                # Create placeholders for streaming content
                overview_placeholder = st.empty()
                topics_placeholder = st.empty()

                collected_json = ""
                topics_complete = False

                try:
                    # Stream the two-step summarization process
                    # Step 1: Topic creation (streaming chunks)
                    # Step 2: Story mapping (parallel batches, final result)
                    for chunk, chunk_usage in summarizer.summarize(
                        news_items, stream=True
                    ):
                        if chunk_usage is not None:
                            # Final chunk with usage - story mapping complete
                            # chunk contains the final JSON with all bullets
                            if chunk:
                                collected_json = chunk
                                # Immediately update display with final data (no loader)
                                try:
                                    final_data = json.loads(collected_json)
                                    # Clear and redisplay with complete data
                                    overview_placeholder.markdown(
                                        ui.render_market_overview(
                                            final_data.get("market_overview", "")
                                        ),
                                        unsafe_allow_html=True,
                                    )
                                    with topics_placeholder.container():
                                        ui_helpers.display_topics(
                                            final_data.get("topics", []),
                                            show_loader=False,
                                        )
                                except json.JSONDecodeError:
                                    pass  # Will handle in validation below
                        elif chunk == "STORY_MAPPING_STARTING":
                            # Transition marker: topic creation done, story mapping starting
                            topics_complete = True
                            # Parse topics to show count and remove loading indicators
                            try:
                                topics_data = json.loads(collected_json)
                                num_topics = len(topics_data.get("topics", []))
                                # Update display without loader since mapping has started
                                with topics_placeholder.container():
                                    ui_helpers.display_topics(
                                        topics_data.get("topics", []), show_loader=False
                                    )
                            except json.JSONDecodeError:
                                num_topics = 0

                            # Calculate batch count for status message
                            batch_count = (len(news_items) + 14) // 15
                            batch_text = "batch" if batch_count == 1 else "batches"
                            update_status(
                                f"Step 3/3: Generating story summaries for {num_topics} topics "
                                f"({batch_count} {batch_text})..."
                            )
                        else:
                            # Topic creation phase: accumulate JSON chunks as they stream
                            collected_json += chunk

                            # Extract market overview from partial JSON using regex
                            # This allows showing overview before full JSON is complete
                            overview_match = re.search(
                                r'"market_overview":\s*"(.*?)"',
                                collected_json,
                                re.DOTALL,
                            )
                            if overview_match:
                                partial_overview = overview_match.group(1)
                                # Unescape quotes for display
                                partial_overview = partial_overview.replace('\\"', '"')
                                overview_placeholder.markdown(
                                    ui.render_market_overview(partial_overview),
                                    unsafe_allow_html=True,
                                )

                            # Extract complete topic objects from partial JSON
                            # Uses balanced brace matching to find valid topic objects
                            topics = ui_helpers.extract_complete_topics(collected_json)

                            if topics and not topics_complete:
                                # Show topics as they're discovered during streaming
                                with topics_placeholder.container():
                                    ui_helpers.display_topics(topics, show_loader=True)

                    # Final display already handled when chunk_usage is not None
                    # But if we didn't get a final chunk, try to display what we have
                    if collected_json:
                        try:
                            final_data = json.loads(collected_json)
                            # Only update if we haven't already (check if topics have bullets)
                            topics = final_data.get("topics", [])
                            if topics and any(
                                topic.get("bullets") for topic in topics
                            ):
                                # Already displayed with final data, skip
                                pass
                            else:
                                # Update display with what we have
                                overview_placeholder.markdown(
                                    ui.render_market_overview(
                                        final_data.get("market_overview", "")
                                    ),
                                    unsafe_allow_html=True,
                                )
                                with topics_placeholder.container():
                                    ui_helpers.display_topics(
                                        topics, show_loader=False
                                    )
                        except json.JSONDecodeError:
                            pass  # Will handle in validation below

                    summary_json = collected_json

                except Exception as e:
                    update_status("Error generating summary", state="error")
                    st.error(f"An error occurred: {e}")
                    return

                if not summary_json:
                    update_status("Failed to generate summary", state="error")
                    st.session_state.pop("news_data", None)
                    return

                update_status("Validating output...")

                try:
                    # Extract JSON object using regex to handle potential extra text
                    # Sometimes AI adds explanatory text before/after JSON
                    json_match = re.search(r"\{.*\}", summary_json, re.DOTALL)
                    if json_match:
                        clean_json = json_match.group(0)
                        json.loads(clean_json)  # Validate it's valid JSON
                        # Update summary_json with the clean version
                        summary_json = clean_json
                    else:
                        # Fallback: try direct load if regex fails (unlikely but safe)
                        json.loads(summary_json)
                except json.JSONDecodeError as e:
                    update_status("Invalid JSON format", state="error")
                    st.error(
                        "❌ AI returned invalid JSON format.\n\n"
                        f"Error: {str(e)}\n\n"
                        "Please try refreshing again."
                    )
                    with st.expander("Show raw response"):
                        st.code(summary_json, language="json")
                    st.session_state.pop("news_data", None)
                    return

                # Calculate durations once
                fetch_duration = (datetime.now() - fetch_start).total_seconds()
                summary_duration = (datetime.now() - summary_start).total_seconds()
                total_duration = (datetime.now() - start_time).total_seconds()

                # Update session state
                st.session_state["news_data"] = {
                    "items": news_items,
                    "timestamp": datetime.now(),
                    "summary": summary_json,
                    "fetch_duration": fetch_duration,
                    "summary_duration": summary_duration,
                    "hours": hours,
                }

                # Persist data to disk
                storage.save_data(st.session_state["news_data"])

                st.session_state["refresh_timings"] = {
                    "total": total_duration,
                    "fetch": fetch_duration,
                    "summary": summary_duration,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                update_status("Market news updated", state="complete")
                st.rerun()
            else:
                st.session_state.pop("news_data", None)
                st.session_state.pop("refresh_timings", None)
                update_status(
                    "No news found for the selected time range.", state="error"
                )
                st.error("No news found for the selected time range.")

    # Display content
    if st.session_state.get("news_data"):
        data = st.session_state["news_data"]

        # Safety check for corrupted data
        if "items" not in data:
            st.session_state.pop("news_data", None)
            st.rerun()

        try:
            summary_data = json.loads(data["summary"])

            # Display market overview
            market_overview = summary_data.get("market_overview", "")
            if market_overview and market_overview.strip():
                st.markdown(
                    ui.render_market_overview(market_overview),
                    unsafe_allow_html=True,
                )

            # Show refresh info with article count
            news_items = data["items"]
            if timings := st.session_state.get("refresh_timings"):
                st.info(
                    f"Refresh time: {timings['total']:.1f}s | "
                    f"Fetched {len(news_items)} articles from last {hours} hours"
                )

            # View all headlines (above topics)
            with st.expander("📰 View All Headlines", expanded=False):
                for i, item in enumerate(news_items, 1):
                    st.markdown(
                        f"**{i}.** [{item['title']}]({item['link']}) *({item['time']})*"
                    )

            # Topics
            ui_helpers.display_topics(summary_data.get("topics", []))

            # Token Usage
            ui_helpers.display_token_usage(data.get("usage"), model)
        except json.JSONDecodeError:
            st.error("Failed to parse AI summary. Raw output:")
            st.code(data["summary"])

            st.session_state.pop("news_data", None)
            st.session_state.pop("refresh_timings", None)
            return


if __name__ == "__main__":
    main()
