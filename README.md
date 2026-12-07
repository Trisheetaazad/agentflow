# AgentFlow portfolio demos

Five prototype projects: URL-to-voice onboarding, voice-agent QA, booking and CRM, no-show recovery, and revenue review.

These are existing local prototypes, included as a starting point for public demos. **The original Streamlit prototypes are not ready for public deployment.** The apps currently use Streamlit, local files and SQLite; the QA harness requires local Ollama. The crawler and shared-account workflows need security and isolation before internet exposure. Bookings and reminders are simulated, not connected to real calendar or SMS services.

The static revenue calculator is available in the portfolio site. Never commit API keys, secrets, generated data or customer information to this repository.

See each project README for the current local behavior and limitations.

## Vercel workspace

The static `public/` workspace is deployed on Vercel. Website-to-agent creation uses reviewed facts from a visitor-provided public site, while booking and reminder actions remain simulations; they do not submit anything to the source site or contact real calendars, forms, customers, or messaging services. Voice QA is text-only and requires an agent created in the workspace. The workspace does not use the original Streamlit applications.

Import this repository with root directory `./` and the Other framework preset. `vercel.json` publishes `public/`. Never deploy the original prototypes as public services without the isolation and security changes described above.

## Hosted workflow

The `api/` and `workflow/` folders power the hosted Website to Voice builder, Voice QA and simulated booking callbacks in the workspace. A reviewer must check the site profile before the agent is created. Visitors can use their own Gemini and Retell keys; keys are sent per request and not stored in the session database. Provider resources and the reviewed profile may remain in Retell until deleted there. Sessions expire after 24 hours and expired rows are removed when new sessions begin.

Use a dedicated Supabase project. Run `supabase/setup.sql` in its SQL editor, then configure **server-only** Vercel environment variables: `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `PUBLIC_BASE_URL` (the HTTPS Vercel URL, no trailing path). The Supabase secret key bypasses row-level security and must never be placed in the browser or committed. `GEMINI_API_KEY` and `RETELL_API_KEY` are needed only for optional shared access. `SHARED_DEMO_ENABLED` defaults to disabled. Do not enable shared access until the provider accounts' billing and credit limits have been reviewed; application request quotas do not guarantee a monetary spending cap. Never publish secrets in Git.

The workflow currently reads one public HTML page and rejects unsafe addresses and cross-origin redirects. QA runs three text scenarios and requires manual review; it does not test audio. Agent bookings and reminders are simulated and do not create real appointments or send emails/SMS. The hosted flow still requires end-to-end testing against the configured providers and storage.

For the older Streamlit prototypes, use `requirements-local.txt`; the root `requirements.txt` is intentionally limited to the hosted functions. The bundled browser SDK is built from Retell's `retell-client-js-sdk` 3.0.1 and its dependencies using esbuild; the dependency manifests are kept as `sdk-package.json` and `sdk-package-lock.json`.
