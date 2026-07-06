# Dispatch — AI Cold Email Writer

A complete, production-ready Flask web app that generates personalized
cold outreach emails using the Anthropic Claude API. Themed around the idea
of a hand-sealed airmail letter, with a form on the left and a live "letter"
preview on the right.

## Features

- Generates a subject line, body, and optional P.S. line from a short brief
- Tone selector: Professional, Casual, Bold, Friendly
- Length selector: Short, Medium, Long
- One-click follow-up email generation based on the original context
- Copy to clipboard and download as `.txt`
- Clean error handling for missing/invalid API keys, rate limits, and
  connection issues — the user always sees a readable message, never a stack trace
- Responsive, accessible UI (keyboard focus states, reduced-motion support)

## Project structure

```
ai-cold-email-writer/
├── app.py                  # Flask app: routes, validation, Gemini API calls
├── requirements.txt        # Python dependencies
├── .env.example            # Template for required environment variables
├── .gitignore
├── templates/
│   └── index.html          # Single-page UI
└── static/
    ├── css/style.css       # "Airmail" design system
    └── js/script.js        # Form handling + fetch calls to the API
```

## Setup

1. **Create and activate a virtual environment** (recommended):

   ```bash
   python -m venv venv
   source venv/bin/activate      # macOS / Linux
   venv\Scripts\activate         # Windows
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure your API key:**

   ```bash
   cp .env.example .env
   ```

   Then open `.env` and set:

   ```
   Gemini_API_KEY=your_real_key_here
   ```

   Get a key at https://aistudio.google.com/

4. **Run the app:**

   ```bash
   python app.py
   ```

5. Open **http://127.0.0.1:5000** in your browser.

## Configuration reference (`.env`)

| Variable            | Required | Default            | Description                                  |
|---------------------|----------|---------------------|-----------------------------------------------|
| `Gemini_API_KEY` | Yes      | —                    | Your Gemini API key                       |
| `Gemini_MODEL`      | No       | `Gemini 2.0 flash`    | Model used for generation                    |
| `FLASK_SECRET_KEY`  | No       | dev key              | Flask session secret (set a real one in prod)|
| `FLASK_DEBUG`       | No       | `true`               | Enables Flask's debug/reload mode            |
| `PORT`              | No       | `5000`               | Port the dev server listens on               |

## How generation works

1. The form collects sender/recipient details, the value proposition, an
   optional pain point, and a call to action.
2. `app.py` builds a strict system prompt (Claude must return JSON only)
   plus a user prompt describing the specific email to write.
3. The Gemini API responds; the app parses the JSON and returns
   `{subject, body, ps_line}` to the frontend.
4. The frontend renders it inside the "letter" panel.

## Deploying to production

- Set `FLASK_DEBUG=false` and provide a strong `FLASK_SECRET_KEY`.
- Run behind a production WSGI server, e.g.:

  ```bash
  pip install gunicorn
  gunicorn -w 4 -b 0.0.0.0:8000 app:app
  ```

- Never commit your `.env` file — it's already excluded via `.gitignore`.

## Troubleshooting

- **"No Gemini API key found"** — make sure `.env` exists (not just
  `.env.example`) and the app was restarted after adding the key.
- **401 Invalid API key** — double-check the key was copied correctly and
  has not been revoked in the Gemini Console.
- **429 Rate limit reached** — wait a few seconds and try again, or check
  your usage limits in the Gemini Console.
