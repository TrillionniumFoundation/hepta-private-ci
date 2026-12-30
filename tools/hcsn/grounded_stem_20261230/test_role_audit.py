"""Mutate the frozen offline report. Original Rust contract tests run in role_audit.py."""
import copy
import json
from pathlib import Path
import unittest

from role_audit import strict_object, unchanged


class OfflineAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads(Path(__file__).with_name("role_audit_results.json").read_bytes(),
                              object_pairs_hook=strict_object)

    def mutate(self, callback):
        copy_report = copy.deepcopy(self.base)
        callback(copy_report)
        with self.assertRaisesRegex(ValueError,"disagrees"):
            unchanged(self.base,copy_report)

    def test_exact_audit_recheck_is_idempotent(self):
        for _ in range(2):
            unchanged(self.base,copy.deepcopy(self.base))
        self.assertFalse(self.base["admission_issued"])
        self.assertEqual(self.base["qualified_roles"],[])

    def test_missing(self):
        for role in self.base["roles"]:
            self.mutate(lambda x:x["roles"][role]["metrics"].pop())

    def test_wrong_role_and_family(self):
        self.mutate(lambda x:x["roles"]["Value"]["metrics"].append(x["roles"]["Decision"]["metrics"][0]))
        self.mutate(lambda x:x["roles"]["Representation"].update(allowed_families=["Control"]))
        self.mutate(lambda x:x["roles"]["Communication"].update(allowed_families=["*"]))
        self.mutate(lambda x:x["roles"].update(point=x["roles"]["Decision"]))

    def test_cross_panel_replay(self):
        self.mutate(lambda x:x["signals"]["DecisionTaskSuccess"].__setitem__(
            1,x["signals"]["DecisionTaskSuccess"][0]))
        self.mutate(lambda x:x["checks"].update(probe_sha256=x["checks"]["live_sha256"]))

    def test_scalars_are_typed(self):
        self.mutate(lambda x:x["signals"]["DecisionCoverage"][0].update(numerator=51.0))
        self.mutate(lambda x:x["roles"]["Value"]["metrics"][0].__setitem__(2,"Ppm"))
        self.mutate(lambda x:x["roles"]["Decision"]["metrics"][0].__setitem__(3,1))

    def test_relabel_and_grant(self):
        self.mutate(lambda x:x.update(qualified_roles=["Decision"]))
        self.mutate(lambda x:x.update(authority="GRANT"))
        self.mutate(lambda x:x.update(independent_metrics=3))
        self.mutate(lambda x:x.update(admission_issued=True))

    def test_duplicate_keys(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            json.loads('{"active":false,"active":true}',object_pairs_hook=strict_object)


if __name__ == "__main__":
    unittest.main()
