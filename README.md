# AgentFlow portfolio demos

Five prototype projects: URL-to-voice onboarding, voice-agent QA, booking and CRM, no-show recovery, and revenue review.

These are existing local prototypes, included as a starting point for public demos. **The original Streamlit prototypes are not ready for public deployment.** The apps currently use Streamlit, local files and SQLite; the QA harness requires local Ollama. The crawler and shared-account workflows need security and isolation before internet exposure. Bookings and reminders are simulated, not connected to real calendar or SMS services.

The static revenue calculator is available in the portfolio site. Never commit API keys, secrets, generated data or customer information to this repository.

See each project README for the current local behavior and limitations.

## Vercel workspace

The static `public/` workspace is deployed on Vercel. Website-to-agent creation uses facts reviewed by the visitor. Voice QA is text-only and tests the agent in the same session. Only an agent created from the exact portfolio URL can email an unconfirmed consultation request to `trisheetaazad@gmail.com`, and only after the caller explicitly consents. No calendar is checked or reserved. Other agents' bookings and all no-show reminders remain simulations. The workspace does not use the original Streamlit applications.

Import this repository with root directory `./` and the Other framework preset. `vercel.json` publishes `public/`. Never deploy the original prototypes as public services without the isolation and security changes described above.

## Hosted workflow

The `api/` and `workflow/` folders power the hosted Website to Voice builder, Voice QA and simulated booking callbacks in the workspace. A reviewer must check the site profile before the agent is created. Visitors can use their own Gemini and Retell keys; keys are sent per request and not stored in the session database. Provider resources and the reviewed profile may remain in Retell until deleted there. Sessions expire after 24 hours and expired rows are removed when new sessions begin.

Use a dedicated Supabase project. Run `supabase/setup.sql` in its SQL editor, then configure **server-only** Vercel environment variables: `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `PUBLIC_BASE_URL` (the HTTPS Vercel URL, no trailing path). Portfolio consultation email requires `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, and `GMAIL_SENDER`; configure these in Vercel's encrypted environment settings, not in Git or the browser. The OAuth grant must permit Gmail message sending (`https://www.googleapis.com/auth/gmail.send`), and the sender must be the authorized Gmail account. The recipient is fixed in code to `trisheetaazad@gmail.com`. The portfolio agent is blocked from creation until these settings are present. Never share OAuth credentials in chat.

The Supabase secret key bypasses row-level security and must never be placed in the browser or committed. `GEMINI_API_KEY` and `RETELL_API_KEY` are needed only for optional shared access. `SHARED_DEMO_ENABLED` defaults to disabled. Do not enable shared access until the provider accounts' billing and credit limits have been reviewed; application request quotas do not guarantee a monetary spending cap. Never publish secrets in Git.

The workflow reads one public HTML page and rejects unsafe addresses and cross-origin redirects. QA runs three text scenarios against the same session's agent and requires manual review; it does not test audio. For the portfolio agent, an explicit-consent request is recorded as pending and emailed to the portfolio owner. It is not a confirmed appointment; the owner must arrange availability directly with the visitor. The workspace's confirmation and no-show controls are manual/simulated, and no reminder email or SMS is sent. Other agents use simulated bookings. Request/revenue summaries use the active agent's shared session state. Session data is JSON in the existing Supabase table; this change needs no SQL migration.

For the older Streamlit prototypes, use `requirements-local.txt`; the root `requirements.txt` is intentionally limited to the hosted functions. The bundled browser SDK is built from Retell's `retell-client-js-sdk` 3.0.1 and its dependencies using esbuild; the dependency manifests are kept as `sdk-package.json` and `sdk-package-lock.json`.
