# Content Engine Pro — Project Specification

**Course:** GenAI & Agentic AI Engineering · Day 3 Homework
**Base:** Extends the Day 3 lab "Content Engine" (5 AI calls, 1 button)
**Goal:** Level up the lab prototype into a production-aware system with self-critique, a new modality (voiceover), and multi-channel adaptation.

---

## 1. Objective

Take the existing lab Content Engine (tagline, blog intro, social posts, hero image, promo video) and add:

1. **Self-Critique Loop** — an AI critic grades each text asset and triggers auto-regeneration on failure (max 2 retries).
2. **Voiceover Generation** — converts the blog intro into a TTS-ready script and generates playable audio.
3. **Multi-Channel Adaptation** — rewrites text assets for a different audience/channel while keeping image and video unchanged.

No new scaffold — this builds on top of the existing Streamlit app and OpenRouter/API wiring already in place.

---

## 2. Functional Requirements

### 2.1 Existing Base (must remain working)
| Asset | Source |
|---|---|
| Tagline | LLM text call |
| Blog intro | LLM text call |
| Social posts | LLM text call |
| Hero image | Image-gen call |
| Promo video | Video-gen call |

### 2.2 Addition 1 — Self-Critique Loop
- A **critic prompt** reviews `tagline`, `blog`, and `social` against the original brief.
- Critic returns strict JSON:
  ```json
  {
    "tagline": { "pass": bool, "issue": string|null },
    "blog":    { "pass": bool, "issue": string|null },
    "social":  { "pass": bool, "issue": string|null }
  }
  ```
- Fail conditions: tone mismatch, audience ignored, length exceeded, product description contradicted.
- **Behavior:**
  - Runs automatically before any output is shown to the user.
  - On failure, regenerate the failing asset with the critic's `issue` injected as feedback.
  - Max **2 retries** per asset.
  - If still failing after 2 retries, show the asset anyway with a visible **⚠️ warning flag** and the last issue text.
- Store and display the full verdict history (attempt 1, 2, 3) for transparency/debugging.

### 2.3 Addition 2 — Voiceover Generation
- A **script adapter prompt** rewrites the (possibly regenerated) blog intro into a voiceover script:
  - Adds commas for breath pauses, ellipses for dramatic pauses.
  - Max 15 words per sentence.
  - Strips visual references ("as you can see...", "pictured above...", etc.) — output text only.
- The adapted script is sent to a **TTS engine** to produce audio.
- Output must be:
  - Playable inline in the app (HTML5 audio player), **and**
  - Downloadable/saved as `.mp3`.

### 2.4 Addition 3 — Multi-Channel Adaptation
- A dropdown with at least three channel presets:
  - **B2B LinkedIn**
  - **Gen-Z TikTok**
  - **Parents Facebook**
- Selecting a channel sends `tagline`, `blog`, `social` to an **adaptation prompt** that:
  - Rewrites tone, vocabulary, and emoji usage for the target channel.
  - Returns JSON with the same three keys (`tagline`, `blog`, `social`).
- **Image and video assets are never regenerated** — only text is adapted.
- Live preview updates the panel in place when the channel changes.

### 2.5 Cross-Cutting Rules
- Must run successfully on **at least 2 different products** (capture both runs, including critic verdicts).
- Must **gracefully handle at least one bad input** (e.g., empty product name, nonsensical audience) — no crash, show a friendly inline error instead.
- Code must have **clear comments marking each of the 3 additions** (e.g., `# --- ADDITION 1: SELF-CRITIQUE ---`).
- A written one-paragraph reflection: which addition was hardest, and what Day 4 (RAG/retrieval) or Day 6 (agents) techniques would improve it.

---

## 3. Non-Functional Requirements

- **Cost:** Use free or near-free AI models only (see Section 5).
- **Resilience:** Handle API errors (rate limits, invalid model IDs, billing errors) without crashing the Streamlit app — show a toast/inline error and allow retry.
- **Latency/UX:** Show progress indicators for each pipeline stage (critique running, retry N of 2, generating voiceover, adapting channel) so the user isn't staring at a blank screen.
- **Reproducibility:** Every run's outputs (assets + critic verdicts + audio file) should be saved locally (e.g., `/runs/<timestamp>/`) so the two required captured runs can be submitted as evidence.

---

## 4. Recommended Architecture

```
app.py                     — Streamlit UI, orchestrates pipeline
├── engine/
│   ├── generate.py        — existing 5 base asset calls (tagline, blog, social, image, video)
│   ├── critic.py          — ADDITION 1: critique + retry loop
│   ├── voiceover.py        — ADDITION 2: script adapter + TTS call
│   └── adapt.py            — ADDITION 3: channel adaptation
├── utils/
│   ├── openrouter_client.py — wraps chat completion calls, handles errors/retries
│   ├── cost_tracker.py      — optional stretch: logs tokens + est. cost
│   └── storage.py           — saves each run's outputs to disk
└── runs/                    — captured run outputs for submission
```

### Suggested pipeline flow
1. User enters product name + audience + brief.
2. Generate base 5 assets (existing lab code).
3. **Critic pass** on tagline/blog/social → regenerate failures (≤2 retries) → flag if still failing.
4. **Voiceover pass**: adapt blog intro → TTS → display player + save `.mp3`.
5. User picks a **channel** from dropdown → adaptation call → live preview (text only; image/video untouched).
6. Save full run (all assets + verdicts + audio path) to `/runs/`.

---

## 5. Free / Cheap AI Model Recommendations

All of these are usable via **OpenRouter** (same provider already used in the lab) or free-tier direct APIs. Pick based on the modality needed.

| Modality | Model | Notes |
|---|---|---|
| Text (critic, script adapter, channel adapt) | `meta-llama/llama-3.3-70b-instruct:free` | Already validated working in Day 2/3 labs; free tier on OpenRouter |
| Text (alternative/backup) | `deepseek/deepseek-v3:free` | Confirmed working free model; good fallback if Llama free tier is rate-limited |
| Image (hero image) | `openai/dall-e-3` via OpenRouter, or `stabilityai/stable-diffusion-xl` (often free/cheap tier) | Already used in Day 3 lab |
| Video (promo video) | Runway `gen3a_turbo` | Already wired in from the lab; keep as-is |
| **TTS / Voiceover (new)** | **`edge-tts`** (Microsoft Edge's free, no-API-key Python TTS library) | Completely free, no API key, good voice quality, runs locally via `pip install edge-tts` |
| TTS alternative (higher quality, still cheap) | ElevenLabs free tier (limited monthly characters) | Use only if `edge-tts` quality isn't sufficient — has a free quota but is not unlimited |
| TTS alternative (offline, zero cost) | `pyttsx3` | Fully offline, no internet needed, lower voice quality than edge-tts |

**Recommendation:** Use `edge-tts` for the voiceover addition — it's free, requires no API key/billing setup (avoiding the 402 billing errors already hit in Day 2), and integrates easily in Python:
```python
import edge_tts
communicate = edge_tts.Communicate(text=script, voice="en-US-AriaNeural")
await communicate.save("voiceover.mp3")
```

For all LLM calls (critic, script adapter, channel adapt), reuse the same `meta-llama/llama-3.3-70b-instruct:free` client already configured — this avoids needing new API keys or billing setup.

---

## 6. UI / UX Specification

Goal: an attractive, dark-themed, clearly-structured extension of the existing lab UI (consistent with the "dark-themed Streamlit UI with animated pipeline visualizers" style from Day 2).

### Layout
1. **Top section (existing):** Input form — product name, audience, brief/description. Generate button.
2. **Middle section (existing):** Generated suite — tagline, blog intro, social posts, hero image, video, laid out in a card grid.
3. **New panels (below the suite), added in this order:**

   **Panel A — Self-Critique Verdict**
   - A status strip per asset (tagline / blog / social) with:
     - ✅ green pill = passed
     - 🔁 yellow pill = regenerated (shows attempt number)
     - ⚠️ red pill = failed after 2 retries (shows issue text on hover/expand)
   - Collapsible "show verdict history" to see all attempts.

   **Panel B — Voiceover**
   - Inline audio player (HTML5 `<audio>` control, dark-themed).
   - "Download .mp3" button.
   - Small expandable text box showing the adapted voiceover script (for transparency).

   **Panel C — Channel Adaptation**
   - Dropdown: `B2B LinkedIn | Gen-Z TikTok | Parents Facebook`.
   - On selection, text assets update **in a live preview card** below the dropdown (side-by-side "Original vs Adapted" view is a nice touch).
   - Image/video thumbnails shown unchanged alongside, labeled "unchanged."

### Visual Style
- Keep the established **dark theme** (near-black background, high-contrast text, accent color e.g. electric blue/violet).
- Use subtle **animated transitions** for pipeline stages (e.g., a progress bar/spinner labeled "Running critique...", "Retry 1 of 2...", "Generating voiceover...").
- Status pills/badges (pass/retry/fail) with color coding for at-a-glance scanning.
- Card-based layout with consistent padding/rounded corners for each asset type, matching the existing lab's visual language.
- Mobile-responsive isn't required (this is a Streamlit desktop-first tool) but keep columns from breaking below ~900px.

---

## 7. Stretch Goals (optional, for extra credit)

| Stretch | Description |
|---|---|
| A/B testing with LLM-as-judge | Generate 2 versions of each text asset; a separate LLM call judges and picks the better one |
| Campaign brief PDF export | Export the full suite (all assets + verdicts) as a formatted PDF deck |
| Cost tracker | Log token counts + estimated cost per call; show running total in UI |
| Multilingual | Regenerate all text assets in a user-selected language |

---

## 8. Submission Checklist

- [ ] Extended code with clear `# ADDITION 1/2/3` comments
- [ ] Two captured runs (different products) showing:
  - [ ] Critic verdicts (including any regenerations)
  - [ ] Voiceover audio file
  - [ ] At least one channel adaptation
- [ ] One bad-input case handled gracefully, captured as evidence
- [ ] One-paragraph reflection: hardest addition + what RAG (Day 4) or agents (Day 6) would improve
