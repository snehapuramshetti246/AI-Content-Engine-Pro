"""
engine/adapt.py

# --- ADDITION 3: MULTI-CHANNEL ADAPTATION ---

Rewrites tagline, blog intro, and social posts for a target audience/channel
while leaving image and video assets completely untouched.

Available channel presets:
  • B2B LinkedIn
  • Gen-Z TikTok
  • Parents Facebook
"""

from utils.openrouter_client import chat_json

# ---------------------------------------------------------------------------
# Channel persona definitions
# These are injected into the adaptation prompt so the LLM knows exactly
# how to rewrite tone, vocabulary, and emoji usage.
# ---------------------------------------------------------------------------

CHANNEL_PERSONAS: dict[str, dict] = {
    "B2B LinkedIn": {
        "tone":        "professional, authoritative, insights-driven",
        "vocabulary":  "industry terminology, ROI/metrics language, business outcomes",
        "emoji_usage": "minimal — 0-1 emojis, only if contextually fitting",
        "format_tips": (
            "LinkedIn style: short punchy opener, 2-3 paragraph body, "
            "end with a thought-provoking question or CTA. "
            "No slang. Avoid exclamation marks except one for the tagline."
        ),
    },
    "Gen-Z TikTok": {
        "tone":        "casual, energetic, irreverent, trend-aware",
        "vocabulary":  "Gen-Z slang (no cap, lowkey, slay, vibe, bussin, etc.), "
                       "short punchy sentences, hype language",
        "emoji_usage": "heavy — 5-10 emojis throughout, leading sentences with emojis",
        "format_tips": (
            "TikTok caption style: hook in first 3 words, super short sentences, "
            "lots of energy, trending hashtags (#fyp #foryou), "
            "speaks directly to viewer ('you NEED this')."
        ),
    },
    "Parents Facebook": {
        "tone":        "warm, reassuring, community-focused, trustworthy",
        "vocabulary":  "everyday language, family-centric terms, benefit-first framing",
        "emoji_usage": "moderate — 2-4 friendly emojis (hearts, smiley faces, thumbs up)",
        "format_tips": (
            "Facebook parent group style: relatable opener about family life, "
            "focus on safety/value/ease for families, "
            "friendly call-to-action, shareable feel."
        ),
    },
}

AVAILABLE_CHANNELS = list(CHANNEL_PERSONAS.keys())


# ---------------------------------------------------------------------------
# Adaptation prompt builder
# ---------------------------------------------------------------------------

def _adaptation_messages(
    product: str,
    audience: str,
    brief: str,
    tagline: str,
    blog: str,
    social: dict,
    channel: str,
) -> list:
    """Build the system + user messages for the channel adaptation call."""
    persona = CHANNEL_PERSONAS[channel]

    social_text = (
        f"Twitter: {social.get('twitter', '')}\n"
        f"LinkedIn: {social.get('linkedin', '')}\n"
        f"Instagram: {social.get('instagram', '')}"
        if isinstance(social, dict)
        else str(social)
    )

    system_msg = (
        "You are a channel-specific content adaptation specialist. "
        "You MUST respond with ONLY a valid JSON object — no explanation, no preamble, no text outside the JSON. "
        "Do not repeat these instructions. Just output the JSON."
    )

    user_msg = (
        f"Rewrite the marketing assets below for the {channel} channel.\n\n"
        f"Channel style — Tone: {persona['tone']} | Vocab: {persona['vocabulary']} | "
        f"Emojis: {persona['emoji_usage']} | Format: {persona['format_tips']}\n\n"
        f"Product: {product} | Audience: {audience} | Brief: {brief}\n\n"
        f"ORIGINAL TAGLINE: {tagline}\n"
        f"ORIGINAL BLOG: {blog}\n"
        f"ORIGINAL SOCIAL:\n{social_text}\n\n"
        "Fill in this JSON template and return ONLY the completed JSON:\n"
        "{\n"
        '  "tagline": "<rewritten tagline>",\n'
        '  "blog": "<rewritten blog intro>",\n'
        '  "social": {\n'
        '    "twitter": "<rewritten twitter post>",\n'
        '    "linkedin": "<rewritten linkedin post>",\n'
        '    "instagram": "<rewritten instagram post>"\n'
        '  }\n'
        "}"
    )

    return [
        {"role": "system", "content": system_msg},
        {"role": "user",   "content": user_msg},
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def adapt_for_channel(
    product: str,
    audience: str,
    brief: str,
    tagline: str,
    blog: str,
    social: dict,
    channel: str,
    status_cb=None,
) -> dict:
    """
    Rewrite text assets for the specified channel.

    Args:
        product, audience, brief:  Original brief context.
        tagline, blog, social:     Current text assets (post-critique).
        channel:                   One of AVAILABLE_CHANNELS.
        status_cb:                 Optional callable(str) for progress updates.

    Returns:
        {
          "tagline": str,
          "blog":    str,
          "social":  {"twitter": str, "linkedin": str, "instagram": str},
          "channel": str,   # channel name echoed back
        }

    Raises:
        ValueError if channel is not recognised.
        RuntimeError on API failure.
    """
    if channel not in CHANNEL_PERSONAS:
        raise ValueError(
            f"Unknown channel '{channel}'. "
            f"Available: {', '.join(AVAILABLE_CHANNELS)}"
        )

    def _status(msg: str):
        if status_cb:
            status_cb(msg)

    _status(f"🎯 Adapting content for {channel}…")

    messages = _adaptation_messages(
        product, audience, brief, tagline, blog, social, channel
    )

    result = chat_json(messages, temperature=0.7, max_tokens=900)

    # Validate and patch missing keys
    for key in ("tagline", "blog", "social"):
        if key not in result:
            result[key] = tagline if key == "tagline" else (blog if key == "blog" else social)

    # Ensure social sub-keys exist
    if isinstance(result.get("social"), dict):
        for k in ("twitter", "linkedin", "instagram"):
            if k not in result["social"]:
                result["social"][k] = social.get(k, f"[{k} unavailable]")
    else:
        result["social"] = social  # fall back to original

    result["channel"] = channel

    _status(f"✅ Channel adaptation for {channel} complete.")
    return result
