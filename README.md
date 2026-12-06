# WhatsApp Personal AI Agent

A universal WhatsApp AI assistant built in Python with SQLite persistence and Gemini API integration, designed for clean multi-tenant configuration and reliable background handling.

## Key Capabilities

- **Universal Contact Handling:** Works across existing and new WhatsApp contacts without per-contact manual setup.
- **Manual-Reply-Aware Text Delay Timer:** Waits a configurable delay (default `300s` / 5 minutes) before sending an automated text response; automatically cancels if the owner replies manually.
- **Call Attempt Tracking (Audio & Video):** Tracks missed calls within a rolling 60-minute window and triggers the assistant response on the second missed call attempt.
- **Owner Summary Notes:** Records structured notes of handled messages and calls so the owner can review updates when returning.
- **Multi-Tenant Ready Config:** Uses environment-driven identity, timing, API, and database settings so each user or client can run their own configuration.

## Project Structure

- `main.py` — CLI entry point supporting `--simulate` mode and continuous service mode.
- `agent_controller.py` — Coordinates incoming events, timers, AI responses, memory storage, and outbound delivery.
- `ai_brain.py` — Generates text replies, call responses, and owner summary notes via Gemini API with retry and fallback support.
- `memory_store.py` — SQLite storage for contacts, messages, call attempts, and summary notes.
- `timer_manager.py` — Thread-safe timer management with manual-reply cancellation.
- `config.py` — Loads and validates environment variables.
- `.env.example` — Template of required configuration keys (never commit real `.env` secrets).

## Quick Start (Simulation)

```bash
python main.py --simulate