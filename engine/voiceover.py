"""
engine/voiceover.py

# --- ADDITION 2: VOICEOVER GENERATION ---

Two-stage pipeline:
  1. Script Adapter — LLM rewrites the blog intro into a TTS-ready script:
       • Commas for breath pauses, ellipses for dramatic pauses
       • Max 15 words per sentence
       • Visual references stripped ("as you can see...", etc.)
  2. TTS — edge-tts (Microsoft, completely free, no API key) converts the
       adapted script to an MP3 file.
"""

import asyncio
import os
import tempfile
from pathlib import Path

import edge_tts

from utils.openrouter_client import chat

# Default TTS voice — en-US-AriaNeural is warm, natural, free
DEFAULT_VOICE = "en-US-AriaNeural"

# Visual-reference phrases to strip from voiceover scripts
VISUAL_PHRASES = [
    "as you can see",
    "pictured above",
    "shown here",
    "in the image",
    "see below",
    "click here",
    "in this screenshot",
    "as shown",
    "view the",
    "look at",
]


# ---------------------------------------------------------------------------
# Stage 1 — Script Adapter (LLM)
# ---------------------------------------------------------------------------

def adapt_script(blog_intro: str, product: str) -> str:
    """
    Rewrite the blog intro into a TTS-optimised voiceover script.

    Rules enforced:
      - Add commas for natural breath pauses
      - Use ellipses (…) for dramatic pauses
      - Max 15 words per sentence
      - Strip visual references
      - Keep it under ~250 words for a 60-90 s voiceover

    Returns the adapted script as a plain string.
    """
    visual_list = "\n".join(f"  • {p}" for p in VISUAL_PHRASES)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a professional voiceover script writer. "
                "Your job is to adapt written blog text into a spoken voiceover script.\n\n"
                "Rules:\n"
                "1. Add commas where a speaker would naturally breathe.\n"
                "2. Use ellipses (…) for dramatic pauses between key ideas.\n"
                "3. Break any sentence longer than 15 words into shorter ones.\n"
                "4. Remove ALL visual references such as:\n"
                f"{visual_list}\n"
                "5. Remove markdown, headers, bullet points — output plain spoken text only.\n"
                "6. Keep the total under 250 words.\n"
                "Return ONLY the adapted voiceover script — no labels, no commentary."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n\n"
                f"Blog intro to adapt:\n{blog_intro}\n\n"
                "Write the voiceover script now."
            ),
        },
    ]
    return chat(messages, temperature=0.6, max_tokens=400).strip()


# ---------------------------------------------------------------------------
# Stage 2 — TTS via edge-tts (free, no API key)
# ---------------------------------------------------------------------------

async def _tts_async(script: str, output_path: str, voice: str = DEFAULT_VOICE) -> None:
    """Async wrapper around edge-tts Communicate.save()."""
    communicate = edge_tts.Communicate(text=script, voice=voice)
    await communicate.save(output_path)


def generate_audio(script: str, output_path: str | None = None, voice: str = DEFAULT_VOICE) -> str:
    """
    Convert the voiceover script to MP3 using edge-tts.

    Args:
        script:      Plain text voiceover script.
        output_path: Where to save the MP3. If None, a temp file is created.
        voice:       edge-tts voice name. Default: en-US-AriaNeural.

    Returns:
        Absolute path to the saved MP3 file.

    Raises:
        RuntimeError on TTS failure.
    """
    if not output_path:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp.close()
        output_path = tmp.name

    try:
        # edge-tts is async; run it in the event loop
        asyncio.run(_tts_async(script, output_path, voice))
    except RuntimeError:
        # In Streamlit, there may already be a running event loop
        # Fall back to a new event loop approach
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_tts_async(script, output_path, voice))
        finally:
            loop.close()

    if not Path(output_path).exists():
        raise RuntimeError(f"edge-tts did not produce a file at {output_path}")

    return output_path


# ---------------------------------------------------------------------------
# Public convenience function
# ---------------------------------------------------------------------------

def generate_voiceover(
    blog_intro: str,
    product: str,
    output_path: str | None = None,
    voice: str = DEFAULT_VOICE,
    status_cb=None,
) -> tuple[str, str]:
    """
    Full two-stage voiceover pipeline: script adaptation → TTS audio.

    Args:
        blog_intro:  Raw blog intro text (post-critique).
        product:     Product name (for context in script adapter).
        output_path: Optional MP3 save path.
        voice:       edge-tts voice name.
        status_cb:   Optional callable(str) for progress updates.

    Returns:
        (adapted_script: str, audio_path: str)
    """
    def _status(msg: str):
        if status_cb:
            status_cb(msg)

    _status("✍️ Adapting blog intro into voiceover script…")
    script = adapt_script(blog_intro, product)

    _status("🎙️ Generating voiceover audio (edge-tts, free)…")
    audio_path = generate_audio(script, output_path=output_path, voice=voice)

    _status("✅ Voiceover generated.")
    return script, audio_path
