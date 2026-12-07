# URL-to-Agent Onboarding Engine

A command-line demo that collects public business website pages, extracts a business profile with Gemini, and creates a Retell voice agent after you review the profile. This is a demo, not a production booking or medical service. No booking integration is connected.

## Setup on Linux

Requires Python 3.11+ and internet access. In a terminal in this folder:

```bash
cd ..
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-local.txt
cp -n .env.example .env
nano .env
cd project-1-url-to-voice
```

Create an API key in [Google AI Studio](https://aistudio.google.com/app/apikey) and a Retell API key in your [Retell dashboard](https://dashboard.retellai.com/). Add them after the equals signs in the workspace root `.env`, save (Ctrl+O, Enter) and exit (Ctrl+X). Never share or commit this file. Check each provider's current free limits, privacy terms and billing before using the APIs. You can select a different model or Retell voice in `.env`.

## Browser interface

Run `source ../.venv/bin/activate` then `streamlit run app.py --server.address 127.0.0.1`. Open the Local URL printed in the terminal (usually http://localhost:8501). Enter a website and select Read website. The app advances to the review screen, then moves to agent creation when the reviewed profile is saved. Use the back buttons to revisit earlier steps. The editor uses JSON; changing fields requires valid JSON. To stop the app, press Ctrl+C in the terminal.

## Command-line use

```bash
python -m onboarding.main prepare https://example.com/
```

Replace the example URL with a real public business website. The command prints the path to `profile.json`. Open that file and compare every field to the source pages, especially prices, policies, hours, and contact information; correct or remove anything unsupported. Pages are stored in `data/` with a manifest. Missing fields remain blank. Gemini can make mistakes even when a quote appears; the warning only checks whether the quote occurs in the text, not whether it supports the claim. Crawl and extraction are cached. Use `--recrawl` to fetch again or `--reextract` to regenerate from cached pages (this overwrites the reviewed profile).

After review, create a demo in your Retell account:

```bash
python -m onboarding.main create https://example.com/
```

Use the **identical URL** for both commands. The command saves IDs in `retell_resources.json` after each successful API call so a retry can continue after most failures. If a request times out after Retell created a resource, check the dashboard before retrying: a duplicate may otherwise be created. Existing resources are reused, so edits to the profile after creation do not update them. For a fresh run, use a separate URL or remove the local resource record only after deciding what to do with the existing Retell resources.

Open the Retell dashboard, find the demo agent by name or ID, wait for knowledge-base indexing, and use the dashboard's test call. Test known and unknown prices, hours, policies, medical emergencies, and requests to book. The agent cannot make a booking or actually send a follow-up. Do not attach a real business's phone number or serve its customers without permission. Keep the demo clearly labelled.

## Evaluation

Repeat on three different sites for the minimum milestone. Manually compare extracted fields with each website and record correct, incorrect and missing counts, elapsed time and any crawl failures. Do not invent results. If a site is blocked, requires JavaScript, or disallows crawling, choose another site. Make a short recording only after checking the agent's answers.

## Limits

The crawler stays on the supplied hostname, checks robots.txt, waits between pages, caps successful pages at 15, and caches text. Some JavaScript-only pages will not extract. It is intended to run locally on trusted, public websites; it is not hardened as a publicly exposed URL-fetching service. It does not handle calendars, real bookings, phone numbers, or automatic updates. Remote API calls and voice tests may consume credits. Agent creation and end-to-end behavior require working API keys and account access.


#### commands to run 
cd "/home/user/portfolio and projects"
source ../.venv/bin/activate
python -m onboarding.main prepare https://YOUR-WEBSITE.com/



python -m onboarding.main create https://YOUR-WEBSITE.com/
## Voice demo page

The `voice_demo/` page is an independent static page for testing a published Retell voice agent without a Retell login. In Retell create a **public key** for web calls and apply Retell's available origin/agent restrictions and abuse controls. Add `RETELL_PUBLIC_KEY` and `RETELL_DEMO_AGENT_ID` to `.env`; the public key is separate from your secret `RETELL_API_KEY`. Run `python make_voice_demo.py` and then `python -m http.server 8000 --bind 127.0.0.1 --directory voice-demo-output`; open `http://127.0.0.1:8000/`. Browser microphone access requires localhost or HTTPS. The page and public key can be shared only after the agent's facts have been reviewed and a spending/abuse strategy is in place. Retell usage draws on your account. Publishing the agent in Retell may be required for public calls. Do not copy `.env` to a website.

The Streamlit builder remains a local single-user demo. It has no multi-user isolation, authentication, usage quotas, or internet-facing crawler protections; do not expose it publicly. Hosting the voice page does not host this Python builder. A shareable builder requires separate secure hosting and further work.

## Add the voice widget to a business website

The Streamlit app is an admin workspace; visitors should not be given access to it. After reviewing and testing the agent, open **Website installation (admin only)** in the app to copy the Retell voice widget snippet. Create a Retell public key, allow the target domain, and publish the reviewed agent as needed. The website owner or an authorized developer must add the snippet to their website. Visitors will see the voice widget and won't need a Retell login. Installing it requires access to the business website; generating the snippet does not install it. Calls use the Retell account's credits.

Tracking parameters such as `utm_source` are removed when selecting a cached profile; other query parameters remain distinct. First-time site crawls can take several minutes and show progress; subsequent runs use the saved profile unless explicitly refreshed with the CLI.
