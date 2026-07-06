# 🚀 AI Content Engine Pro

> GenAI & Agentic AI Engineering — Day 3 Homework  
> Full marketing content pipeline with self-critique, voiceover, and multi-channel adaptation — **all free/near-free models**.

---

## Features

| Feature | Details |
|---|---|
| **5 Base Assets** | Tagline, blog intro, social posts (Twitter/LinkedIn/Instagram), hero image, promo video |
| **Self-Critique Loop** | AI critic grades each text asset, auto-regenerates failures (max 2 retries), flags ⚠️ if still failing |
| **Voiceover Generation** | Blog intro → TTS-ready script → MP3 via `edge-tts` (free, no API key) |
| **Multi-Channel Adaptation** | Rewrites text for B2B LinkedIn, Gen-Z TikTok, or Parents Facebook — image/video unchanged |
| **Run Persistence** | Every run saved to `runs/<timestamp>/` with all assets + critic verdicts |

---

## AI Models Used (all free)

| Modality | Model | Cost |
|---|---|---|
| Text (LLM) | `meta-llama/llama-3.3-70b-instruct:free` via OpenRouter | **Free** |
| Text (fallback) | `deepseek/deepseek-v3:free` via OpenRouter | **Free** |
| Image | [pollinations.ai](https://pollinations.ai) | **Free, no key** |
| Video | [pollinations.ai](https://pollinations.ai) (cheapest stub) | **Free, no key** |
| Voiceover TTS | `edge-tts` (Microsoft Edge TTS, local) | **Free, no key** |

---

## Quick Start

### 1. Clone / navigate to the project
```bash
cd AI-Content-EnginePro
```

### 2. Create a virtual environment & install dependencies
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Set up your API key
```bash
copy .env.example .env   # Windows
# or: cp .env.example .env  (macOS/Linux)
```
Edit `.env` and add your free OpenRouter key from [openrouter.ai/keys](https://openrouter.ai/keys).

```
OPENROUTER_API_KEY=sk-or-v1-your-key-here
```

### 4. Run the app
```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

---

## Project Structure

```
AI-Content-EnginePro/
├── app.py                      ← Streamlit UI (full pipeline)
├── requirements.txt
├── .env.example
├── engine/
│   ├── generate.py             ← Base 5 asset generation
│   ├── critic.py               ← ADDITION 1: Self-critique + retry loop
│   ├── voiceover.py            ← ADDITION 2: Script adapter + edge-tts
│   └── adapt.py                ← ADDITION 3: Channel adaptation
├── utils/
│   ├── openrouter_client.py    ← LLM wrapper (error handling, fallback)
│   └── storage.py              ← Run persistence to runs/<timestamp>/
└── runs/                       ← Auto-created; stores all run outputs
    └── 20260706_210847/
        ├── run_meta.json
        ├── hero_image.png
        ├── voiceover.mp3
        ├── voiceover_script.txt
        └── adapted_b2b_linkedin.json
```

---

## Usage

1. Enter a **product name**, **target audience**, and **brief description**.
2. Click **⚡ Generate Content Suite**.
3. Watch the pipeline progress: generate → critique → voiceover.
4. Review **Panel A** for critic verdicts (pass ✅ / regenerated 🔁 / flagged ⚠️).
5. Play or download the voiceover from **Panel B**.
6. Pick a channel in **Panel C** and click Adapt to see original vs adapted side-by-side.

---

## Bad Input Handling

The app validates inputs before running and shows a friendly inline error for:
- Empty product name
- Product name that is too short or nonsensical (all numbers/symbols)
- Empty audience or brief
- Brief shorter than 10 characters

No crash — just a clear red error message with guidance.

---

## Run Outputs (Evidence)

Each run is saved to `runs/<timestamp>/` containing:
- `run_meta.json` — full assets + critic verdict history + brief
- `hero_image.png` — generated hero image
- `voiceover.mp3` — generated audio
- `voiceover_script.txt` — adapted TTS script
- `adapted_<channel>.json` — channel adaptation result (if triggered)

---

## Reflection

See the in-app expandable section **"📖 Reflection"** at the bottom of the UI,
or read the summary:

> The **Self-Critique Loop** was the hardest addition due to prompting free-tier LLMs
> to return strict parseable JSON reliably. **RAG (Day 4)** would improve critique
> accuracy by grounding verdicts against brand guidelines. **Agents (Day 6)** would
> enable autonomous retry escalation and parallel A/B asset generation.
