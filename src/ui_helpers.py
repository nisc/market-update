"""
Helper functions for streamlit UI logic.
Separates complex rendering logic from main app flow.
"""

import json

import streamlit as st

from src import components as ui
from src import config


def display_topics(topics, reference_counter=1, show_loader=False):
    """
    Display topics in a 2-column layout with summaries and details.

    Args:
        topics: List of topic dictionaries from AI summary
        reference_counter: Starting number for reference links
        show_loader: Whether to show the 'Analyzing next topic...' indicator

    Returns:
        Updated reference counter
    """
    if not topics:
        if show_loader:
            # If no topics yet but loading, show loader in first column
            cols = st.columns(2)
            with cols[0]:
                _render_loader()
        return reference_counter

    # Sort by importance descending
    topics_sorted = sorted(topics, key=lambda x: x.get("importance", 0), reverse=True)

    # Create columns once
    cols = st.columns(2)

    for idx, topic in enumerate(topics_sorted):
        with cols[idx % 2]:
            # Construct the entire card HTML to avoid split-tag issues
            card_html = ['<div class="topic-card">']

            # Header
            card_html.append(
                ui.render_topic_header(
                    topic.get("name", "Topic"),
                    topic.get("sentiment", "neutral"),
                    topic.get("importance", 0),
                )
            )

            # Summary
            if summary := topic.get("summary"):
                card_html.append(ui.render_topic_summary(summary))

            # Details section
            details_html = [
                '<details class="topic-details">',
                '<summary><span class="topic-details-label">View details</span></summary>',
            ]

            bullet_items = []
            for bullet in topic.get("bullets", []):
                bullet_items.append(
                    ui.render_bullet_with_link(
                        bullet.get("text", ""),
                        bullet.get("url", ""),
                        bullet.get("tickers", []),
                        reference_counter,
                    )
                )
                if bullet.get("url"):
                    reference_counter += 1

            if bullet_items:
                details_html.append('<ul class="topic-bullets">')
                details_html.extend(bullet_items)
                details_html.append("</ul>")
            else:
                # Show placeholder bullets while story mapping is running
                details_html.append(
                    '<ul class="topic-bullets">'
                    '<li style="color: #64748b; font-style: italic;">'
                    "⏳ Loading story summaries..."
                    "</li>"
                    "</ul>"
                )

            if implications := topic.get("implications"):
                details_html.append(
                    f'<div class="topic-implications"><strong>Market implications:</strong> '
                    f"{implications}</div>"
                )

            details_html.append("</details>")
            card_html.append("".join(details_html))

            # Close card
            card_html.append("</div>")

            # Render everything in one go
            st.markdown("\n".join(card_html), unsafe_allow_html=True)

    if show_loader:
        # Add a visual indicator for the next topic being generated
        # We place this in the next available column using the SAME cols object
        next_col_idx = len(topics_sorted) % 2
        with cols[next_col_idx]:
            _render_loader()

    return reference_counter


def _render_loader():
    """Render the skeleton loader card."""
    st.markdown(
        """
        <div class="topic-card" style="opacity: 0.7; border-style: dashed;">
            <div style="height: 24px; width: 60%; background: rgba(255,255,255,0.1);
                border-radius: 4px; margin-bottom: 12px;"></div>
            <div style="height: 16px; width: 100%; background: rgba(255,255,255,0.05);
                border-radius: 4px; margin-bottom: 8px;"></div>
            <div style="height: 16px; width: 80%; background: rgba(255,255,255,0.05);
                border-radius: 4px;"></div>
            <div style="margin-top: 12px; color: #94a3b8; font-size: 0.9em;
                font-style: italic;">
                <span style="display: inline-block; animation: pulse 1.5s infinite;">
                    Analyzing next topic...
                </span>
            </div>
        </div>
        <style>
            @keyframes pulse {
                0% { opacity: 0.5; }
                50% { opacity: 1; }
                100% { opacity: 0.5; }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def display_token_usage(usage, model):
    """
    Display token usage and cost in sidebar.

    Args:
        usage: Usage object from OpenAI API
        model: Model name used for the request
    """
    if not usage or model not in config.PRICING:
        return

    st.sidebar.markdown("---\n### 💰 API Usage")

    # Calculate costs
    input_rate, output_rate = config.PRICING[model]
    input_cost = (usage.prompt_tokens / 1_000_000) * input_rate
    output_cost = (usage.completion_tokens / 1_000_000) * output_rate

    st.sidebar.metric("Input Tokens", f"{usage.prompt_tokens:,}")
    st.sidebar.metric("Output Tokens", f"{usage.completion_tokens:,}")
    st.sidebar.metric("Total Cost", f"${input_cost + output_cost:.4f}")


def extract_complete_topics(text: str) -> list:
    """
    Extract complete JSON objects from a string by finding balanced braces.
    This allows extracting nested objects (topics) before the full JSON is complete.
    """
    topics = []
    stack = []  # Track opening brace positions
    in_string = False  # Track if we're inside a JSON string
    escape = False  # Track escape sequences

    for i, char in enumerate(text):
        # Track string boundaries to ignore braces inside string literals
        if char == '"' and not escape:
            in_string = not in_string

        # Track escape sequences (\\, \", etc.)
        if char == "\\" and not escape:
            escape = True
        else:
            escape = False

        # Only process braces when outside strings
        if not in_string:
            if char == "{":
                # Opening brace: push position onto stack
                stack.append(i)
            elif char == "}":
                if stack:
                    # Closing brace: pop matching opening brace
                    start = stack.pop()
                    # Found a balanced { ... } pair
                    candidate = text[start : i + 1]
                    # Quick check: only parse if it looks like a topic object
                    if '"name"' in candidate and '"importance"' in candidate:
                        try:
                            obj = json.loads(candidate)
                            # Verify it has required topic fields
                            if "name" in obj and "summary" in obj:
                                topics.append(obj)
                        except json.JSONDecodeError:
                            # Invalid JSON, skip it
                            pass

    return topics
