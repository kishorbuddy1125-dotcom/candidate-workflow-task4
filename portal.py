"""Minimal recruitment-portal application workflow (synthetic data only).

Rules under test (documented assumptions, see README):
  * Statuses: open, pending, closed.
  * Allowed transitions: open->pending, pending->open, pending->closed.
    'closed' is terminal; open->closed is NOT allowed (must pass via pending).
  * Authorization: only actor role 'recruiter' may change status.
    'viewer' is read-only. Any other/missing role is denied.
"""
import csv, datetime, os

FIELDS = ["application_id", "role", "status", "submitted_date", "reviewer_role"]
STATUSES = {"open", "pending", "closed"}
TRANSITIONS = {"open": {"pending"}, "pending": {"open", "closed"}, "closed": set()}
CAN_WRITE = {"recruiter"}
CAN_READ = {"recruiter", "viewer"}


class PortalError(Exception):
    code = "ERROR"

class InvalidTransition(PortalError): code = "INVALID_TRANSITION"
class Unauthorized(PortalError): code = "UNAUTHORIZED"
class NotFound(PortalError): code = "NOT_FOUND"
class InvalidInput(PortalError): code = "INVALID_INPUT"


def _is_iso(value):
    try:
        datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except (ValueError, AttributeError):
        return False


class Portal:
    def __init__(self):
        self.records = {}       # application_id -> dict
        self.warnings = []      # data-quality findings (nothing is silently fixed)
        self.rejected = []      # (row_number, reason)
        self.audit = []         # every attempt, allowed or denied

    # ---- loading -------------------------------------------------------
    def load_csv(self, path):
        if not os.path.exists(path):
            raise InvalidInput(f"input file not found: {path}")
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                return self                      # completely empty file
            missing = [f for f in FIELDS if f not in reader.fieldnames]
            if missing:
                raise InvalidInput(f"missing columns: {missing}")
            for n, row in enumerate(reader, start=2):
                self._add(n, row)
        return self

    def _add(self, n, row):
        for f in FIELDS:
            if row.get(f) is None or row[f].strip() == "":
                self.rejected.append((n, f"empty/missing value for '{f}'"))
                return
        if row["status"] not in STATUSES:
            self.rejected.append((n, f"unknown status '{row['status']}'"))
            return
        if row["application_id"] in self.records:
            self.rejected.append((n, f"duplicate id '{row['application_id']}'"))
            return
        if not _is_iso(row["submitted_date"]):
            self.warnings.append(
                f"{row['application_id']}: submitted_date '{row['submitted_date']}' "
                "is not ISO 8601 (kept as-is, not replaced)")
        self.records[row["application_id"]] = {f: row[f] for f in FIELDS}

    # ---- operations ----------------------------------------------------
    def _log(self, actor, action, app_id, outcome, detail=""):
        self.audit.append({"seq": len(self.audit) + 1, "actor_role": actor,
                           "action": action, "application_id": app_id,
                           "outcome": outcome, "detail": detail})

    def get(self, actor_role, app_id):
        if actor_role not in CAN_READ:
            self._log(actor_role, "read", app_id, "DENIED", "role cannot read")
            raise Unauthorized(f"role {actor_role!r} may not read records")
        if app_id not in self.records:
            self._log(actor_role, "read", app_id, "DENIED", "not found")
            raise NotFound(app_id)
        self._log(actor_role, "read", app_id, "OK")
        return dict(self.records[app_id])

    def transition(self, actor_role, app_id, new_status):
        action = f"transition->{new_status}"
        if actor_role not in CAN_WRITE:                      # authz first
            self._log(actor_role, action, app_id, "DENIED", "unauthorized role")
            raise Unauthorized(f"role {actor_role!r} may not change status")
        if app_id not in self.records:
            self._log(actor_role, action, app_id, "DENIED", "not found")
            raise NotFound(app_id)
        if new_status not in STATUSES:
            self._log(actor_role, action, app_id, "DENIED", "unknown status")
            raise InvalidInput(f"unknown status {new_status!r}")
        current = self.records[app_id]["status"]
        if new_status not in TRANSITIONS[current]:
            self._log(actor_role, action, app_id, "DENIED", f"{current}->{new_status} not allowed")
            raise InvalidTransition(f"{current} -> {new_status} is not allowed")
        self.records[app_id]["status"] = new_status
        self._log(actor_role, action, app_id, "OK", f"{current}->{new_status}")
        return dict(self.records[app_id])

    # ---- output --------------------------------------------------------
    def save_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(self.records.values())

    def save_audit(self, path):
        cols = ["seq", "actor_role", "action", "application_id", "outcome", "detail"]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(self.audit)
