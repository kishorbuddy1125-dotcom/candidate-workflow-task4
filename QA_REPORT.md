# QA Report – Test and Deploy Demo
Scope: invalid status transitions and unauthorized access, tested before demo deployment.
Input: `practice-data.csv` (synthetic, 24 records × 5 fields). Environment: local Python 3, stdlib only.
Result: **7 / 7 validation cases PASS; 9 / 9 unit tests OK.** Demo is cleared for local/sandbox deployment, with the findings below.

## Rules tested (assumptions – see README)
* Legal transitions: open→pending, pending→open, pending→closed. `closed` is terminal.
* Only `recruiter` may change status; `viewer` is read-only; unknown/blank roles are denied.

## Validation cases
| ID | Case | Expected | Observed | Result | Evidence |
|---|---|---|---|---|---|
| T01 | Normal input | 24 loaded, 0 rejected; open→pending→closed succeeds for APPLICATION-0011 | 24 loaded, 0 rejected; counts closed 5 / open 9 / pending 10; 0011 final = closed | PASS | `demo-log.txt` §1, `audit-log.csv` |
| T02 | Missing / empty input | No crash; empty file and header-only → 0 records; absent file → INVALID_INPUT; blank `status` row rejected, not defaulted | empty = 0, header-only = 0, absent = INVALID_INPUT, blank-status row rejected (row 2), valid row loaded | PASS | `test-log.txt`; temp synthetic files |
| T03 | Constraint violation – invalid transitions | 3 legal moves allowed; other 6 combos rejected | Allowed: open→pending, pending→closed, pending→open. Rejected (INVALID_TRANSITION): closed→closed, closed→open, closed→pending, open→closed, open→open, pending→pending | PASS | `demo-log.txt` §2, `audit-log.csv` |
| T04 | Unauthorized access | Viewer denied on all 24 records × 3 target statuses; other roles denied; viewer can read; anonymous read denied; no data changed | Viewer denied 72/72; records unchanged; owner/agent/requester/blank/None/admin all UNAUTHORIZED; viewer read allowed; anonymous read UNAUTHORIZED | PASS | `demo-log.txt` §3, `audit-log.csv` |
| T05 | Unknown id / unknown status | NOT_FOUND / INVALID_INPUT, nothing created | NOT_FOUND; INVALID_INPUT | PASS | `audit-log.csv` |
| T06 | Data quality vs dictionary | Non-ISO dates flagged, not replaced | 24 warnings; stored value `Submitted Date 1` unchanged | PASS (finding) | `data-quality-warnings.txt` |
| T07 | Original preserved | Input hash identical before/after | sha256[:16] 8471d7e6664c4f87 both times; matches uploaded file | PASS | hash comparison in `validation.py` |

Extra tests: denied attempts are written to the audit log; authorization is evaluated before transition validity
(a viewer attempting an illegal transition gets UNAUTHORIZED only).

## Demo run summary (`demo-log.txt`)
3 legal transitions applied (0011 ×2, 0016 ×1); 3 invalid transitions blocked; 4 unauthorized/invalid-target attempts blocked.
Audit log: 10 entries (3 OK, 7 DENIED).

## Findings and risks
1. **Data quality (medium):** all `submitted_date` values are placeholders, not ISO date/time. Flagged and preserved; needs real values before any date-based logic.
2. **Rules are assumed (medium):** the brief defines no state machine or permission matrix; those used here need owner sign-off.
3. **No authentication (high for production):** the caller's role is trusted. Fine for a sandbox demo, not for a real deployment.
4. **Not covered:** concurrency, persistence, web/HTTP layer, performance.

## Reproduce
`python3 demo.py && python3 -m unittest -v test_portal` – see README.
