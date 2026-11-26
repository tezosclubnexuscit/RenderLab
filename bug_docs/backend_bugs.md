# Backend Bugs (`backend/`)

---

## BUG-BE-01: Plaintext API Key Returned by `GET /api/config/llm` Despite Masking Logic
- **Severity:** High (Security)
- **Location:** [llm.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/llm.py#L24-L42)
- **Description:**
  In `get_llm_configuration()`, `masked_key` is computed on lines 29–34 (`api_key[:4] + "..." + api_key[-4:]` or `"********"`), but line 40 returns `api_key=api_key` (the raw unmasked secret) instead of `masked_key`. `masked_key` is dead code, and the stored cloud API key is exposed in plaintext over HTTP.
- **Impact:** Any client or browser extension/network inspector calling `GET /api/config/llm` receives the full secret API key.
- **Recommended Fix:** Return `masked_key` (or an `has_api_key: bool` flag) from `GET /api/config/llm`, and in `update_current_llm_config()` ignore `api_key` updates if the incoming value matches the masked placeholder.

---

## BUG-BE-02: Gemini API Key Passed in URL Query String
- **Severity:** High (Security)
- **Location:** [llm_service.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/services/llm_service.py#L241)
- **Description:**
  `LLMService.chat_completion()` constructs the Gemini endpoint as:
  ```python
  url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent?key={api_key}"
  ```
- **Impact:** When `resp.raise_for_status()` raises `httpx.HTTPStatusError` (or in proxy/HTTP logs), the full URL containing `?key=<secret>` is included in exception messages and logs, leaking the user's Gemini API key.
- **Recommended Fix:** Pass the key via the `x-goog-api-key` HTTP header instead of a URL query parameter.

---

## BUG-BE-03: Client-Trusted Test Evaluation Allows Arbitrary Pass Spoofing & Partial Test Bypass
- **Severity:** High (Integrity / Logic)
- **Location:** [submissions.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/submissions.py#L39-L59)
- **Description:**
  `submit_solution()` trusts `payload.results_override` verbatim without checking that the submitted `test_id`s match `ch.test_cases` or that all tests were evaluated:
  ```python
  if payload.results_override and len(payload.results_override) > 0:
      evaluated_results = payload.results_override
  ```
  `total_count` is then computed as `len(evaluated_results)` rather than `len(ch.test_cases)`.
- **Impact:**
  1. A client can send a single fabricated passing result (`results_override: [{"test_id": "x", "description": "x", "passed": true}]`) to mark any challenge as `"passed"`.
  2. Even without tampering, if a client fails to run all tests and submits a subset, `passed_count == total_count` evaluates to `True` and marks the challenge `"passed"`.
- **Recommended Fix:** Validate that `results_override` contains one entry per `test_id` in `ch.test_cases` (rejecting mismatches/missing tests), or run headless/server-side verification for critical checks.

---

## BUG-BE-04: Silent Exception Swallowing in `LLMService.generate_challenge_prompt` Masks LLM Failures
- **Severity:** Medium (Reliability / Error Handling)
- **Location:**
  - [llm_service.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/services/llm_service.py#L484-L510)
  - [challenges.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/challenges.py#L179-L192)
- **Description:**
  `challenges.py` wraps `await LLMService.generate_challenge_prompt(...)` in a `try/except` block intended to return HTTP 500 with a clear error message if the active LLM fails. However, `generate_challenge_prompt()` catches all `json.JSONDecodeError` and `Exception` errors internally (lines 496–510) and silently returns a hardcoded fallback challenge instead of raising.
- **Impact:** Users with a misconfigured API key, invalid model name, or broken endpoint receive a generic fallback challenge with no indication that their LLM call failed.
- **Recommended Fix:** Either propagate LLM errors when the user explicitly requests AI generation (or return a metadata flag indicating fallback was used so the UI can warn the user).

---

## BUG-BE-05: `custom` Provider Fails With Invalid Relative URL When `base_url` Is Empty
- **Severity:** Medium (Runtime Error)
- **Location:** [llm_service.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/services/llm_service.py#L282-L283)
- **Description:**
  For `provider == "custom"`, `chat_completion()` builds:
  ```python
  url = f"{base_url}/chat/completions" if "/chat/completions" not in base_url else base_url
  ```
  If `base_url` is `""` (empty), `url` becomes `"/chat/completions"`, causing `httpx.AsyncClient.post()` to raise `httpx.UnsupportedProtocol`.
- **Impact:** Unclear low-level HTTP client error instead of a clear validation error.
- **Recommended Fix:** Validate that `base_url` is a non-empty `http://` or `https://` URL before making the request.

---

## BUG-BE-06: Fragile Substring Matching in Ollama Auto-Fallback Model Selection
- **Severity:** Medium (Logic)
- **Location:** [llm_service.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/services/llm_service.py#L204-L210)
- **Description:**
  On a 404 from Ollama, `chat_completion()` attempts to pick an installed model using:
  ```python
  if model.replace(".1", "").split(":")[0] in inst or inst.split(":")[0] in model:
  ```
  If `model` is empty (`""`) or shares a common prefix (e.g., `llama`), `"" in model` is always `True` or matches an unintended model; and if no match is found, line 209 falls back to `installed_models[0]` regardless of suitability.
- **Impact:** Requests can silently execute against an unrelated locally installed model.
- **Recommended Fix:** Require exact name or tagless base-name equality rather than substring inclusion, or fail with a clear "model not installed" error.

---

## BUG-BE-07: Partial Curriculum Sync Leaves CSS, JS, and Tests Out of Sync on Existing Databases
- **Severity:** Medium (Data Integrity)
- **Location:** [seed_data.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/seed_data.py#L611-L620)
- **Description:**
  When `seed_database()` finds an existing challenge whose `starter_html` changed in `curriculum_311.json`, it updates only `starter_html`, `solution_html`, `title`, `description`, `requirements`, and `hints`. It does **not** update `starter_css`, `starter_js`, `solution_css`, `solution_js`, `difficulty`, `mode`, `topics`, or `test_cases`.
- **Impact:** Existing SQLite databases end up with updated HTML paired with stale CSS, JS, and test assertions.
- **Recommended Fix:** Sync all challenge fields and replace/update `test_cases` when a curriculum entry changes.

---

## BUG-BE-08: `progress.py` Counts Unapproved Challenges in `solved_count` and `completion_rate`
- **Severity:** Medium (Logic)
- **Location:** [progress.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/progress.py#L14-L28)
- **Description:**
  `easy_solved`, `medium_solved`, and `hard_solved` filter `solved_challenge_ids` by `cid in challenge_map` (which only includes `is_approved == True`), but `solved_count = len(solved_challenge_ids)` does not filter by `challenge_map`.
- **Impact:** If any challenge has `is_approved=False` and has a passing attempt, `solved_count` can exceed `total_challenges` and `completion_rate` can exceed `100%`.
- **Recommended Fix:** Compute `solved_challenge_ids = {a.challenge_id for a in passed_attempts if a.challenge_id in challenge_map}`.

---

## BUG-BE-09: `ChallengeValidator` Drops `"custom"` Test Type and Skips Security Check on `solution_code`
- **Severity:** Low (Validation)
- **Location:** [challenge_validator.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/services/challenge_validator.py#L201-L212) and [lines 278-288](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/services/challenge_validator.py#L278-L288)
- **Description:**
  1. `validate_challenge_payload()` maps `"dom"`, `"css"`, `"javascript"`, and `"event"`, but any `"custom"` `test_type` falls into `else: clean_tt = "dom"`, contradicting the schema/prompt that advertises `"custom"`.
  2. The `DISALLOWED_KEYWORDS` security scan on lines 278–288 checks `starter_code` and `tests`, but omits `solution_code`, which is rendered directly in `ExpectedOutputPreview.tsx`.
- **Recommended Fix:** Preserve `clean_tt = "custom"` when `raw_tt == "custom"`, and include `solution_code` in the `DISALLOWED_KEYWORDS` scan.

---

## BUG-BE-10: N+1 Queries and Full Table Scan in `list_challenges`
- **Severity:** Low (Performance)
- **Location:** [challenges.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/challenges.py#L41-L70)
- **Description:**
  `list_challenges()` loads every passed `AttemptModel` row into Python and triggers lazy-loading of `ch.test_cases` for each of the 311 challenges inside the loop (311+ SQL queries per request).
- **Recommended Fix:** Use `selectinload(ChallengeModel.test_cases)` or a SQL `COUNT` / `GROUP BY` subquery for `tests_count` and `solved_ids`.
