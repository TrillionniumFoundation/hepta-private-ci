"""Public in-process ABI checks; no subprocess or tool dispatch."""

from copy import deepcopy
import unittest

from .child import REQUEST, execute
from .child_identity import FILES, identity
from .common import canonical, sha
from .test_planner import fixture
from .test_public import raw


def entry(body):
    return dict(body_utf8=body.decode("ascii"), body_sha256=sha(body))


def request():
    state, _, _ = fixture()
    return dict(schema=REQUEST, operation_id="fit", mode="fit", expected_identity=identity(),
        prior_artifact=None, sources=[entry(s.encode()) for s in state["sources"]], task=None)


def run(value):
    encoded = (canonical(value)+"\n").encode()
    return execute(encoded, sha(encoded))


class ChildV2Tests(unittest.TestCase):
    def test_fit_cold_contract_restore_and_decide(self):
        value = request()
        fitted = run(value)
        self.assertEqual((fitted["checkpoint_recomputations"], fitted["arithmetic_function_evaluations"]), (1, 32))
        value.update(operation_id="restore", mode="restore", prior_artifact=fitted["artifact"])
        restored = run(value)
        self.assertEqual((restored["artifact"], restored["artifact_sha256"]), (fitted["artifact"], fitted["artifact_sha256"]))
        _, steps, intents = fixture()
        value.update(operation_id="decide", mode="decide", task=dict(goal=26,
            current_steps=[entry(raw(steps[0]))], read_intents=intents[:1]))
        decision = run(value)
        self.assertEqual(decision["decision"]["next_action"]["arguments"]["token"], "k2")
        self.assertEqual((decision["checkpoint_recomputations"], decision["arithmetic_function_evaluations"]), (1, 40))
        self.assertEqual((decision["artifact"], decision["artifact_sha256"]), (None, fitted["artifact_sha256"]))

    def test_prior_cannot_supply_withdrawn_current_source(self):
        value = request()
        fitted = run(value)
        value.update(mode="decide", prior_artifact=fitted["artifact"])
        _, steps, intents = fixture()
        value["task"] = dict(goal=26, current_steps=[entry(raw(steps[0]))], read_intents=intents[:1])
        value["sources"].pop()
        with self.assertRaises(ValueError):
            run(value)

    def test_private_body_and_old_artifact_rejected(self):
        value = request()
        bad = deepcopy(value)
        bad["sources"][0]["owner_raw_receipt"] = "not-admissible"
        with self.assertRaises(ValueError):
            run(bad)
        fitted = run(value)
        value.update(mode="restore", prior_artifact=fitted["artifact"])
        value["prior_artifact"]["schema"] = "hepta.public-tool-learner-artifact.v1"
        with self.assertRaises(ValueError):
            run(value)

    def test_source_bytes_and_runtime_epoch_are_bound(self):
        value = request()
        value["sources"][0]["body_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            run(value)
        value = request()
        value["expected_identity"]["runtime"]["unicode_version"] = "unbound"
        with self.assertRaises(ValueError):
            run(value)

    def test_public_project_closure_has_no_owner_or_sqlite_dependency(self):
        import ast
        from .child_identity import ROOT
        for name in FILES:
            for node in ast.walk(ast.parse((ROOT / name).read_text())):
                if isinstance(node, ast.Import):
                    self.assertTrue(all(alias.name.split(".")[0] not in ("sqlite3", "subprocess", "os") for alias in node.names))
                elif isinstance(node, ast.ImportFrom) and node.level:
                    self.assertIn(node.module+".py", FILES)


if __name__ == "__main__":
    unittest.main()
