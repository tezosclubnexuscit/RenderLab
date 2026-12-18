## Summary

<!-- Briefly describe what this PR changes and why. -->

- **Related Issue(s):** Fixes #<!-- issue number or SEC-xx / BUG-xx ID -->

---

## Root Cause & Analysis

<!-- Explain the bug, security gap, or limitation being addressed and its impact. -->

---

## Changes Made

<!-- List the concrete implementation changes and modified files. -->

- 

### Files Modified
- 

---

## Security & Safety Checklist

<!-- Check all that apply; explain any N/A items under Limitations. -->

- [ ] No API keys, tokens, credentials, or `.db`/`.env` files are committed or returned in API responses/error messages/URLs.
- [ ] User-supplied or LLM-generated HTML/CSS/JS is isolated (`iframe` sandbox without `allow-same-origin`, escaped closing tags, strict `postMessage` origin/source checks).
- [ ] Outbound URLs / `base_url` / model identifiers are validated against SSRF and path injection.
- [ ] Request schemas enforce input types and size bounds; path/query parameters are URL-encoded.
- [ ] State-changing/destructive endpoints preserve authorization, CORS, and CSRF/origin protections.

---

## Verification Performed

<!-- Record the exact commands run after your final edit and the observed results. -->

- Backend unit tests (`python -m unittest discover -s backend/tests -v`):
- Frontend lint (`cd frontend && npm run lint`):
- Frontend build (`cd frontend && npm run build`):
- Security / dependency audit (`cd frontend && npm audit`):
- Manual / browser verification:
- Whitespace check (`git diff --check`):

---

## Limitations & Follow-ups

<!-- Note any unverified paths, breaking changes, or follow-up work needed. -->
