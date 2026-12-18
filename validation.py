"""Executable validation cases. Each returns a dict with expected/observed/pass/evidence."""
import csv, hashlib, os, tempfile
from itertools import product
from portal import Portal, PortalError, STATUSES, FIELDS

INPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "input", "practice-data.csv")

def _fresh():
    return Portal().load_csv(INPUT)

def _try(fn, *a):
    try:
        fn(*a); return "ALLOWED"
    except PortalError as e:
        return e.code

def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]

def case(test_id, name, expected, observed, ok, evidence):
    return dict(test_id=test_id, test_case=name, expected=expected, observed=observed,
                pass_fail="PASS" if ok else "FAIL", evidence=evidence)

def t01_normal():
    p = _fresh()
    counts = {s: sum(r["status"] == s for r in p.records.values()) for s in sorted(STATUSES)}
    p.transition("recruiter", "APPLICATION-0011", "pending")
    p.transition("recruiter", "APPLICATION-0011", "closed")
    final = p.records["APPLICATION-0011"]["status"]
    ok = len(p.records) == 24 and not p.rejected and final == "closed"
    return case("T01", "Normal input: load 24 records; recruiter moves 0011 open->pending->closed",
        "24 records loaded, 0 rejected; both legal transitions succeed; final status closed",
        f"{len(p.records)} loaded, {len(p.rejected)} rejected, counts={counts}; 0011 final={final}",
        ok, "audit seq 1-2 OK (working-output/audit-log.csv)")

def t02_missing():
    out = []
    with tempfile.TemporaryDirectory() as d:
        e = os.path.join(d, "empty.csv"); open(e, "w").close()
        h = os.path.join(d, "header.csv")
        with open(h, "w") as fh: fh.write(",".join(FIELDS) + "\n")
        m = os.path.join(d, "missing.csv")
        with open(m, "w") as fh:
            fh.write(",".join(FIELDS) + "\nAPPLICATION-9001,owner,,Submitted Date 1,recruiter\n"
                     "APPLICATION-9002,agent,open,Submitted Date 2,recruiter\n")
        pe, ph, pm = Portal().load_csv(e), Portal().load_csv(h), Portal().load_csv(m)
        nf = _try(Portal().load_csv, os.path.join(d, "nope.csv"))
    ok = (len(pe.records) == 0 and len(ph.records) == 0 and nf == "INVALID_INPUT"
          and len(pm.records) == 1 and len(pm.rejected) == 1
          and "APPLICATION-9001" not in pm.records)
    return case("T02", "Missing/empty input: empty file, header-only, absent file, row with blank status",
        "No crash; empty inputs -> 0 records; absent file -> INVALID_INPUT; blank status row rejected (not defaulted)",
        f"empty={len(pe.records)}, header-only={len(ph.records)}, absent file={nf}, "
        f"blank-status row: loaded={len(pm.records)} rejected={pm.rejected}", ok,
        "synthetic temp files created in test; see test-log.txt")

def t03_invalid_transitions():
    p = _fresh(); res = {}
    for src, dst in product(sorted(STATUSES), sorted(STATUSES)):
        app = next(a for a, r in p.records.items() if r["status"] == src)
        q = _fresh()
        res[(src, dst)] = _try(q.transition, "recruiter", app, dst)
    legal = {("open", "pending"), ("pending", "open"), ("pending", "closed")}
    ok = all((res[k] == "ALLOWED") == (k in legal) for k in res)
    bad = {f"{a}->{b}": v for (a, b), v in res.items() if (a, b) not in legal}
    return case("T03", "Constraint violation: every illegal status transition (incl. open->closed, closed->open, same->same)",
        "3 legal transitions ALLOWED; other 6 combinations -> INVALID_TRANSITION",
        f"legal allowed: {sorted(f'{a}->{b}' for k,v in res.items() if v=='ALLOWED' for a,b in [k])}; "
        f"rejected: {bad}", ok, "full 3x3 matrix executed on practice records; denials in audit log")

def t04_unauthorized():
    p = _fresh(); denied = 0; total = 0
    before = {a: r["status"] for a, r in p.records.items()}
    for app, dst in product(list(p.records), sorted(STATUSES)):
        total += 1
        denied += _try(p.transition, "viewer", app, dst) == "UNAUTHORIZED"
    unchanged = before == {a: r["status"] for a, r in p.records.items()}
    other = [_try(p.transition, r, "APPLICATION-0011", "pending") for r in ("owner", "agent", "requester", "", None, "admin")]
    read_viewer = _try(p.get, "viewer", "APPLICATION-0001")
    read_anon = _try(p.get, None, "APPLICATION-0001")
    ok = (denied == total == 72 and unchanged and all(o == "UNAUTHORIZED" for o in other)
          and read_viewer == "ALLOWED" and read_anon == "UNAUTHORIZED")
    return case("T04", "Unauthorized access: viewer/unknown/blank roles attempt status changes; anonymous read",
        "viewer write attempts on all 24 records x 3 statuses denied (72); unknown/blank roles denied; viewer READ allowed; anonymous read denied; no data changed",
        f"viewer denied {denied}/{total}; records unchanged={unchanged}; other roles={other}; "
        f"viewer read={read_viewer}; anonymous read={read_anon}", ok, "audit-log.csv outcome=DENIED rows")

def t05_unknown_id_status():
    p = _fresh()
    a = _try(p.transition, "recruiter", "APPLICATION-9999", "pending")
    b = _try(p.transition, "recruiter", "APPLICATION-0011", "archived")
    ok = a == "NOT_FOUND" and b == "INVALID_INPUT"
    return case("T05", "Constraint violation: unknown application id / unknown status value",
        "NOT_FOUND and INVALID_INPUT; no record created", f"unknown id={a}; unknown status={b}", ok, "audit log")

def t06_data_quality():
    p = _fresh()
    ok = len(p.warnings) == 24 and all("not ISO" in w for w in p.warnings)
    return case("T06", "Data quality: submitted_date vs data dictionary (ISO date/time)",
        "Non-ISO values flagged, not silently replaced",
        f"{len(p.warnings)} warnings, e.g. {p.warnings[0] if p.warnings else 'none'}; stored value unchanged="
        f"{p.records['APPLICATION-0001']['submitted_date']!r}", ok,
        "FINDING: all 24 dates are placeholders ('Submitted Date N'); documented as limitation")

def t07_original_untouched():
    h1 = sha(INPUT); p = _fresh()
    p.transition("recruiter", "APPLICATION-0011", "pending")
    with tempfile.TemporaryDirectory() as d:
        p.save_csv(os.path.join(d, "o.csv"))
    h2 = sha(INPUT)
    return case("T07", "Original input preserved after processing", "Input file hash identical before/after",
                f"sha256[:16] before={h1} after={h2}", h1 == h2, "hash comparison")

ALL = [t01_normal, t02_missing, t03_invalid_transitions, t04_unauthorized, t05_unknown_id_status,
       t06_data_quality, t07_original_untouched]

def run_all():
    return [f() for f in ALL]
