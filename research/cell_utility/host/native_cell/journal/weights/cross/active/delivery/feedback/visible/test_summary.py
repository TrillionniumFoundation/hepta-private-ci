"""Reconcile SDK calls, stage frames and active installs independently."""
import json
from pathlib import Path
import unittest


def results():
    return json.loads((Path(__file__).parent/"results.json").read_text())


def frame_size(stage, ordinal):
    return len((json.dumps([stage, ordinal], separators=(",", ":"))+"\n").encode())


class Aggregate(unittest.TestCase):
    def test_positive(self):
        expected = 0
        # One cold task for each world, plus a repeat with confirmed feedback.
        for n, count in ((2, 12), (1, 36)):
            phases = [("serve", 1), ("observe", 1), ("begin", 1), ("terminal", 1)]
            phases.extend(("tool", i+1) for i in range(n))
            phases.extend(("item", i+1) for i in range(2*n+1))
            expected += count*sum(frame_size(*point) for point in phases)
        for mode, r in results()["approved"].items():
            self.assertEqual(r["service"]["first_reads"], 36)
            self.assertEqual(r["service"]["repeat_reads"], 24)
            self.assertEqual(r["feedback"]["feedback_n"], 48)
            self.assertEqual(r["agent"], dict(served=48, learned=48, actual=60, callbacks=60,
                                              items=168, terminals=48))
            self.assertEqual(r["checks"]["blocked"], 48)
            self.assertEqual(r["checks"]["withdrawals"], 48)
            self.assertEqual(r["approvals"]["questions"], 420)
            for stage in ("execution", "withdrawal"):
                worker = r[stage]["bind"]
                self.assertEqual(worker["same"]["cached"], 24)
                self.assertEqual(worker["changed"]["raw"], 24*986)
                self.assertEqual(worker["predict"]["n"], 48)
                self.assertEqual(worker["audit"]["n"], 96)
            if mode == "peer":
                self.assertEqual(r["approvals"]["sent"], expected)
                self.assertEqual(r["approvals"]["received"], 24*len(b"ready\n")+420*len(b"yes\n"))
            else:
                self.assertNotIn("sent", r["approvals"])

    def test_controls(self):
        panels = results()["controls"]
        for key, data in panels["direct"]["tests"].items():
            a = data["counts"]
            self.assertEqual(a, panels["peer"]["tests"][key]["counts"])
            self.assertEqual(a.get("learned", 0), 0)
            self.assertEqual(a.get("terminals", 0), 0)
            self.assertEqual(a["test"], a["blocked"])
            self.assertEqual(a.get("actual", 0), a.get("callbacks", 0))
            if key == "item_deny":
                self.assertEqual(a.get("items"), sum(range(5)))
            if key.startswith("tool_") or key == "serve_deny":
                self.assertEqual(a.get("served", 0), 0)
                self.assertEqual(a.get("actual", 0), int(key in ("tool_deny", "tool_current")))
            else:
                self.assertEqual(a["actual"], a["test"]*2)
                self.assertEqual(a["served"], a["test"])


if __name__ == "__main__":
    unittest.main()
