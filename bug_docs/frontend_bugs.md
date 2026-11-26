# Frontend Bugs (`frontend/`)

---

## BUG-FE-01: `runTests()` Evaluates Stale Code in Iframe Unless User Manually Clicked "RUN" First
- **Severity:** High (Functional / Core Feature)
- **Location:**
  - [Workspace.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/Workspace.tsx#L104-L126)
  - [LivePreview.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LivePreview.tsx#L97-L99) and [lines 118-182](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LivePreview.tsx#L118-L182)
- **Description:**
  `LivePreview` only updates `iframeRef.current.srcdoc` when `runTrigger` changes (e.g., when clicking the **RUN** button in `CodeEditor`). When the user edits HTML, CSS, or JavaScript and clicks **RUN & SUBMIT** in `TestResults`, `Workspace.handleSubmit()` immediately calls `previewRef.current.runTests(challenge.tests)` without refreshing the iframe or waiting for `srcdoc` to load.
- **Impact:** Tests execute against the *previous* DOM/styles/scripts in the iframe rather than the user's current editor code, causing false failures (or false passes after resetting/editing).
- **Recommended Fix:** Refresh the iframe with the latest `html`/`css`/`javascript` and await the iframe `load` event before executing `runTests()`.

---

## BUG-FE-02: Unescaped `</script>` and `</style>` Tags Break Sandbox & Expected Output Documents
- **Severity:** Medium (Reliability / Sandbox)
- **Location:**
  - [LivePreview.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LivePreview.tsx#L43-L86)
  - [ExpectedOutputPreview.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ExpectedOutputPreview.tsx#L37-L60)
- **Description:**
  Both `LivePreview` and `ExpectedOutputPreview` interpolate raw `${css}` inside `<style>...</style>` and `${javascript}` inside `<script>...</script>`. If user or solution code contains `</script>` (even inside a string or comment) or `</style>`, the HTML parser closes the tag prematurely.
- **Impact:** Broken preview rendering, syntax errors, and injected markup leaking outside the script/style block.
- **Recommended Fix:** Escape `</script` (e.g., `<\/script`) and `</style` before interpolating, or inject CSS/JS programmatically via DOM nodes after load.

---

## BUG-FE-03: `postMessage` Listener Accepts Messages From Any Origin or Window
- **Severity:** Medium (Security)
- **Location:** [LivePreview.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LivePreview.tsx#L102-L115)
- **Description:**
  `window.addEventListener('message', handleMessage)` processes any message with `e.data.type === 'CONSOLE_LOG'` without checking `e.source === iframeRef.current?.contentWindow`.
- **Impact:** Other iframes, popups, or browser extensions can inject arbitrary entries into the sandbox console log drawer.
- **Recommended Fix:** Verify `if (e.source !== iframeRef.current?.contentWindow) return;` before processing the message.

---

## BUG-FE-04: Model Download Errors and Success Messages Are Never Displayed in `LLMSettingsModal`
- **Severity:** Medium (UI / UX)
- **Location:** [LLMSettingsModal.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LLMSettingsModal.tsx#L68-L69) and [lines 139-145](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/LLMSettingsModal.tsx#L139-L145)
- **Description:**
  `pullError` and `pullSuccess` state variables are updated inside `handlePullModel()`, but neither variable is rendered anywhere in the component's JSX (also flagged by `oxlint` as unused).
- **Impact:** When a 1-click Ollama model download fails or completes, no error or confirmation banner is shown to the user.
- **Recommended Fix:** Render `pullError` and `pullSuccess` feedback banners in the Local Model Manager section of `LLMSettingsModal`.

---

## BUG-FE-05: Stale State & Race Condition When Switching Challenges in `Workspace`
- **Severity:** Medium (State Management)
- **Location:** [Workspace.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/Workspace.tsx#L69-L84)
- **Description:**
  1. `loadHistory()` fetches `api.getAttempts(challenge.id)` without cancellation or a staleness check. Switching challenges quickly can cause an older request to overwrite `attempts` for the newly selected challenge.
  2. `activeFailedTests` and `showHintModal` are not reset when `challenge.id` changes.
- **Recommended Fix:** Use an `AbortController` or a `cancelled` flag in `useEffect` for `loadHistory()`, and reset `activeFailedTests` / `showHintModal` on `challenge.id` change.

---

## BUG-FE-06: Stale `stepMsg` & Uncleaned `setTimeout` in `ChallengeGeneratorModal`
- **Severity:** Low (UI / State)
- **Location:** [ChallengeGeneratorModal.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ChallengeGeneratorModal.tsx#L148-L152)
- **Description:**
  `stepMsg` (`"Challenge validated and added to library!"`) is never cleared when the modal is closed and reopened, and the `setTimeout` closing the modal after 600ms is not cleaned up on unmount.
- **Recommended Fix:** Reset `stepMsg` and `error` when `isOpen` changes, and clear the timeout in a cleanup effect.

---

## BUG-FE-07: Blank Screen in Workspace When `currentChallenge` Is `null`
- **Severity:** Medium (Error Handling / UX)
- **Location:** [App.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/App.tsx#L161-L168)
- **Description:**
  `{activeTab === 'workspace' && currentChallenge && <Workspace ... />}` renders nothing if `currentChallenge` is `null` (for example, if the backend is unreachable on initial load or all challenges are deleted).
- **Impact:** Clicking **STAGE** or **PRESS START [1P]** displays an empty `<main>` container with no error message or retry action.
- **Recommended Fix:** Render an empty/error state with a retry button or link to the Challenge Browser when `activeTab === 'workspace' && !currentChallenge`.

---

## BUG-FE-08: `ChallengeBrowser` Mode Filter Omits `recreate_page` and List View Omits Delete Action
- **Severity:** Low (UI Consistency)
- **Location:** [ChallengeBrowser.tsx](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ChallengeBrowser.tsx#L399-L408) and [lines 571-620](file:///K:/Projects/tezos%20-%20RenderLab/RenderLab/frontend/src/components/ChallengeBrowser.tsx#L571-L620)
- **Description:**
  1. The mode `<select>` filter only lists `fill_blanks`, `fix_broken`, and `build_component`, omitting `recreate_page` even though `ChallengeGeneratorModal` and the backend support it.
  2. List View does not render the delete button (`onDeleteChallenge`) that is present in Grid View.
- **Recommended Fix:** Add `<option value="recreate_page">Recreate Target Design</option>` to the filter and expose the delete button in List View.
