# RenderLab Security Audit & Remediation Plan

Security assessment performed against `main` (`6d27f23`).

> [!NOTE]
> **Previously Remediated Items:** `BUG-BE-01` (plaintext API key returned by `GET/PUT /api/config/llm`), `BUG-BE-02` (Gemini API key in URL query string), `BUG-BE-03` (partial/unmatched `test_id` acceptance on `POST /api/submissions`), and `BUG-FE-01` (stale iframe evaluation before tests) are **resolved on `main`**.

---

## Summary Matrix

| ID | Severity | Component | Summary | Related Bug Doc |
| --- | --- | --- | --- | --- |
| **SEC-01** | **Critical / High** | `frontend/` dependencies | `vite@8.3.4` dev-server RCE (`GHSA-p4f5-76q4-ffq7`) + `dompurify@3.4.15` (7 High XSS advisories via `monaco-editor@0.57.0`) | — |
| **SEC-02** | **High** | `frontend/src/components/LivePreview.tsx` | Iframe uses `allow-scripts allow-same-origin` together + unvalidated `postMessage` listener | [BUG-FS-04](./fullstack_and_ux_bugs.md#bug-fs-04-sandbox-iframe-uses-allow-scripts-allow-same-origin-together), [BUG-FE-03](./frontend_bugs.md#bug-fe-03-postmessage-listener-accepts-messages-from-any-origin-or-window) |
| **SEC-03** | **High** | `backend/app/services/llm_service.py`, `backend/app/api/llm.py` | SSRF via unvalidated `base_url` & Gemini URL path injection via `target_model` | — |
| **SEC-04** | **High** | `backend/app/main.py`, `api/llm.py`, `api/challenges.py` | Unauthenticated destructive/host-spawning routes (`DELETE`, `start-ollama`, `pull-model`, `PUT /api/config/llm`) + overly permissive CORS | — |
| **SEC-05** | **Medium** | `LivePreview.tsx`, `ExpectedOutputPreview.tsx`, `main.py` | Raw `</script>`/`</style>` breakout in preview `srcdoc`, missing sandbox CSP, and missing backend security headers | [BUG-FE-02](./frontend_bugs.md#bug-fe-02-unescaped-script-and-style-tags-break-sandbox--expected-output-documents) |
| **SEC-06** | **Medium** | `challenge_validator.py`, `llm_service.py`, `challenges.py` | `ChallengeValidator` omits `solution_code`; non-Gemini LLM providers lack error/token redaction | [BUG-BE-09](./backend_bugs.md#bug-be-09-challengevalidator-drops-custom-test-type-and-skips-security-check-on-solution_code) |
| **SEC-07** | **Medium** | `backend/app/models/database.py`, `llm_service.py` | Cloud API keys stored in plaintext inside SQLite (`LLMSettingModel.api_key`) | — |
| **SEC-08** | **Low** | `backend/app/schemas/challenge.py`, `frontend/src/services/api.ts` | Unbounded request schema fields (`max_length`) and unencoded challenge IDs in frontend fetch URLs | — |
| **SEC-09** | **High (Design)** | `backend/app/api/submissions.py`, CI/tooling | Client-trusted `passed` flags in `results_override`; no automated Python `pip-audit` check | [BUG-BE-03](./backend_bugs.md#bug-be-03-client-trusted-test-evaluation-allows-arbitrary-pass-spoofing--partial-test-bypass) |

---

## Detailed Analysis & Proposed Solutions

### SEC-01: Vulnerable Frontend Dependencies (`vite` Critical RCE, `dompurify` High XSS)
- **Severity:** Critical / High (`npm audit`: 1 Critical, 1 High, 1 Low)
- **Location:** `frontend/package.json`, `frontend/package-lock.json`
- **Root Cause & Impact:**
  - `vite@8.3.4` (vulnerable range `8.3.0 - 8.3.6`, `GHSA-p4f5-76q4-ffq7`) has a critical network-exposed dev server RCE vulnerability.
  - `dompurify@3.4.15` (vulnerable range `<=3.4.18`, pulled in via `monaco-editor@0.57.0`) is affected by 7 High XSS advisories (`GHSA-p98j-92pf-mc4p`, `GHSA-6688-9rhm-gjv2`, `GHSA-c6gr-qvv4-5v3f`, `GHSA-cg2g-xh64-v4q7`, `GHSA-mrv2-3pqr-j5jr`, `GHSA-qm7q-q8h9-jg8q`, `GHSA-hrxw-jjj6-2g2j`).
- **Proposed Solution:**
  1. Run `cd frontend && npm audit fix` (or update `vite` and `monaco-editor` / override `dompurify` to a patched release).
  2. Verify `npm audit` reports 0 Critical/High issues and `npm run lint && npm run build` passes.

---

### SEC-02: `LivePreview` Iframe Sandbox Bypass & Unvalidated `postMessage` Listener
- **Severity:** High
- **Location:**
  - [frontend/src/components/LivePreview.tsx](../frontend/src/components/LivePreview.tsx#L114-L127)
  - [frontend/src/components/LivePreview.tsx](../frontend/src/components/LivePreview.tsx#L346-L351)
- **Root Cause & Impact:**
  - `<iframe sandbox="allow-scripts allow-same-origin allow-modals" ... />` pairs `allow-scripts` with `allow-same-origin` on a `srcdoc` frame. Script code inside the preview (user code, imported challenges, or AI-generated `starter_code`/`assertion_code`) runs in the parent's origin, allowing access to `window.parent.document`, `localStorage`, removal of its own `sandbox` attribute, and same-origin API requests (`/api/config/llm`, `DELETE /api/challenges/{id}`, `/api/llm/start-ollama`).
  - `window.addEventListener('message', handleMessage)` processes `CONSOLE_LOG` messages without checking `e.source === iframeRef.current?.contentWindow` or validating payload types.
- **Proposed Solution:**
  1. Change the iframe attribute to `sandbox="allow-scripts allow-modals"` (removing `allow-same-origin`, matching `ExpectedOutputPreview.tsx`).
  2. Replace direct `iframe.contentWindow.document` / `new win.Function(...)` access in `runTests()` with a `postMessage` test-runner script injected into `srcdoc`:
     - Generate a per-run random `nonce` via `crypto.getRandomValues`.
     - Parent sends `{ type: 'RUN_TESTS', nonce, tests }` via `iframeRef.current.contentWindow.postMessage(..., '*')`.
     - Inside the iframe, execute each `assertion_code` or `selector` check and post `{ type: 'TEST_RESULTS', nonce, results }` back.
     - Parent checks `e.source === iframeRef.current?.contentWindow` and `e.data.nonce === activeNonce` (with a timeout fallback).
  3. In the `CONSOLE_LOG` handler, enforce `if (e.source !== iframeRef.current?.contentWindow) return;`, whitelist `level` (`'log' | 'warn' | 'error'`), and coerce `text` safely to `string`.

---

### SEC-03: SSRF via Unvalidated `base_url` and Gemini Path Injection via `target_model`
- **Severity:** High
- **Location:**
  - [backend/app/services/llm_service.py](../backend/app/services/llm_service.py#L190-L325)
  - [backend/app/services/llm_service.py](../backend/app/services/llm_service.py#L832-L878)
  - [backend/app/api/llm.py](../backend/app/api/llm.py#L40-L111)
- **Root Cause & Impact:**
  - `PUT /api/config/llm`, `POST /api/llm/test-connection`, `GET /api/llm/local-models`, and `POST /api/llm/pull-model` accept arbitrary `base_url` strings and pass them directly to `httpx.AsyncClient`. A caller can force the server to issue GET/POST requests to internal LAN services, localhost admin ports, or cloud metadata services (`169.254.169.254`), and read back errors/responses.
  - For `provider == "gemini"`, `target_model` is interpolated directly into `https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent` with no character validation (`..`, `/`, `?`, `#`), allowing path/query manipulation while sending the `x-goog-api-key` header.
- **Proposed Solution:**
  1. Introduce a `validate_llm_base_url(url: str, provider: str)` helper using `urllib.parse.urlparse`, `socket.getaddrinfo`, and `ipaddress`:
     - Allow only `http` and `https` schemes with no embedded credentials (`username`/`password`).
     - Block link-local (`169.254.0.0/16`, `fe80::/10`), multicast, and unspecified IPs unconditionally.
     - For `ollama` / `local-models` / `pull-model`: allow loopback (`127.0.0.1`, `::1`, `localhost`) by default (and gate remote Ollama URLs behind an explicit config/env opt-in).
     - For `openai` and `groq`: enforce `https` and official hostnames when `base_url` is empty/overridden, or reject private/loopback targets unless `provider == "custom"`.
  2. Configure `httpx.AsyncClient(..., follow_redirects=False)` so 3xx redirects cannot bypass IP/host checks.
  3. Validate `target_model` against `^[a-zA-Z0-9._:/-]+$` (rejecting `?`, `#`, `..`, `%`, whitespace) and use `urllib.parse.quote(target_model, safe="-_.:")` in the Gemini URL.

---

### SEC-04: Unauthenticated Destructive/Privileged Endpoints & Overly Permissive CORS
- **Severity:** High
- **Location:**
  - [backend/app/main.py](../backend/app/main.py#L26-L37)
  - [backend/app/api/llm.py](../backend/app/api/llm.py#L40-L144)
  - [backend/app/api/challenges.py](../backend/app/api/challenges.py#L126-L271)
- **Root Cause & Impact:**
  - All API routes are unauthenticated. Any browser context on an allowed origin or local client can delete challenges (`DELETE /api/challenges/{id}`), overwrite LLM settings (`PUT /api/config/llm`), trigger multi-GB downloads (`POST /api/llm/pull-model`), or launch `ollama serve` on the host (`POST /api/llm/start-ollama` via `subprocess.Popen`).
  - `CORSMiddleware` configures `allow_credentials=True`, `allow_methods=["*"]`, and `allow_headers=["*"]` even though the app does not use cookies/credentials.
- **Proposed Solution:**
  1. Set `allow_credentials=False` in `CORSMiddleware`, and restrict `allow_methods` to `["GET", "POST", "PUT", "DELETE", "OPTIONS"]` and `allow_headers` to `["Content-Type", "X-RenderLab-Token"]`.
  2. Add a lightweight local-session protection dependency on mutating routes (`POST`, `PUT`, `DELETE`):
     - Require strict `Origin`/`Referer` validation (must match configured local frontend origins when present) plus a `Sec-Fetch-Site` check (`same-origin` / `same-site` / `none`).
     - Optionally gate host-level actions (`POST /api/llm/start-ollama`, `POST /api/llm/pull-model`) behind an explicit environment/startup flag or local session token.

---

### SEC-05: Preview `</script>`/`</style>` Breakout, Missing Sandbox CSP, and Backend Security Headers
- **Severity:** Medium
- **Location:**
  - [frontend/src/components/LivePreview.tsx](../frontend/src/components/LivePreview.tsx#L37-L88)
  - [frontend/src/components/ExpectedOutputPreview.tsx](../frontend/src/components/ExpectedOutputPreview.tsx#L31-L62)
  - [backend/app/main.py](../backend/app/main.py#L18-L48)
- **Root Cause & Impact:**
  - Interpolating `${css}` and `${javascript}` verbatim inside `<style>` and `<script>` allows a literal `</style>` or `</script>` (case-insensitive) to terminate the tag prematurely and inject arbitrary HTML into the document.
  - Neither preview document defines a Content-Security-Policy (`connect-src 'none'`, `form-action 'none'`), so user or AI-generated snippets can make outbound `fetch()`/beacon requests or submit forms.
  - FastAPI responses omit `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.
- **Proposed Solution:**
  1. Escape closing tags case-insensitively before template interpolation (`str.replace(/<\/(script|style)/gi, '<\\/$1')`) or populate `<style>` and `<script>` nodes via `.textContent` after document construction.
  2. Add a restrictive `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: https:; media-src data: https:; font-src data: https:; connect-src 'none'; form-action 'none';">` in preview `srcdoc` documents (check curriculum media requirements before tightening `img-src`/`media-src`).
  3. Add a Starlette/FastAPI middleware setting `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `X-Frame-Options: DENY` on API responses.

---

### SEC-06: `ChallengeValidator` Coverage Gap & Non-Gemini Error/Token Redaction
- **Severity:** Medium
- **Location:**
  - [backend/app/services/challenge_validator.py](../backend/app/services/challenge_validator.py#L10-L17)
  - [backend/app/services/challenge_validator.py](../backend/app/services/challenge_validator.py#L278-L289)
  - [backend/app/services/llm_service.py](../backend/app/services/llm_service.py#L237-L359)
  - [backend/app/api/challenges.py](../backend/app/api/challenges.py#L188-L210)
- **Root Cause & Impact:**
  - `ChallengeValidator` scans `starter_code` and `tests` for `DISALLOWED_KEYWORDS`, but skips `solution_code`, which is rendered directly in `ExpectedOutputPreview.tsx`. Also preserves `"custom"` `test_type` lossily (`BUG-BE-09`).
  - Only `gemini` in `chat_completion()` and `test_connection()` wrap/redact upstream `httpx` errors. `openai`, `groq`, `custom`, `anthropic`, `ollama`, `list_local_models`, and `pull_model_stream` can surface raw `httpx`/provider error bodies (`"Empty choices from {provider}: {data}"`, `str(err)`), and `POST /api/challenges/generate` leaks `str(e)` and `"raw": raw_challenge` in HTTP 500/422 responses.
- **Proposed Solution:**
  1. Include `solution_code` in `ChallengeValidator` checks (while preserving `"custom"` `test_type` per `BUG-BE-09`), and explicitly document that real execution isolation relies on `SEC-02`/`SEC-05`.
  2. Centralize outbound error handling in `LLMService` so `httpx.RequestError` and `httpx.HTTPStatusError` across **all** providers scrub `api_key` and Authorization/API-key headers and return safe, bounded error messages without echoing raw provider response bodies to HTTP clients.

---

### SEC-07: Plaintext Cloud API Keys Stored at Rest in SQLite
- **Severity:** Medium
- **Location:** [backend/app/models/database.py](../backend/app/models/database.py#L146), [backend/app/services/llm_service.py](../backend/app/services/llm_service.py#L117-L167)
- **Root Cause & Impact:**
  - `LLMSettingModel.api_key` persists cloud provider secrets (Gemini, OpenAI, Groq, Anthropic) in plaintext inside `practice_suite.db`. Any local backup, file sync, or filesystem read exposes stored keys.
- **Proposed Solution:**
  1. Store API keys in the OS credential vault via `keyring` (Windows Credential Manager / macOS Keychain / SecretService), keeping only provider/endpoint metadata and a key-reference flag in SQLite; or
  2. Encrypt `api_key` at rest using authenticated symmetric encryption (e.g., `cryptography.fernet.Fernet`) with a key sourced from an environment variable or OS-protected key file outside the database.

---

### SEC-08: Unbounded Request Payload Sizes & Unencoded Frontend Route IDs
- **Severity:** Low
- **Location:**
  - [backend/app/schemas/challenge.py](../backend/app/schemas/challenge.py#L68-L136)
  - [frontend/src/services/api.ts](../frontend/src/services/api.ts#L32-L66)
- **Root Cause & Impact:**
  - `SubmissionRequest`, `AIHintRequest`, `GenerateChallengeRequest`, and `LLMConfigSchema` have no `max_length` constraints on `code_html`, `code_css`, `code_js`, `custom_prompt`, `user_question`, or list sizes (`tests`, `results_override`), permitting arbitrarily large SQLite writes or oversized LLM prompt payloads.
  - `api.getChallenge(id)`, `api.deleteChallenge(id)`, and `api.getAttempts(challengeId)` interpolate IDs directly into URL paths/queries without `encodeURIComponent`.
- **Proposed Solution:**
  1. Add `Field(..., max_length=...)` bounds across Pydantic request models in `schemas/challenge.py` (e.g., 100 KB per code field, 4 KB for prompts/questions, bounded list lengths).
  2. Wrap dynamic path/query IDs with `encodeURIComponent(id)` in `frontend/src/services/api.ts`.

---

### SEC-09: Server-Side Submission Verification & Automated Python Dependency Auditing
- **Severity:** High (Design Limitation / Future Architecture)
- **Location:** [backend/app/api/submissions.py](../backend/app/api/submissions.py#L37-L51), `backend/requirements.txt`
- **Root Cause & Impact:**
  - Even with `BE-03` enforcing exact `test_id` coverage, `POST /api/submissions` still trusts client-supplied `passed` booleans (`results_override`). A user or script can mark any challenge solved without executing tests.
  - Additionally, `pip-audit` is not present in `backend/requirements.txt` or CI, so Python package CVEs are not routinely checked alongside `npm audit`.
- **Proposed Solution:**
  1. Keep browser evaluation as immediate feedback, and for trusted/multi-user scoring execute `assertion_code` inside an ephemeral, network-isolated headless browser container on the backend.
  2. Add a CI workflow running `npm audit --audit-level=high`, `pip-audit`, `python -m unittest discover -s backend/tests -v`, `npm run lint`, and `npm run build`.
