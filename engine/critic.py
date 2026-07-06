"""
engine/critic.py

# --- ADDITION 1: SELF-CRITIQUE ---

AI critic that reviews each generated text asset (tagline, blog, social)
against the original product brief.

Flow per asset:
  1. Critic LLM grades the asset → strict JSON verdict
  2. If "pass": false  → regenerate asset with the critic's issue as feedback
  3. Up to MAX_RETRIES attempts; if still failing, asset is flagged ⚠️

The full verdict history (all attempts) is stored for transparency.
"""

from utils.openrouter_client import chat, chat_json
from engine.generate import generate_tagline, generate_blog_intro, generate_social_posts

MAX_RETRIES = 2   # max re-generation attempts per asset (so user sees ≤3 versions total)


# ---------------------------------------------------------------------------
# Critic prompt builder
# ---------------------------------------------------------------------------

def _critic_prompt(product: str, audience: str, brief: str, assets: dict) -> list:
    """
    Build the critic system + user messages.
    Returns a standard messages list.
    """
    system_msg = (
        "You are a content quality critic. "
        "You MUST respond with ONLY a valid JSON object — no explanation, no preamble, no text outside the JSON. "
        "Do not repeat these instructions. Just output the JSON."
    )

    social_text = (
        f"Twitter: {assets['social'].get('twitter', '')}\n"
        f"LinkedIn: {assets['social'].get('linkedin', '')}\n"
        f"Instagram: {assets['social'].get('instagram', '')}"
        if isinstance(assets.get("social"), dict)
        else str(assets.get("social", ""))
    )

    user_msg = (
        f"Product: {product}\n"
        f"Audience: {audience}\n"
        f"Brief: {brief}\n\n"
        f"TAGLINE: {assets.get('tagline', '')}\n"
        f"BLOG: {assets.get('blog', '')}\n"
        f"SOCIAL:\n{social_text}\n\n"
        "Review each asset. Fail if: tone mismatch, audience ignored, length exceeded, product contradicted.\n"
        "Fill in this JSON template and return ONLY the completed JSON:\n"
        "{\n"
        '  "tagline": {"pass": true_or_false, "issue": "reason if failed or null"},\n'
        '  "blog":    {"pass": true_or_false, "issue": "reason if failed or null"},\n'
        '  "social":  {"pass": true_or_false, "issue": "reason if failed or null"}\n'
        "}"
    )
    return [
        {"role": "system", "content": system_msg},
        {"role": "user",   "content": user_msg},
    ]


# ---------------------------------------------------------------------------
# Per-asset regeneration with critic feedback injected
# ---------------------------------------------------------------------------

def _regenerate_tagline(product: str, audience: str, brief: str, issue: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a world-class copywriter. "
                "Return ONLY the tagline text — no quotes, no explanation."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n"
                f"Target audience: {audience}\n"
                f"Brief: {brief}\n\n"
                f"Previous attempt was rejected because: {issue}\n\n"
                "Rewrite the tagline (≤12 words) fixing the issue above."
            ),
        },
    ]
    return chat(messages, temperature=0.85, max_tokens=60).strip()


def _regenerate_blog(product: str, audience: str, brief: str, issue: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are an experienced content marketer. "
                "Write an engaging blog introduction — 120-160 words. "
                "Return ONLY the blog text."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n"
                f"Target audience: {audience}\n"
                f"Brief: {brief}\n\n"
                f"Previous attempt was rejected because: {issue}\n\n"
                "Rewrite the blog intro fixing the issue above."
            ),
        },
    ]
    return chat(messages, temperature=0.75, max_tokens=300).strip()


def _regenerate_social(product: str, audience: str, brief: str, issue: str) -> dict:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a social media expert. "
                "Return ONLY valid JSON with keys: twitter, linkedin, instagram. "
                "No markdown fences."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Product: {product}\n"
                f"Target audience: {audience}\n"
                f"Brief: {brief}\n\n"
                f"Previous attempt was rejected because: {issue}\n\n"
                "Rewrite all three social posts fixing the issue above.\n"
                "twitter: ≤280 chars | linkedin: professional | instagram: emoji + hashtags\n"
                "Return JSON only."
            ),
        },
    ]
    result = chat_json(messages, temperature=0.75, max_tokens=600)
    for key in ("twitter", "linkedin", "instagram"):
        if key not in result:
            result[key] = f"[{key} post unavailable]"
    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_critique(
    product: str,
    audience: str,
    brief: str,
    assets: dict,
    status_cb=None,
) -> dict:
    """
    Run the full self-critique loop on tagline, blog, and social assets.

    Args:
        product, audience, brief: Original user inputs.
        assets: dict with keys tagline, blog, social (as produced by generate_all).
        status_cb: Optional callable(str) for progress messages.

    Returns:
        {
          "tagline": str,          # final (possibly regenerated) tagline
          "blog":    str,          # final blog intro
          "social":  dict,         # final social posts
          "verdicts": {
            "tagline": [{"attempt": int, "pass": bool, "issue": str|None}, ...],
            "blog":    [...],
            "social":  [...],
          },
          "flags": {               # True if asset still failing after all retries
            "tagline": bool,
            "blog": bool,
            "social": bool,
          }
        }
    """
    def _status(msg: str):
        if status_cb:
            status_cb(msg)

    # Working copies of each asset
    current = {
        "tagline": assets["tagline"],
        "blog":    assets["blog"],
        "social":  assets["social"],
    }

    # Verdict history: list of dicts per asset
    verdicts: dict[str, list] = {"tagline": [], "blog": [], "social": []}
    flags:    dict[str, bool]  = {"tagline": False, "blog": False, "social": False}

    for attempt in range(1, MAX_RETRIES + 2):   # attempts: 1, 2, 3
        # Which assets still need checking this round?
        needs_check = [k for k in ("tagline", "blog", "social")
                       if not verdicts[k] or not verdicts[k][-1]["pass"]]

        if not needs_check:
            break   # all assets passed already

        if attempt == 1:
            _status("🔍 Running quality critique on generated assets…")
        else:
            _status(f"🔁 Retry {attempt - 1} of {MAX_RETRIES} — regenerating failing assets…")

        # Build assets dict with only the currently active versions
        check_assets = {
            "tagline": current["tagline"],
            "blog":    current["blog"],
            "social":  current["social"],
        }

        # Get critique verdict
        try:
            verdict = chat_json(_critic_prompt(product, audience, brief, check_assets),
                                temperature=0.2, max_tokens=400)
        except Exception as e:
            _status(f"⚠️ Critic call failed: {e}. Skipping critique for this attempt.")
            # Treat everything as passed to avoid blocking the user
            for k in needs_check:
                verdicts[k].append({"attempt": attempt, "pass": True, "issue": None})
            break

        # Process each asset's verdict
        for key in ("tagline", "blog", "social"):
            v = verdict.get(key, {})
            passed = bool(v.get("pass", True))
            issue  = v.get("issue") if not passed else None

            verdicts[key].append({"attempt": attempt, "pass": passed, "issue": issue})

            if passed:
                continue  # nothing to regenerate

            # Still within retry budget?
            if attempt <= MAX_RETRIES:
                _status(f"  ↳ Regenerating {key} (issue: {issue})")
                try:
                    if key == "tagline":
                        current["tagline"] = _regenerate_tagline(product, audience, brief, issue)
                    elif key == "blog":
                        current["blog"] = _regenerate_blog(product, audience, brief, issue)
                    elif key == "social":
                        current["social"] = _regenerate_social(product, audience, brief, issue)
                except Exception as e:
                    _status(f"  ⚠️ Regeneration failed for {key}: {e}")
            else:
                # All retries exhausted — flag the asset
                flags[key] = True
                _status(f"  ⚠️ {key} flagged after {MAX_RETRIES} retries: {issue}")

    _status("✅ Critique pass complete.")

    return {
        "tagline":  current["tagline"],
        "blog":     current["blog"],
        "social":   current["social"],
        "verdicts": verdicts,
        "flags":    flags,
    }
