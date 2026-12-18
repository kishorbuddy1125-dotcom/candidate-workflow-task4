"""Run the scripted demo and produce all evidence files in ./working-output/."""
import csv, os, shutil
import validation as v
from portal import Portal, PortalError

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "working-output")
os.makedirs(OUT, exist_ok=True)

def step(p, actor, app, dst):
    try:
        r = p.transition(actor, app, dst)
        print(f"  OK      {actor:9} {app} -> {dst:8} (now {r['status']})")
    except PortalError as e:
        print(f"  DENIED  {actor:9} {app} -> {dst:8} [{e.code}] {e}")

p = Portal().load_csv(v.INPUT)
print(f"Loaded {len(p.records)} records, {len(p.rejected)} rejected, {len(p.warnings)} data-quality warnings")
print("\n1. Normal workflow (recruiter):")
step(p, "recruiter", "APPLICATION-0011", "pending")
step(p, "recruiter", "APPLICATION-0011", "closed")
step(p, "recruiter", "APPLICATION-0016", "pending")
print("\n2. Invalid transitions (recruiter):")
step(p, "recruiter", "APPLICATION-0011", "open")      # closed is terminal
step(p, "recruiter", "APPLICATION-0017", "closed")    # open -> closed skips pending
step(p, "recruiter", "APPLICATION-0017", "open")      # same status
print("\n3. Unauthorized access:")
step(p, "viewer", "APPLICATION-0017", "pending")
step(p, "requester", "APPLICATION-0017", "pending")
step(p, "", "APPLICATION-0017", "pending")
step(p, "recruiter", "APPLICATION-9999", "pending")

p.save_csv(os.path.join(OUT, "working-output.csv"))
p.save_audit(os.path.join(OUT, "audit-log.csv"))

results = v.run_all()
cols = ["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]
with open(os.path.join(OUT, "validation-results.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(results)
print("\n4. Validation summary:")
for r in results: print(f"  {r['test_id']} {r['pass_fail']}  {r['test_case']}")
with open(os.path.join(OUT, "data-quality-warnings.txt"), "w") as fh:
    fh.write("\n".join(p.warnings) + "\n")
