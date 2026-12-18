import unittest
import validation as v
from portal import Portal, Unauthorized, InvalidTransition

class Cases(unittest.TestCase):
    pass

for fn in v.ALL:
    def make(fn):
        def t(self):
            r = fn(); self.assertEqual(r["pass_fail"], "PASS", r["observed"])
        return t
    setattr(Cases, "test_" + fn.__name__, make(fn))

class Extras(unittest.TestCase):
    def test_denied_attempts_are_audited(self):
        p = Portal().load_csv(v.INPUT)
        with self.assertRaises(Unauthorized): p.transition("viewer", "APPLICATION-0011", "pending")
        with self.assertRaises(InvalidTransition): p.transition("recruiter", "APPLICATION-0004", "open")
        self.assertEqual([a["outcome"] for a in p.audit], ["DENIED", "DENIED"])

    def test_authz_checked_before_transition_validity(self):
        p = Portal().load_csv(v.INPUT)   # viewer + illegal transition must reveal nothing but UNAUTHORIZED
        with self.assertRaises(Unauthorized): p.transition("viewer", "APPLICATION-0004", "open")

if __name__ == "__main__":
    unittest.main(verbosity=2)
