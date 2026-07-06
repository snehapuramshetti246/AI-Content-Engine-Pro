"""
utils/storage.py
Persists every pipeline run to  runs/<timestamp>/  so outputs can be
reviewed and submitted as evidence.

Saved artefacts
───────────────
  run_meta.json   — product brief + all text assets + critic verdicts
  hero_image.png  — downloaded/saved hero image (if available)
  voiceover.mp3   — TTS audio (if generated)
  voiceover_script.txt — the adapted voiceover script
  adapted_<channel>.json — channel-adaptation results
"""

import os
import json
import shutil
import base64
from datetime import datetime
from pathlib import Path

# Root directory for all run artefacts (relative to project root)
RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def make_run_dir() -> Path:
    """
    Create and return a timestamped run directory, e.g.
      runs/20260706_210847/
    """
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_path = RUNS_DIR / stamp
    run_path.mkdir(parents=True, exist_ok=True)
    return run_path


def save_run_meta(run_dir: Path, data: dict) -> None:
    """Persist the run's JSON metadata (assets, verdicts, brief)."""
    out = run_dir / "run_meta.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def save_image(run_dir: Path, image_data: bytes | str | None, filename: str = "hero_image.png") -> Path | None:
    """
    Save image bytes (or base-64 string) to the run directory.
    Returns the saved path or None if no image data was provided.
    """
    if not image_data:
        return None

    dest = run_dir / filename

    if isinstance(image_data, str):
        # Assume base-64 encoded
        try:
            image_data = base64.b64decode(image_data)
        except Exception:
            return None  # not valid base64; skip

    with open(dest, "wb") as f:
        f.write(image_data)
    return dest


def save_audio(run_dir: Path, src_path: str | Path) -> Path | None:
    """
    Copy the generated MP3 from its temp location into the run directory.
    Returns the destination path or None if src does not exist.
    """
    src = Path(src_path)
    if not src.exists():
        return None
    dest = run_dir / "voiceover.mp3"
    shutil.copy2(src, dest)
    return dest


def save_voiceover_script(run_dir: Path, script: str) -> None:
    """Save the plain-text voiceover script alongside the audio."""
    out = run_dir / "voiceover_script.txt"
    out.write_text(script, encoding="utf-8")


def save_adaptation(run_dir: Path, channel: str, adapted: dict) -> None:
    """Save a channel-adaptation result as JSON."""
    safe_channel = channel.lower().replace(" ", "_").replace("/", "_")
    out = run_dir / f"adapted_{safe_channel}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(adapted, f, indent=2, ensure_ascii=False)


def list_runs() -> list[dict]:
    """
    Return a list of past run summaries (timestamp + product name if available),
    sorted newest-first.
    """
    if not RUNS_DIR.exists():
        return []

    runs = []
    for entry in sorted(RUNS_DIR.iterdir(), reverse=True):
        if not entry.is_dir():
            continue
        meta_file = entry / "run_meta.json"
        product = "unknown"
        if meta_file.exists():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                product = meta.get("brief", {}).get("product", "unknown")
            except Exception:
                pass
        runs.append({"timestamp": entry.name, "product": product, "path": str(entry)})
    return runs
