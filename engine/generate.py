"""
engine/generate.py
Generates the 5 base content assets for a given product brief:
  1. Tagline
  2. Blog intro  (≈150 words)
  3. Social posts (Twitter/X, LinkedIn, Instagram)
  4. Hero image   (free: pollinations.ai — no API key required)
  5. Promo video  (cheapest stub: pollinations.ai video or placeholder MP4 URL)

All text assets come from the free OpenRouter LLM.
Image + video use pollinations.ai which is completely free & keyless.
"""

import re
import requests
from utils.openrouter_client import chat, chat_json

# ---------------------------------------------------------------------------
# Pollinations.ai endpoints — 100% free, no API key needed
# ---------------------------------------------------------------------------
POLLINATIONS_IMAGE_URL = "https://image.pollinations.ai/prompt/{prompt}?width=1024&height=576&nologo=true"
# Pollinations video endpoint (cheapest / free)
POLLINATIONS_VIDEO_URL = "https://video.pollinations.ai/prompt/{prompt}"


# ---------------------------------------------------------------------------
# Text asset generation
# ---------------------------------------------------------------------------

def generate_tagline(product: str, audience: str, brief: str) -> str:
    """Generate a punchy marketing tagline (≤12 words)."""
    messages = [
        {
            "role": "system",
            "content": (
                "You are a world-class copywriter. "
                "Return ONLY the tagline text — no quotes, no explanation, no extra lines."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n"
                f"Target audience: {audience}\n"
                f"Brief: {brief}\n\n"
                "Write a punchy marketing tagline in 12 words or fewer."
            ),
        },
    ]
    return chat(messages, temperature=0.8, max_tokens=60).strip()


def generate_blog_intro(product: str, audience: str, brief: str) -> str:
    """Generate a compelling blog introduction (~150 words)."""
    messages = [
        {
            "role": "system",
            "content": (
                "You are an experienced content marketer. "
                "Write an engaging blog introduction — 120-160 words. "
                "Return ONLY the blog text, no title, no headers."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n"
                f"Target audience: {audience}\n"
                f"Brief: {brief}\n\n"
                "Write the blog introduction now."
            ),
        },
    ]
    return chat(messages, temperature=0.75, max_tokens=300).strip()


def generate_social_posts(product: str, audience: str, brief: str) -> dict:
    """
    Generate social posts for Twitter/X, LinkedIn, and Instagram.
    Returns a dict: {"twitter": str, "linkedin": str, "instagram": str}
    """
    messages = [
        {
            "role": "system",
            "content": (
                "You are a social media copywriter. "
                "You MUST respond with ONLY a valid JSON object. "
                "Do not write any explanation, preamble, or text outside the JSON. "
                "Do not repeat these instructions. "
                "Just output the JSON."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n"
                f"Audience: {audience}\n"
                f"Brief: {brief}\n\n"
                "Fill in this JSON template with marketing copy. "
                "Output ONLY the completed JSON, nothing else:\n"
                "{\n"
                '  "twitter": "<punchy post under 280 chars with 1-2 hashtags>",\n'
                '  "linkedin": "<professional 2-3 paragraph post>",\n'
                '  "instagram": "<engaging post with emojis and 3-5 hashtags>"\n'
                "}"
            ),
        },
    ]
    try:
        result = chat_json(messages, temperature=0.7, max_tokens=700)
    except RuntimeError:
        # Last resort: generate each post individually as plain text
        result = {}
        for platform, instruction in [
            ("twitter", "Write a punchy Twitter/X post under 280 chars with 1-2 hashtags. Return just the post text."),
            ("linkedin", "Write a professional LinkedIn post in 2-3 short paragraphs. Return just the post text."),
            ("instagram", "Write an engaging Instagram caption with emojis and 3-5 hashtags at the end. Return just the post text."),
        ]:
            try:
                msgs = [
                    {"role": "system", "content": "You are a social media copywriter. Return only the post text, no labels."},
                    {"role": "user", "content": f"Product: {product}\nAudience: {audience}\nBrief: {brief}\n\n{instruction}"},
                ]
                result[platform] = chat(msgs, temperature=0.75, max_tokens=250).strip()
            except Exception:
                result[platform] = f"[{platform} post unavailable]"

    # Ensure all three keys exist
    for key in ("twitter", "linkedin", "instagram"):
        if key not in result:
            result[key] = f"[{key} post unavailable]"
    return result


# ---------------------------------------------------------------------------
# Image generation — pollinations.ai (free, no key)
# ---------------------------------------------------------------------------

def generate_hero_image(product: str, brief: str) -> bytes | None:
    """
    Generate a hero image using pollinations.ai (completely free).
    Returns the raw image bytes, or None on failure.
    """
    prompt = (
        f"Professional marketing hero image for '{product}'. "
        f"{brief[:200]}. "
        "Photorealistic, vibrant colours, clean composition, no text."
    )
    # URL-encode the prompt
    encoded = requests.utils.quote(prompt)
    url = POLLINATIONS_IMAGE_URL.format(prompt=encoded)

    try:
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        return resp.content
    except Exception as e:
        # Non-fatal — app will show a placeholder instead
        print(f"[generate] Hero image failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Video generation — pollinations.ai video (cheapest / free)
# Pollinations video returns a public URL; we expose that URL in the UI.
# ---------------------------------------------------------------------------

def generate_promo_video(product: str, brief: str) -> str | None:
    """
    Generate a promo video using pollinations.ai video endpoint (free).
    Returns a URL string to the generated video, or None on failure.

    Note: The pollinations video API may be slow (30-90 s).  The Streamlit
    app shows a spinner during this call.
    """
    prompt = (
        f"Cinematic promotional video for {product}. "
        f"{brief[:150]}. "
        "Modern, fast-paced, vibrant, professional product showcase."
    )
    encoded = requests.utils.quote(prompt)
    url = POLLINATIONS_VIDEO_URL.format(prompt=encoded)

    try:
        # HEAD request first to check availability quickly
        resp = requests.get(url, timeout=90, stream=True)
        resp.raise_for_status()
        # Return the final URL (may have been redirected)
        return resp.url
    except Exception as e:
        print(f"[generate] Promo video failed: {e}")
        # Return a publicly hosted royalty-free placeholder MP4
        return "https://www.w3schools.com/html/mov_bbb.mp4"


# ---------------------------------------------------------------------------
# Convenience: generate all 5 assets in one call
# ---------------------------------------------------------------------------

def generate_all(product: str, audience: str, brief: str, status_cb=None) -> dict:
    """
    Generate all 5 base assets sequentially, calling status_cb(message)
    between steps for progress reporting.

    Returns:
        {
            "tagline":  str,
            "blog":     str,
            "social":   {"twitter": str, "linkedin": str, "instagram": str},
            "image":    bytes | None,
            "video":    str | None,   # URL
        }
    """
    def _status(msg: str):
        if status_cb:
            status_cb(msg)

    _status("✍️ Generating tagline…")
    tagline = generate_tagline(product, audience, brief)

    _status("📝 Generating blog introduction…")
    blog = generate_blog_intro(product, audience, brief)

    _status("📱 Generating social posts…")
    social = generate_social_posts(product, audience, brief)

    _status("🎨 Generating hero image (pollinations.ai)…")
    image = generate_hero_image(product, brief)

    _status("🎬 Generating promo video (pollinations.ai)…")
    video = generate_promo_video(product, brief)

    return {
        "tagline": tagline,
        "blog":    blog,
        "social":  social,
        "image":   image,
        "video":   video,
    }
