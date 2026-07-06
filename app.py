"""
app.py — AI Content Engine Pro
Streamlit UI orchestrating the full pipeline:
  1. Generate 5 base assets
  2. ADDITION 1: Self-critique loop
  3. ADDITION 2: Voiceover generation (edge-tts)
  4. ADDITION 3: Multi-channel adaptation
"""

import os
import base64
import tempfile
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Page config — must be first Streamlit call
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Content Engine Pro",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Dark-theme CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
  /* ── Base ─────────────────────────────────────────────────────────── */
  html, body, [data-testid="stAppViewContainer"] {
    background-color: #0d0d14;
    color: #e8e8f0;
    font-family: 'Inter', 'Segoe UI', sans-serif;
  }
  [data-testid="stSidebar"] { background-color: #13131f; }

  /* ── Cards ────────────────────────────────────────────────────────── */
  .asset-card {
    background: #1a1a2e;
    border: 1px solid #2a2a45;
    border-radius: 12px;
    padding: 18px 20px;
    margin-bottom: 14px;
  }
  .asset-card h4 {
    color: #7c6af7;
    margin: 0 0 10px 0;
    font-size: 0.85rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }
  .asset-card p { margin: 0; line-height: 1.65; }

  /* ── Status pills ─────────────────────────────────────────────────── */
  .pill {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-right: 6px;
  }
  .pill-pass   { background: #1a3d2b; color: #4ade80; border: 1px solid #2d6a47; }
  .pill-retry  { background: #3d3110; color: #fbbf24; border: 1px solid #6a500d; }
  .pill-fail   { background: #3d1010; color: #f87171; border: 1px solid #6a1f1f; }

  /* ── Section headers ──────────────────────────────────────────────── */
  .section-header {
    font-size: 1.1rem;
    font-weight: 700;
    color: #a78bfa;
    border-bottom: 1px solid #2a2a45;
    padding-bottom: 6px;
    margin: 28px 0 16px 0;
  }

  /* ── Comparison table ─────────────────────────────────────────────── */
  .compare-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #6b7280;
    margin-bottom: 4px;
  }

  /* ── Streamlit overrides ──────────────────────────────────────────── */
  .stButton > button {
    background: linear-gradient(135deg, #7c6af7, #5b47d4);
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 28px;
    font-weight: 600;
    font-size: 1rem;
    transition: opacity 0.2s;
  }
  .stButton > button:hover { opacity: 0.85; }
  .stTextInput > div > div > input,
  .stTextArea > div > div > textarea {
    background: #1a1a2e;
    border: 1px solid #2a2a45;
    color: #e8e8f0;
    border-radius: 8px;
  }
  .stSelectbox > div > div {
    background: #1a1a2e;
    border: 1px solid #2a2a45;
    border-radius: 8px;
    color: #e8e8f0;
  }
  [data-testid="stExpander"] {
    background: #13131f;
    border: 1px solid #2a2a45;
    border-radius: 8px;
  }
  .stAlert { border-radius: 8px; }
  audio { width: 100%; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helper / rendering utilities
# ---------------------------------------------------------------------------

def pill(label: str, kind: str) -> str:
    """Return an HTML status pill. kind: 'pass' | 'retry' | 'fail'"""
    icons = {"pass": "✅", "retry": "🔁", "fail": "⚠️"}
    return f'<span class="pill pill-{kind}">{icons.get(kind,"")} {label}</span>'


def card(title: str, body: str) -> str:
    """Return an HTML asset card."""
    return f'<div class="asset-card"><h4>{title}</h4><p>{body}</p></div>'


def audio_player_html(mp3_path: str) -> str:
    """Embed an HTML5 audio player with inline base64 data."""
    data = Path(mp3_path).read_bytes()
    b64  = base64.b64encode(data).decode()
    return (
        f'<audio controls style="width:100%;border-radius:8px;">'
        f'<source src="data:audio/mp3;base64,{b64}" type="audio/mp3">'
        f'Your browser does not support the audio element.</audio>'
    )


def validate_inputs(product: str, audience: str, brief: str) -> str | None:
    """
    Return an error message if inputs are invalid, else None.
    Satisfies the spec requirement: 'gracefully handle at least one bad input'.
    """
    if not product.strip():
        return "❌ Product name cannot be empty. Please enter a product name."
    if len(product.strip()) < 2:
        return "❌ Product name is too short. Please be more descriptive."
    if not audience.strip():
        return "❌ Target audience cannot be empty."
    if not brief.strip():
        return "❌ Brief/description cannot be empty."
    if len(brief.strip()) < 10:
        return "❌ Brief is too short — please add more detail about the product."
    # Nonsensical input check (all numbers, random symbols)
    import re
    if re.fullmatch(r'[\d\W]+', product.strip()):
        return "❌ Product name doesn't look valid. Please enter a real product name."
    return None


def section(title: str):
    st.markdown(f'<div class="section-header">{title}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# App header
# ---------------------------------------------------------------------------
st.markdown("""
<div style="text-align:center; padding: 32px 0 8px 0;">
  <h1 style="font-size:2.4rem; font-weight:800; color:#a78bfa; margin:0;">
    🚀 AI Content Engine Pro
  </h1>
  <p style="color:#6b7280; margin:8px 0 0 0; font-size:1.05rem;">
    Generate · Critique · Voiceover · Adapt — all for free
  </p>
</div>
<hr style="border-color:#2a2a45; margin: 16px 0 28px 0;">
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Input form
# ---------------------------------------------------------------------------
section("📋 Product Brief")

col1, col2 = st.columns([1, 1], gap="large")

with col1:
    product  = st.text_input(
        "Product Name *",
        placeholder="e.g. NovaBrew Smart Coffee Maker",
        help="The product or service you want to market.",
    )
    audience = st.text_input(
        "Target Audience *",
        placeholder="e.g. busy professionals aged 25-40",
        help="Who you are marketing to.",
    )

with col2:
    brief = st.text_area(
        "Product Brief / Description *",
        placeholder=(
            "e.g. NovaBrew is a Wi-Fi connected coffee maker that learns your "
            "schedule and brews your perfect cup automatically every morning. "
            "Stainless steel design, app-controlled, $129."
        ),
        height=130,
        help="Key features, tone, unique selling points.",
    )

generate_btn = st.button("⚡ Generate Content Suite", use_container_width=False)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------
for key in ("run_results", "run_dir", "voiceover_path", "voiceover_script", "adapted"):
    if key not in st.session_state:
        st.session_state[key] = None


# ---------------------------------------------------------------------------
# Pipeline execution
# ---------------------------------------------------------------------------
if generate_btn:
    # --- Input validation ---
    err = validate_inputs(product, audience, brief)
    if err:
        st.error(err)
        st.stop()

    # Lazy imports (keep startup fast)
    from engine.generate  import generate_all
    from engine.critic    import run_critique
    from engine.voiceover import generate_voiceover
    from utils.storage    import (
        make_run_dir, save_run_meta, save_image,
        save_audio, save_voiceover_script,
    )

    st.session_state.run_results     = None
    st.session_state.voiceover_path  = None
    st.session_state.voiceover_script = None
    st.session_state.adapted         = None

    progress_area = st.empty()
    status_msgs   = []

    def status_cb(msg: str):
        status_msgs.append(msg)
        progress_area.info("  \n".join(status_msgs[-6:]))  # show last 6 messages

    try:
        # ── Step 1: Generate base 5 assets ────────────────────────────
        status_cb("🎬 Starting generation pipeline…")
        assets = generate_all(product, audience, brief, status_cb=status_cb)

        # ── Step 2 (ADDITION 1): Self-critique loop ────────────────────
        status_cb("🔍 Running self-critique loop…")
        critique_result = run_critique(
            product, audience, brief,
            assets={
                "tagline": assets["tagline"],
                "blog":    assets["blog"],
                "social":  assets["social"],
            },
            status_cb=status_cb,
        )

        # Merge critique results back into assets
        assets["tagline"] = critique_result["tagline"]
        assets["blog"]    = critique_result["blog"]
        assets["social"]  = critique_result["social"]

        # ── Step 3 (ADDITION 2): Voiceover ────────────────────────────
        status_cb("🎙️ Generating voiceover…")
        run_dir = make_run_dir()
        vo_path = str(run_dir / "voiceover.mp3")

        try:
            vo_script, vo_audio = generate_voiceover(
                blog_intro=assets["blog"],
                product=product,
                output_path=vo_path,
                status_cb=status_cb,
            )
            st.session_state.voiceover_path   = vo_audio
            st.session_state.voiceover_script = vo_script
        except Exception as vo_err:
            status_cb(f"⚠️ Voiceover failed (non-fatal): {vo_err}")
            st.session_state.voiceover_path   = None
            st.session_state.voiceover_script = None

        # ── Save run artefacts ─────────────────────────────────────────
        status_cb("💾 Saving run artefacts…")
        save_image(run_dir, assets.get("image"))

        if st.session_state.voiceover_path:
            save_voiceover_script(run_dir, st.session_state.voiceover_script or "")

        run_meta = {
            "brief":    {"product": product, "audience": audience, "brief": brief},
            "assets":   {
                "tagline": assets["tagline"],
                "blog":    assets["blog"],
                "social":  assets["social"],
                "video":   assets.get("video"),
            },
            "verdicts": critique_result["verdicts"],
            "flags":    critique_result["flags"],
            "voiceover_script": st.session_state.voiceover_script,
        }
        save_run_meta(run_dir, run_meta)
        st.session_state.run_dir = str(run_dir)

        # ── Store full result in session state ─────────────────────────
        st.session_state.run_results = {
            "assets":   assets,
            "verdicts": critique_result["verdicts"],
            "flags":    critique_result["flags"],
            "product":  product,
            "audience": audience,
            "brief":    brief,
        }

        progress_area.success(f"✅ Pipeline complete! Run saved to: `{run_dir}`")

    except EnvironmentError as e:
        progress_area.error(str(e))
        st.stop()
    except Exception as e:
        progress_area.error(f"❌ Pipeline error: {e}")
        st.stop()


# ---------------------------------------------------------------------------
# Results display — only shown when there are results in session state
# ---------------------------------------------------------------------------
if st.session_state.run_results:
    res      = st.session_state.run_results
    assets   = res["assets"]
    verdicts = res["verdicts"]
    flags    = res["flags"]
    _product  = res["product"]
    _audience = res["audience"]
    _brief    = res["brief"]

    st.markdown("---")

    # ── Generated Asset Suite ──────────────────────────────────────────
    section("🎨 Generated Content Suite")

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        # Tagline
        st.markdown(card("💬 Tagline", assets["tagline"]), unsafe_allow_html=True)

        # Blog intro
        st.markdown(
            card("📝 Blog Introduction", assets["blog"].replace("\n", "<br>")),
            unsafe_allow_html=True,
        )

        # Social posts
        social = assets["social"]
        st.markdown(
            card(
                "📱 Social Posts",
                f"<b>🐦 Twitter/X:</b><br>{social.get('twitter','')}<br><br>"
                f"<b>💼 LinkedIn:</b><br>{social.get('linkedin','')}<br><br>"
                f"<b>📸 Instagram:</b><br>{social.get('instagram','')}",
            ),
            unsafe_allow_html=True,
        )

    with col_right:
        # Hero image
        st.markdown('<div class="asset-card"><h4>🖼️ Hero Image</h4>', unsafe_allow_html=True)
        if assets.get("image"):
            st.image(assets["image"], use_container_width=True)
        else:
            st.info("Hero image unavailable — pollinations.ai may be temporarily down.")
        st.markdown("</div>", unsafe_allow_html=True)

        # Promo video
        st.markdown('<div class="asset-card"><h4>🎬 Promo Video</h4>', unsafe_allow_html=True)
        video_url = assets.get("video")
        if video_url:
            st.video(video_url)
        else:
            st.info("Promo video unavailable.")
        st.markdown("</div>", unsafe_allow_html=True)


    # ── Panel A — Self-Critique Verdict (ADDITION 1) ───────────────────
    st.markdown("---")
    section("🔍 Panel A — Self-Critique Verdicts")

    def render_asset_verdict(asset_name: str, history: list, flagged: bool):
        """Render verdict pills + expandable history for one asset."""
        last = history[-1] if history else {}

        if flagged:
            status_pill = pill(f"FAILED after {len(history)} attempt(s)", "fail")
            last_issue  = last.get("issue", "Unknown issue")
        elif last.get("pass"):
            n_attempts = len(history)
            if n_attempts == 1:
                status_pill = pill("PASSED (1st try)", "pass")
            else:
                status_pill = pill(f"PASSED (attempt {n_attempts})", "retry")
        else:
            status_pill = pill("REVIEWING…", "retry")

        cols = st.columns([3, 1])
        with cols[0]:
            st.markdown(
                f"**{asset_name.upper()}** — {status_pill}",
                unsafe_allow_html=True,
            )
            if flagged:
                st.markdown(
                    f'<small style="color:#f87171;">Last issue: {last_issue}</small>',
                    unsafe_allow_html=True,
                )

        with st.expander(f"Show verdict history for {asset_name}", expanded=False):
            if not history:
                st.write("No verdict history available.")
            for v in history:
                attempt_n = v.get("attempt", "?")
                passed    = v.get("pass", False)
                issue     = v.get("issue")
                icon      = "✅" if passed else "❌"
                st.markdown(
                    f"{icon} **Attempt {attempt_n}** — "
                    f"{'Passed' if passed else f'Failed: _{issue}_'}"
                )

    vc1, vc2, vc3 = st.columns(3, gap="medium")
    with vc1:
        render_asset_verdict("Tagline", verdicts.get("tagline", []), flags.get("tagline", False))
    with vc2:
        render_asset_verdict("Blog", verdicts.get("blog", []), flags.get("blog", False))
    with vc3:
        render_asset_verdict("Social", verdicts.get("social", []), flags.get("social", False))


    # ── Panel B — Voiceover (ADDITION 2) ──────────────────────────────
    st.markdown("---")
    section("🎙️ Panel B — Voiceover")

    if st.session_state.voiceover_path and Path(st.session_state.voiceover_path).exists():
        # Inline audio player
        st.markdown(
            audio_player_html(st.session_state.voiceover_path),
            unsafe_allow_html=True,
        )

        # Download button
        with open(st.session_state.voiceover_path, "rb") as f:
            st.download_button(
                label="⬇️ Download voiceover.mp3",
                data=f,
                file_name="voiceover.mp3",
                mime="audio/mpeg",
            )

        # Expandable script
        if st.session_state.voiceover_script:
            with st.expander("📜 View voiceover script (adapted from blog intro)", expanded=False):
                st.text(st.session_state.voiceover_script)
    else:
        st.warning(
            "⚠️ Voiceover audio was not generated. "
            "Check that `edge-tts` is installed (`pip install edge-tts`) "
            "and that you have internet access."
        )

    # ── Panel C — Channel Adaptation (ADDITION 3) ─────────────────────
    st.markdown("---")
    section("🎯 Panel C — Multi-Channel Adaptation")

    from engine.adapt import AVAILABLE_CHANNELS, adapt_for_channel
    from utils.storage import save_adaptation

    channel = st.selectbox(
        "Select target channel:",
        options=["— pick a channel —"] + AVAILABLE_CHANNELS,
        index=0,
    )

    if channel and channel != "— pick a channel —":
        adapt_btn = st.button(f"🔄 Adapt for {channel}", key="adapt_btn")

        if adapt_btn:
            with st.spinner(f"🎯 Adapting content for {channel}…"):
                try:
                    adapted = adapt_for_channel(
                        product=_product,
                        audience=_audience,
                        brief=_brief,
                        tagline=assets["tagline"],
                        blog=assets["blog"],
                        social=assets["social"],
                        channel=channel,
                    )
                    st.session_state.adapted = adapted

                    # Save adaptation artefact
                    if st.session_state.run_dir:
                        save_adaptation(
                            Path(st.session_state.run_dir), channel, adapted
                        )
                except Exception as e:
                    st.error(f"❌ Adaptation failed: {e}")

        # Display adaptation result
        if st.session_state.adapted and st.session_state.adapted.get("channel") == channel:
            ad = st.session_state.adapted
            st.success(f"✅ Showing adaptation for **{channel}**")

            # Side-by-side: Original vs Adapted
            orig_col, adapt_col = st.columns(2, gap="large")

            with orig_col:
                st.markdown("**🔵 Original**")
                st.markdown(card("💬 Tagline", assets["tagline"]), unsafe_allow_html=True)
                st.markdown(
                    card("📝 Blog", assets["blog"].replace("\n", "<br>")),
                    unsafe_allow_html=True,
                )
                ad_social = assets["social"]
                st.markdown(
                    card(
                        "📱 Social",
                        f"<b>Twitter:</b> {ad_social.get('twitter','')}<br><br>"
                        f"<b>LinkedIn:</b> {ad_social.get('linkedin','')}<br><br>"
                        f"<b>Instagram:</b> {ad_social.get('instagram','')}",
                    ),
                    unsafe_allow_html=True,
                )

            with adapt_col:
                st.markdown(f"**🟣 Adapted — {channel}**")
                st.markdown(card("💬 Tagline", ad.get("tagline", "")), unsafe_allow_html=True)
                st.markdown(
                    card("📝 Blog", str(ad.get("blog", "")).replace("\n", "<br>")),
                    unsafe_allow_html=True,
                )
                ad_soc = ad.get("social", {})
                if isinstance(ad_soc, dict):
                    social_body = (
                        f"<b>Twitter:</b> {ad_soc.get('twitter','')}<br><br>"
                        f"<b>LinkedIn:</b> {ad_soc.get('linkedin','')}<br><br>"
                        f"<b>Instagram:</b> {ad_soc.get('instagram','')}"
                    )
                else:
                    social_body = str(ad_soc)
                st.markdown(card("📱 Social", social_body), unsafe_allow_html=True)

            # Image & video — unchanged
            st.markdown("---")
            st.markdown(
                '<p style="color:#6b7280; font-size:0.85rem;">'
                '🖼️ Hero image and 🎬 promo video are <b>unchanged</b> for all channel adaptations.</p>',
                unsafe_allow_html=True,
            )
            img_c, vid_c = st.columns(2, gap="large")
            with img_c:
                st.caption("🖼️ Hero Image (unchanged)")
                if assets.get("image"):
                    st.image(assets["image"], use_container_width=True)
            with vid_c:
                st.caption("🎬 Promo Video (unchanged)")
                if assets.get("video"):
                    st.video(assets["video"])


# ---------------------------------------------------------------------------
# Footer — reflection paragraph (spec requirement)
# ---------------------------------------------------------------------------
st.markdown("---")
with st.expander("📖 Reflection: Hardest addition + what RAG/agents would improve", expanded=False):
    st.markdown("""
**Which addition was hardest?**

The **Self-Critique Loop (Addition 1)** was the most challenging to get right.
The difficulty lay in prompting the critic LLM to return *strict, parseable JSON*
reliably — free-tier models occasionally wrap their output in markdown fences or
add conversational text before the JSON block, requiring robust fence-stripping
and fallback handling. Calibrating the fail conditions so the critic isn't too
strict (causing infinite regeneration loops) or too lenient (passing bad content)
also required careful prompt engineering.

**How Day 4 (RAG) or Day 6 (Agents) would improve this:**

*RAG (Day 4):* The critic currently judges assets purely against the user-typed
brief, which is imprecise. With a RAG pipeline, we could ground the critic against
a retrieved knowledge base of brand guidelines, competitor analyses, and
industry-specific tone-of-voice documents — making verdicts far more accurate and
brand-consistent.

*Agents (Day 6):* The current pipeline is a fixed sequential chain. An agent
architecture would let the system *autonomously decide* whether to retry, escalate
to a stronger model, or request human clarification when all retries fail. An agent
could also orchestrate parallel A/B generation — spawning two versions of each
asset simultaneously and using an LLM-as-judge to pick the winner — something the
current linear pipeline cannot easily support.
""")

st.markdown(
    '<p style="text-align:center; color:#3a3a5c; font-size:0.78rem; margin-top:24px;">'
    "AI Content Engine Pro · GenAI & Agentic AI Engineering Day 3 · Free models only"
    "</p>",
    unsafe_allow_html=True,
)
