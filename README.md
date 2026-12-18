# Task 04 – Test and Deploy Demo (Recruitment Portal, synthetic data)

Tests **invalid status transitions** and **unauthorized access** on a small, local demo of the
application workflow before "deployment". Everything runs locally with the Python 3 standard library only
(no credentials, no network, no real data; all records are synthetic).

## Files
| Path | Purpose |
|---|---|
| `input/practice-data.csv` | ORIGINAL supplied input (24 records, 5 fields) – never modified |
| `input/data-dictionary.csv`, `validation-template.csv`, `mock-input.json` | Supplied reference files (mock-input.json is identical in content to the CSV) |
| `portal.py` | Demo app: loader, state machine, role checks, audit log |
| `validation.py` | 7 executable validation cases (expected / observed / evidence) |
| `test_portal.py` | unittest suite wrapping the validation cases + 2 extra tests (9 tests) |
| `demo.py` | Scripted demo; writes all outputs to `working-output/` |
| `working-output/working-output.csv` | WORKING OUTPUT: records after the demo's transitions |
| `working-output/audit-log.csv` | Every attempt (OK/DENIED) – evidence for the QA cases |
| `working-output/validation-results.csv` | Completed validation template |
| `working-output/demo-log.txt`, `test-log.txt` | Console evidence |
| `QA_REPORT.md` | QA report |

## Run it
```
python3 demo.py                 # runs demo, regenerates working-output/*
python3 -m unittest -v test_portal   # 9 tests
```
Python 3.9+ recommended.

## Original → output workflow
`input/practice-data.csv` → `Portal.load_csv` (validates, flags, rejects – never silently fixes) →
demo transitions via `Portal.transition(actor_role, id, new_status)` → `working-output/working-output.csv`
+ `audit-log.csv`. Original is verified unchanged by hash (T07).

## Documented rules / assumptions
* Fields: `application_id` (text), `role`, `status`, `submitted_date`, `reviewer_role` (per data dictionary).
* Statuses seen in data: `open`, `pending`, `closed` (9 / 10 / 5 records).
* **Allowed transitions (assumed – the brief does not define them):** open→pending, pending→open, pending→closed.
  `closed` is terminal; open→closed and same-status moves are invalid.
* **Authorization (assumed):** the *acting* user's role is passed to each call. `recruiter` can read and change
  status; `viewer` is read-only; any other, blank or missing role is denied. Authorization is checked
  **before** transition validity so unauthorized users learn nothing about record state.
* The record's `role` field (owner/agent/requester) is treated as the applicant-side role and is not used for permissions.
  `reviewer_role` is kept as data; it is not used as the acting identity.

## Limitations
* Demo is a Python module/CLI, not a deployed web server; "deployment" is a local sandbox run only.
* All 24 `submitted_date` values are placeholders ("Submitted Date N"), not the ISO date/time the dictionary specifies.
  They are flagged (24 warnings) and preserved, not replaced.
* No authentication – the caller's role is trusted input. Real deployment needs authenticated identities.
* In-memory state; no concurrency or persistence tests.
* Transition and permission rules are my assumptions; confirm with the project owner.
