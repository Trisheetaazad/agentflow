# AgentFlow portfolio demos

Five prototype projects: URL-to-voice onboarding, voice-agent QA, booking and CRM, no-show recovery, and revenue review.

These are existing local prototypes, included as a starting point for public demos. **The original Streamlit prototypes are not ready for public deployment.** The apps currently use Streamlit, local files and SQLite; the QA harness requires local Ollama. The crawler and shared-account workflows need security and isolation before internet exposure. Bookings and reminders are simulated, not connected to real calendar or SMS services.

The static revenue calculator is available in the portfolio site. Never commit API keys, secrets, generated data or customer information to this repository.

See each project README for the current local behavior and limitations.

## Vercel preview

The static `public/` preview can be deployed on Vercel. It provides browser-session simulations of booking and reminders plus an assumption-based revenue calculator. It does not use the original Streamlit applications. No API keys or real personal data are needed. The AI demos are not yet connected; real calendar, CRM and SMS services are not connected.

Import this repository with root directory `./` and the Other framework preset. `vercel.json` publishes `public/`. Never deploy the original prototypes as public services without the isolation and security changes described above.
