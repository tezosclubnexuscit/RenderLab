# Full-Stack & Contract Mismatch Bugs

---

## BUG-FS-01: `startOllama` Response Contract Mismatch Keeps UI Stuck Offline
- **Severity:** High (Broken Feature)
- **Location:**
  - Backend: [llm.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/llm.py#L119-L149)
  - Frontend: [LLMSettingsModal.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LLMSettingsModal.tsx#L105-L120)
  - Frontend: [ChallengeGeneratorModal.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ChallengeGeneratorModal.tsx#L113-L125)
- **Description:**
  `POST /api/llm/start-ollama` returns:
  - `{"status": "already_running", "message": "..."}` or
  - `{"status": "launching", "message": "..."}`

  However, both `LLMSettingsModal.handleStartOllama()` and `ChallengeGeneratorModal.handleStartOllama()` check:
  ```ts
  if (res.status === 'success' || (res as any).success) {
    setOllamaOnline(true);
    ...
  }
  ```
  Neither `"already_running"` nor `"launching"` matches `'success'`, and `success` is never returned by the backend.
- **Impact:** Clicking **START OLLAMA** in either modal never updates `ollamaOnline` to `true` and never triggers `refreshLocalModels()`, leaving the UI stuck in the offline state even when Ollama starts or is already running.
- **Recommended Fix:** Check `res.status === 'already_running' || res.status === 'launching'`, and for `'launching'`, poll `getLocalModels()` briefly until Ollama is reachable.

---

## BUG-FS-02: `streak` Always Displays as `1` (or `0` in Score) Because Backend Does Not Return It
- **Severity:** Medium (Contract Mismatch)
- **Location:**
  - Backend: [progress.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/api/progress.py#L32-L44)
  - Frontend: [ProgressDashboard.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ProgressDashboard.tsx#L131) and [Header.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/Header.tsx#L59)
- **Description:**
  `UserProgress` in `frontend/src/types/index.ts` defines `streak?: number`, and `ProgressDashboard.tsx` displays `CURRENT STREAK: {progress.streak || 1} DAYS`. However, `GET /api/progress` never computes or returns a `streak` field.
- **Impact:** Streak is always `undefined`, so the dashboard always displays `1 DAYS` regardless of actual activity, and the score bonus `(progress.streak || 0) * 200` is always `0`.
- **Recommended Fix:** Compute daily streak from `AttemptModel.created_at` in `GET /api/progress` and include `"streak"` in the response.

---

## BUG-FS-03: `blueprint_id` Sent by Frontend Challenge Generator Is Ignored by Backend Schema
- **Severity:** Low (Contract Mismatch)
- **Location:**
  - Frontend: [ChallengeGeneratorModal.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ChallengeGeneratorModal.tsx#L142)
  - Backend: [challenge.py](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/backend/app/schemas/challenge.py#L87-L93)
- **Description:**
  `ChallengeGeneratorModal` sends `blueprint_id: selectedBlueprintId` in `POST /api/challenges/generate`, but `GenerateChallengeRequest` does not define `blueprint_id`. Pydantic silently drops it, so `find_matching_curriculum_challenge()` can only match by `topic` string. If the user customizes the topic title after selecting a blueprint, the selected blueprint is not matched.
- **Recommended Fix:** Add `blueprint_id: Optional[str] = None` to `GenerateChallengeRequest` and match by `id` first when provided.

---

## BUG-FS-04: Sandbox Iframe Uses `allow-scripts allow-same-origin` Together
- **Severity:** Medium (Security)
- **Location:** [LivePreview.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LivePreview.tsx#L337)
- **Description:**
  `<iframe sandbox="allow-scripts allow-same-origin allow-modals" ... />` combines `allow-scripts` and `allow-same-origin`, which allows script code running inside the sandboxed iframe to access `window.parent.document`, `localStorage`, and even remove the `sandbox` attribute on its own iframe element.
- **Note:** This combination is currently used so the parent (`LivePreview.runTests`) can access `iframe.contentWindow.document` directly.
- **Recommended Fix:** Remove `allow-same-origin` and execute test assertions inside the iframe via a `postMessage` bridge (the parent posts `tests` to the iframe, and the iframe evaluates assertions and posts results back).
