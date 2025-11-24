"""
UI components for the finance news dashboard.
Separates HTML/CSS generation from business logic.
"""

from typing import List


def render_status(text: str, state: str = "running") -> str:
    """Generate HTML for a custom status bar."""
    color = (
        "#00D9FF"
        if state == "running"
        else "#10b981" if state == "complete" else "#ef4444"
    )
    pulse_class = "status-pulse" if state == "running" else ""

    return f"""
    <div id="custom-status-container" style="
        padding: 10px 15px;
        background: rgba(14, 17, 23, 0.5);
        border: 1px solid {color};
        border-radius: 8px;
        margin-bottom: 20px;
        font-family: monospace;
        color: #e2e8f0;
        display: flex;
        align-items: center;
        transition: all 0.3s ease;
    ">
        <span class="{pulse_class}" style="
            display: inline-block;
            width: 8px;
            height: 8px;
            background-color: {color};
            border-radius: 50%;
            margin-right: 10px;
        "></span>
        <span id="status-text">{text}</span>
        <span id="status-timer" style="margin-left: auto; color: {color};
            font-weight: bold;"></span>
    </div>
    <style>
        @keyframes pulse {{
            0% {{ opacity: 1; }}
            50% {{ opacity: 0.4; }}
            100% {{ opacity: 1; }}
        }}
        .status-pulse {{
            animation: pulse 1.5s infinite ease-in-out;
        }}
    </style>
    """


def render_timer() -> str:
    """Generate HTML/JS to inject a real-time timer into the custom status header."""
    return """
    <script>
        (function() {
            const startTime = Date.now();
            const timerSpan = window.parent.document.getElementById('status-timer');

            if (!timerSpan) return;

            function updateTimer() {
                const elapsed = ((Date.now() - startTime) / 1000).toFixed(1);
                if (timerSpan) {
                    // Cleanup any potential orphans that might have lost their ID or reference
                    // (though ID check should catch them)
                    timerSpan.textContent = `${elapsed}s`;
                }
            }

            const intervalId = setInterval(updateTimer, 100);

            window.addEventListener('beforeunload', () => {
                clearInterval(intervalId);
            });
        })();
    </script>
    """


def get_sentiment_badge(sentiment: str) -> str:
    """Generate HTML for sentiment badge."""
    sentiment_map = {
        "bullish": ("🟢", "sentiment-bullish"),
        "bearish": ("🔴", "sentiment-bearish"),
        "neutral": ("⚪", "sentiment-neutral"),
    }
    emoji, css_class = sentiment_map.get(sentiment.lower(), ("⚪", "sentiment-neutral"))
    return f'<span class="sentiment-badge {css_class}">{emoji} {sentiment}</span>'


def render_market_overview(overview_text: str) -> str:
    """Generate HTML for market overview section."""
    return f'<div class="market-overview"><strong>Market Overview:</strong> {overview_text}</div>'


def render_market_update_title() -> str:
    """Generate HTML for the 'Market Update' title with custom styling."""
    return '<h3 class="market-update-title">Market Update</h3>'


def render_topic_header(topic_name: str, sentiment: str, importance: int) -> str:
    """Generate HTML for topic header with badge and priority."""
    return (
        f'<div style="margin-bottom: 0.5rem;">'
        f"<strong>{topic_name}</strong>"
        f'<div style="display: flex; align-items: center; gap: 8px; margin-top: 4px;">'
        f"{get_sentiment_badge(sentiment)}"
        f'<span style="color: #94a3b8; font-size: 0.85em;">Priority: {importance}/10</span>'
        f"</div>"
        f"</div>"
    )


def render_topic_summary(summary_text: str) -> str:
    """Generate HTML for topic summary (collapsed view)."""
    return f"<p class='topic-summary'><em>{summary_text}</em></p>"


def render_ticker_badges(tickers: List[str]) -> str:
    """Generate HTML for ticker badges."""
    if not tickers:
        return ""
    html = " "
    for ticker in tickers:
        if ticker.startswith("*") and ticker.endswith("*"):
            # Inferred ticker (wrapped in asterisks)
            clean_ticker = ticker.strip("*")
            html += f'<span class="inferred-ticker">{clean_ticker}</span> '
        else:
            # Explicit ticker (mentioned in headline)
            html += f'<span class="ticker">{ticker}</span> '
    return html


def render_bullet_with_link(
    bullet_text: str, url: str, tickers: List[str], ref_number: int
) -> str:
    """Generate HTML for bullet point with reference link and tickers."""
    ticker_html = render_ticker_badges(tickers)
    if url:
        return "".join(
            [
                "<li>",
                f"{bullet_text}{ticker_html}",
                f'<a href="{url}" target="_blank" class="ref-link">[{ref_number}]</a>',
                "</li>",
            ]
        )
    return f"<li>{bullet_text}{ticker_html}</li>"
