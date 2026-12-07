import json
import random
import subprocess
import sys
import unittest

from .software_alpha import alpha_source, observation_contract, verify_alpha
from .software_mixed_cases import alpha_rename
from .software_tasks import BUILDERS, CHILD


def execute(source, inputs):
    process = subprocess.run([sys.executable, "-I", "-B", "-c", CHILD],
        input=json.dumps(dict(source=source, inputs=inputs)), text=True,
        capture_output=True, timeout=3, check=True)
    return json.loads(process.stdout)


class AlphaTests(unittest.TestCase):
    def test_actual_scope_shadowing_nested_comprehensions_and_unbound_local(self):
        cases = [
            ("def solve(x):\n    y = [x for x in x]\n    return [x, y]\n", [[[1, 2]], [[]]]),
            ("def solve(x):\n    y = x\n    return [y for y in y]\n", [[[3, 4]]]),
            ("def solve(xs):\n    return [[a+b for b in xs] for a in xs]\n", [[[1, 3]]]),
            ("def solve(x):\n    return y\n    y = x\n", [[1]]),
            ("def solve(x, /, y):\n    return x+y\n", [[1, 4], [2, 5]]),
            ("def solve(x):\n    return ['x', x]\n", [[7]]),
        ]
        for source, inputs in cases:
            with self.subTest(source=source):
                witness = alpha_source(source)
                self.assertEqual(execute(source, inputs), execute(witness["canonical_source"], inputs))
                self.assertTrue(verify_alpha(json.loads(json.dumps(witness)), source))

    def test_all_controlled_task_templates_match_after_renaming(self):
        rng = random.Random(911001)
        for family, builder in BUILDERS.items():
            task = builder(rng, 0)
            for source in task["sources"]:
                with self.subTest(family=family, source=source):
                    original = alpha_source(source)
                    renamed = alpha_source(alpha_rename(source, 0))
                    self.assertEqual(original["canonical_source"], renamed["canonical_source"])
                    self.assertEqual(execute(source, task["inputs"]),
                                     execute(original["canonical_source"], task["inputs"]))

    def test_different_scope_references_and_literals_do_not_collapse(self):
        one = "def solve(xs):\n    x = 4\n    return [x for x in xs]\n"
        two = "def solve(xs):\n    x = 4\n    return [x for y in xs]\n"
        self.assertNotEqual(alpha_source(one)["canonical_source"], alpha_source(two)["canonical_source"])
        self.assertNotEqual(alpha_source(one)["canonical_source"], alpha_source(one.replace("4", "5"))["canonical_source"])

    def test_unproven_observations_are_rejected(self):
        sources = [
            "def solve(x):\n    return locals()\n",
            "def solve(x):\n    return eval('x')\n",
            "def solve(x):\n    return x.__class__\n",
            "def solve(x):\n    return str(x for x in x)\n",
            "def solve(x):\n    return sum((y for y in x), start=1)\n",
            "def solve(sum):\n    return sum([1])\n",
            "def solve(x):\n    return external+x\n",
            "def solve(x):\n    global y\n    y=x\n    return y\n",
            "def solve(_hepta_alpha_0_0):\n    return _hepta_alpha_0_0\n",
            "def solve(x):\n    return x is None\n",
            "def solve(x):\n    return (y for y in x)\n",
            "def solve(x):\n    return x.append\n",
            "def solve(xs):\n    return list(set(xs))\n",
            "def solve(xs):\n    return set(xs)\n",
            "def solve(x):\n    return [p[1] for p in sorted({((x*x)-(x*x), i) for i in range(8)})]\n",
            "def solve(xs):\n    return [xs.append(1e308*1e308-1e308*1e308), sorted(set(xs))]\n",
            "def solve(xs):\n    xs.append(1)\n    return sorted(set(xs))\n",
        ]
        for source in sources:
            with self.subTest(source=source), self.assertRaises((ValueError, SyntaxError)):
                alpha_source(source)

    def test_actual_observer_failures_do_not_become_alpha_credit(self):
        cases = [
            ("def solve(x):\n    return (x*x)-(x*x)\n", [[1e308]], "OUTSIDE_OBSERVATION_CONTRACT"),
            ("def solve(x):\n    x.append(x)\n    return x\n", [[[]]], "OUTSIDE_OBSERVATION_CONTRACT"),
            ("def solve(x):\n    return len(x)\n", [[1]], "OBSERVED_IN_CONTRACT"),
        ]
        for source, inputs, expected in cases:
            for text in (source, alpha_source(source)["canonical_source"]):
                process = subprocess.run([sys.executable, "-I", "-B", "-c", CHILD],
                    input=json.dumps(dict(source=text, inputs=inputs)), text=True,
                    capture_output=True, timeout=3)
                record = dict(returncode=process.returncode, checked_cases=len(inputs),
                    observed=json.loads(process.stdout) if process.returncode == 0 else None)
                self.assertEqual(observation_contract(record)["status"], expected)


if __name__ == "__main__":
    unittest.main()
