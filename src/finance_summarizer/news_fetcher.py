from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from requests.exceptions import Timeout

from src import config


def fetch_rss_feed(feed_config: Dict[str, str], hours: int) -> List[Dict[str, str]]:
    """
    Fetch news from a single RSS feed.

    Args:
        feed_config: Dictionary with 'name', 'url', and 'headers'
        hours: Number of hours to look back

    Returns:
        List of news items
    """
    try:
        response = requests.get(
            feed_config["url"],
            headers=feed_config.get("headers", {}),
            timeout=10,
        )
        response.raise_for_status()

        # Parse XML
        soup = BeautifulSoup(response.content, "xml")

        # Calculate cutoff time
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)

        news_items = []
        items = soup.find_all("item")

        for item in items:
            title = item.title.text if item.title else "No Title"
            link = item.link.text if item.link else "#"
            pub_date_str = item.pubDate.text if item.pubDate else ""

            # Parse the publication date
            if pub_date_str:
                try:
                    # Try RFC 2822 format first (Google News)
                    try:
                        pub_date = parsedate_to_datetime(pub_date_str)
                    except Exception:
                        # Try ISO 8601 format (Yahoo Finance)
                        pub_date = datetime.fromisoformat(pub_date_str.replace("Z", "+00:00"))

                    # Only include articles from the last N hours
                    if pub_date >= cutoff_time:
                        news_items.append(
                            {
                                "title": title,
                                "link": link,
                                "time": pub_date_str,
                                "pub_date": pub_date,
                                "source": feed_config["name"],
                            }
                        )
                except Exception as e:
                    # If date parsing fails, skip this item
                    print(f"[{feed_config['name']}] Error parsing date '{pub_date_str}': {e}")
                    continue

        return news_items

    except Timeout:
        print(f"[{feed_config['name']}] Error: request timed out")
        return []
    except Exception as e:
        print(f"[{feed_config['name']}] Error fetching news: {e}")
        return []


def deduplicate_news(news_items: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Remove duplicate news items based on normalized title and URL.

    Args:
        news_items: List of news items

    Returns:
        Deduplicated list
    """
    seen = set()
    unique_items = []

    for item in news_items:
        # Normalize title (lowercase, strip whitespace)
        normalized_title = item["title"].lower().strip()

        # Extract domain from link
        try:
            domain = urlparse(item["link"]).netloc
        except Exception:
            domain = item["link"]

        # Create a unique key
        key = (normalized_title, domain)

        if key not in seen:
            seen.add(key)
            unique_items.append(item)

    return unique_items


def get_market_news(hours: int = 24) -> List[Dict[str, str]]:
    """
    Fetches finance news from multiple RSS feeds from the last N hours.
    Returns a list of dictionaries with 'title', 'link', 'time',
    and 'source'.

    Args:
        hours: Number of hours to look back (default: 24)
    """
    all_news = []

    # Fetch from all configured feeds
    for feed_config in config.RSS_FEEDS:
        items = fetch_rss_feed(feed_config, hours)
        all_news.extend(items)
        print(f"Fetched {len(items)} articles from {feed_config['name']}")

    # Deduplicate
    all_news = deduplicate_news(all_news)

    # Sort by publication date (newest first)
    all_news.sort(key=lambda x: x["pub_date"], reverse=True)

    # Remove the pub_date field before returning
    for item in all_news:
        del item["pub_date"]

    return all_news


if __name__ == "__main__":
    # Test run
    news = get_market_news()
    print(f"\nTotal unique articles: {len(news)}")
    for item in news[:5]:
        print(f"[{item['source']}] {item['title']}")
