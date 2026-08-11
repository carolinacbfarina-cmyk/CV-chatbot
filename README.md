# Carolina Farina — Interactive CV Chatbot
LINK: https://cv-chatbot-mauve.vercel.app

A small chat page where recruiters ask questions and Claude answers using Carolina's CV.

- **Frontend:** one static HTML file (`public/index.html`) — no build step, no framework.
- **Backend:** one Python function (`api/chat.py`) that calls the Claude API with your key.
- **Model:** `claude-sonnet-4-6`
- **Memory:** the browser keeps the full conversation and sends it with every question, so
  Claude remembers earlier questions for as long as the page stays open. Refreshing the page
  starts a fresh conversation.

The API key **never** reaches the browser — it only lives on the server.

```
cv-chatbot/
├─ public/index.html    the chat UI (HTML + CSS + JS in one file)
├─ api/chat.py          the serverless endpoint + system prompt (behaviour rules + CV)
├─ dev.py               local server (serves public/ and runs api/chat.py)
├─ requirements.txt     Python dependency (anthropic)
├─ vercel.json          routing config for Vercel
├─ .env.example         template for your API key
└─ .gitignore           keeps .env out of git
```

---

## 1. Run it locally

### Step 1 — install the dependency (once)

Open PowerShell in this folder and run:

```bash
py -m pip install -r requirements.txt
```

(On macOS/Linux use `python3 -m pip install -r requirements.txt`.)

### Step 2 — add your API key

Copy `.env.example` to a new file named `.env`, then paste your real key into it:

```bash
copy .env.example .env
```

`.env` should end up looking like:

```
ANTHROPIC_API_KEY=sk-ant-api03-...your actual key...
```

Get a key at https://console.anthropic.com → **API keys**. `.env` is git-ignored, so it will
never be committed or deployed.

### Step 3 — start the server

```bash
py dev.py
```

Then open **http://127.0.0.1:3000** and start chatting.

Stop the server with `Ctrl+C`.

**If something goes wrong,** the error appears both in the chat window and in the terminal:

| Message | What to do |
| --- | --- |
| `ANTHROPIC_API_KEY is not set` | The `.env` file is missing, misnamed, or empty. |
| `Invalid ANTHROPIC_API_KEY` | The key is wrong or was revoked — copy it again from the console. |
| `Rate limited` | Too many requests too fast; wait a few seconds. |

---

## 2. Deploy to Vercel

Vercel runs `api/chat.py` as a serverless function automatically — no extra config needed
beyond what's already in this folder.

### Step 1 — put the code on GitHub

```bash
git init
git add .
git commit -m "Interactive CV chatbot"
```

Create an empty repository on GitHub, then follow the two commands GitHub shows you
(`git remote add origin ...` and `git push -u origin main`).

Double-check that `.env` is **not** in the list when you run `git status` — it shouldn't be,
because `.gitignore` excludes it.

### Step 2 — import the project

1. Go to https://vercel.com → **Add New… → Project**.
2. Import your GitHub repository.
3. **Root Directory:** if you pushed this `cv-chatbot` folder as the whole repo, leave it as
   is. If `cv-chatbot` sits inside a bigger repo, click **Edit** and select `cv-chatbot`.
4. Framework Preset: **Other**. Leave the build settings empty.

### Step 3 — add your API key on Vercel

Before deploying, open **Environment Variables** and add:

| Name | Value |
| --- | --- |
| `ANTHROPIC_API_KEY` | your `sk-ant-...` key |

Apply it to Production, Preview, and Development.

### Step 4 — deploy

Click **Deploy**. After ~1 minute you get a public URL like
`https://your-project.vercel.app` — that's the link to send to recruiters.

Every later `git push` redeploys automatically.

> **Note on Netlify:** Netlify's default functions runtime is JavaScript, so this Python
> backend would need to be rewritten there. Vercel is the simpler path for this project.

---

## 3. Editing the CV or the behaviour rules

Both live at the top of `api/chat.py`:

- `BEHAVIOR_RULES` — the rules about tone, answer length, and not inventing facts.
- `CV` — the CV content itself.

Edit the text, save, and restart `py dev.py` locally (or push to redeploy). Nothing else
needs to change.

## 4. Cost and safety notes

- Each question sends the full CV plus the conversation so far. The CV is **prompt-cached**,
  so repeat questions in the same conversation cost roughly 10% of the normal price for that
  part.
- Answers are capped at 1024 output tokens, and the server keeps only the last 40 messages of
  a conversation, so one visitor can't run up an unbounded bill in a single session.
- The page is public once deployed — anyone with the link can chat, and every message costs a
  small amount. If you want to limit that, keep an eye on usage in the Anthropic console and
  set a monthly spend limit there.

Codex will review your output once you are all done.





