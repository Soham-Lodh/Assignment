# Implementation decisions and known conflicts

- Gemini is the selected provider. The original assignment mentions Claude in one section; the master prompt and PRD resolve that conflict in favor of Gemini only.
- The supplied generator is preserved verbatim at `scripts/original/generate_assignment1_data.py`. Its output is treated as original evidence, not silently repaired.
- The generator's retained-earnings plug, independent bank balances, duplicated SaaS revenue, and aggregate-only expense data are surfaced as findings or provisional status. The application never posts a plug or claims GAAP compliance.
- The local fallback fixture is explicitly labeled `demo` and is separate from `original`. It exists so the UI and deterministic workflow can be demonstrated when the supplied dataset is not mounted.
- `EMAIL_MODE=capture` is the default. Capture is persisted and shown in the UI; it is not represented as a real external send.
- The app starts autonomously and discovers the latest available period. Celery beat repeats discovery and recovery in Compose; the same executor is idempotent by snapshot/run and agent keys.
- No authentication is included because the assignment explicitly scopes the demo to local use. This build is not safe for public deployment.
