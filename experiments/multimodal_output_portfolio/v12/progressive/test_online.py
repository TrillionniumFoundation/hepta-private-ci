"""Check the portable API and its reuse rule independently of native code generation."""
import json
from pathlib import Path
import tempfile
import unittest

from portable import load, DEFAULT
from online import np, torch, ROOT, backup, evaluate, S, TOL
from check_native import oracle


class OnlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.g = load(oracle)

    def test_archived_request(self):
        case = json.loads((ROOT/"request.jsonl").read_text())
        events = iter(case["completed"])
        out = self.g(case["inputs"],lambda m:next(events))
        example = json.loads((ROOT/"response.jsonl").read_text())
        for a,b in zip(out.pop("outputs"),example.pop("outputs"),strict=True):
            np.testing.assert_array_equal(a,b)
        self.assertEqual(json.loads(json.dumps(out)),example)

    def test_independent_random_posteriors(self):
        r = np.random.default_rng(389401)
        p = r.dirichlet(np.ones(64),96)
        p[:64] = np.eye(64)*(1.-.00002) + .00002*p[:64]
        code,cheap,bound,get = self.g.prepare(p)
        self.assertEqual(cheap.sum(),64)
        moment = self.g.moments(code,p)
        _,opt,live = backup(self.g.graph,moment)
        def rule(node):
            return np.array([np.argmax(get(node,i)) for i in range(len(p))])
        outcome = evaluate(self.g.graph,moment,rule)
        gap = .5*np.log(outcome/opt)
        self.assertTrue(np.all(gap[cheap]<=bound[cheap]+1e-12))
        self.assertTrue(np.all(gap<=TOL+1e-12))
        self.assertLessEqual(.5*np.log(live/opt).max(),8/S+1e-12)

    def test_missing_inputs_and_interruptions(self):
        out = self.g([None]*4,lambda m:False)
        self.assertEqual(sum(out["success"]),0)
        self.assertLessEqual(sum(out["expired"]),4)
        self.assertFalse(out["cached"])
        self.assertEqual([x.size for x in out["outputs"]],[32,32,36,108])
        with self.assertRaises(ValueError):
            self.g([np.full(32,np.nan)]+[None]*3,lambda m:True)

    def test_payload(self):
        with tempfile.TemporaryDirectory() as td:
            file = Path(td)/"broken.json"
            payload = json.loads(DEFAULT.read_text())
            payload["sha256"] = "wrong"
            file.write_text(json.dumps(payload))
            with self.assertRaises(ValueError):
                load(oracle,file)


if __name__ == "__main__":
    unittest.main()
