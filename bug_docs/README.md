# RenderLab Bug Analysis & Documentation

This directory documents bugs, security issues, contract mismatches, and edge cases identified across the **RenderLab** codebase (`backend/` and `frontend/`).

## Verification Baseline

The following checks were executed against the repository during this analysis:

| Check | Command | Result |
| --- | --- | --- |
| Frontend TypeScript & Vite build | `cd frontend && npm run build` | Passed (`tsc -b && vite build`) |
| Frontend linter | `cd frontend && npm run lint` | Passed with 62 warnings, 0 errors (`oxlint`) |
| Backend module import | `python -c "import backend.app.main; print('Backend import OK')"` | Passed |
| Curriculum data integrity | Python check on `backend/app/data/curriculum_311.json` | 311 challenges, 311 unique IDs, 0 missing tests, 0 missing `solution_code`, 0 `fill_blanks` with `starter == solution` |

## Bug Inventory Summary

| Severity | Count | Documents |
| --- | --- | --- |
| **Critical / High** | 7 (functional/legacy) + 5 (security audit) | [backend_bugs.md](./backend_bugs.md), [frontend_bugs.md](./frontend_bugs.md), [fullstack_and_ux_bugs.md](./fullstack_and_ux_bugs.md), [security_audit.md](./security_audit.md) |
| **Medium** | 10 (functional) + 3 (security audit) | [backend_bugs.md](./backend_bugs.md), [frontend_bugs.md](./frontend_bugs.md), [fullstack_and_ux_bugs.md](./fullstack_and_ux_bugs.md), [security_audit.md](./security_audit.md) |
| **Low** | 4 (functional) + 1 (security audit) | [backend_bugs.md](./backend_bugs.md), [frontend_bugs.md](./frontend_bugs.md), [fullstack_and_ux_bugs.md](./fullstack_and_ux_bugs.md), [security_audit.md](./security_audit.md) |

## Documents

1. **[backend_bugs.md](./backend_bugs.md)** — FastAPI endpoints, SQLAlchemy/Pydantic logic, LLM service integration, validator, and database seeding bugs.
2. **[frontend_bugs.md](./frontend_bugs.md)** — React state management, sandbox iframe test execution, modal lifecycle, and UI rendering bugs.
3. **[fullstack_and_ux_bugs.md](./fullstack_and_ux_bugs.md)** — Frontend-backend API contract mismatches, security/sandbox risks, and missing feature wiring.
4. **[security_audit.md](./security_audit.md)** — Comprehensive security audit (`SEC-01` through `SEC-09`) with root cause analysis and proposed remediations.
