"""
Configuration settings for the finance news dashboard.
Centralizes model options, pricing, and other constants.
"""

# Pricing per 1M tokens (Input, Output) - Updated Nov 2025
PRICING = {
    # GPT-5 series (Nov 2025)
    "gpt-5": (1.25, 10.00),
    "gpt-5.1": (1.25, 10.00),
    "gpt-5-mini": (0.25, 2.00),
    "gpt-5-nano": (0.05, 0.40),
    "gpt-5-pro": (15.00, 120.00),
    # GPT-4 series
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    # o1 series
    "o1": (15.00, 60.00),
    "o1-preview": (15.00, 60.00),
    "o1-mini": (3.00, 12.00),
}

# RSS Feed Configuration - Add new sources here
RSS_FEEDS = [
    {
        "name": "Google News Finance",
        "url": "https://news.google.com/rss/search?q=finance&hl=en-US&gl=US&ceid=US:en",
        "headers": {},
    },
    {
        "name": "Yahoo Finance",
        "url": "https://finance.yahoo.com/news/rssindex",
        "headers": {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/91.0.4472.114 Safari/537.36"
            )
        },
    },
    {
        "name": "CNBC Finance",
        "url": (
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?"
            "partnerId=wrss01&id=10000664"
        ),
        "headers": {},
    },
]

# Dynamically sort models by average cost (cheapest to most expensive)
MODEL_OPTIONS = sorted(
    PRICING.keys(),
    key=lambda model: sum(PRICING[model]) / 2,  # Average of input + output
)

DEFAULT_MODEL = MODEL_OPTIONS[0]

# System prompts for AI summarization
SYSTEM_PROMPT_TOPIC_CREATION = (
    "You are a hedge fund analyst summarizing market "
    "news. Always respond with valid JSON."
)

SYSTEM_PROMPT_STORY_MAPPING = "You are a hedge fund analyst. Respond with valid JSON."


# User prompts for AI summarization
def build_topic_prompt(news_items: list) -> str:
    """Build prompt for topic creation."""
    prompt = "Latest finance news headlines:\n\n"
    for item in news_items:
        prompt += f"- {item['title']} ({item['link']}) [{item['time']}]\n"

    prompt += (
        "\n\nAnalyze these headlines and generate a structured JSON "
        "summary with topics (NO bullets yet).\n\n"
        "Requirements:\n"
        "1. Categorize headlines into 3-8 distinct, meaningful topics\n"
        "2. Each topic MUST have at least 2 related articles\n"
        "3. Group any remaining single articles into a topic called 'Other News'\n"
        "4. For each topic, provide:\n"
        "   - Clear topic name\n"
        "   - 1-2 sentence summary\n"
        "   - Sentiment: 'bullish', 'bearish', or 'neutral'\n"
        "   - Importance rating: 1-10\n"
        "   - Market implications (1-2 sentences)\n"
        "5. Include market_overview (1-2 sentences)\n\n"
        "JSON Schema:\n"
        "{\n"
        '  "market_overview": "Overall market sentiment",\n'
        '  "topics": [\n'
        "    {\n"
        '      "name": "Topic Name",\n'
        '      "summary": "1-2 sentence summary",\n'
        '      "sentiment": "bullish|bearish|neutral",\n'
        '      "importance": 8,\n'
        '      "implications": "Market implications"\n'
        "    }\n"
        "  ]\n"
        "}"
    )
    return prompt


def build_story_mapping_prompt(batch: list, topics: list) -> str:
    """Build prompt for mapping stories to topics."""
    prompt = "Topics:\n"
    for topic in topics:
        prompt += f"- {topic['name']}\n"

    prompt += "\n\nHeadlines:\n"
    for item in batch:
        prompt += f"- {item['title']} ({item['link']})\n"

    prompt += (
        "\n\nMap each headline to the most relevant topic and "
        "generate a bullet object.\n\n"
        "JSON Schema:\n"
        "{\n"
        '  "bullets": {\n'
        '    "Topic Name": [\n'
        "      {\n"
        '        "text": "Headline text",\n'
        '        "url": "https://...",\n'
        '        "tickers": ["NVDA", "*AAPL*"]\n'
        "      }\n"
        "    ]\n"
        "  }\n"
        "}\n\n"
        "Ticker format:\n"
        "- Explicit mentions: 'NVDA'\n"
        "- Inferred tickers: '*AAPL*'\n"
        "- Skip if none apply"
    )
    return prompt
