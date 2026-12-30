"""Run the local unittest inventory and the five pinned V11 suites.

Invoke as a module from the repository root, with the research folder, the
V9 Python VM, and the repository root on PYTHONPATH. Write only digests and
test names to a new output directory. Never download data or run a trial.
"""
import argparse
import ast
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
PKG = "tools.hcsn.grounded_stem_20261230"
ADAPTER = "test_research_discovery"


def declared():
    """Independent source inventory. Do not import experiment files."""
    cases, helpers = [], []
    for path in sorted(HERE.rglob("*.py")):
        parts = path.relative_to(HERE).with_suffix("").parts
        module = ".".join((PKG, *parts))
        tree = ast.parse(path.read_bytes())
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                bases = [ast.unparse(b).rsplit(".", 1)[-1] for b in node.bases]
                if not {"TestCase", "IsolatedAsyncioTestCase"}.intersection(bases):
                    continue
                for method in node.body:
                    if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if method.name.startswith("test"):
                            cases.append(f"{module}.{node.name}.{method.name}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("test_") and not ast.unparse(node.args):
                    helpers.append(f"{module}.{node.name}")
    upstream = f"{PKG}.hia_v11_full166.test_upstream"
    helpers.remove(upstream)  # Run isolated under V11, never under the V9 interpreter.
    helpers += [f"{PKG}.mobile_next_nl_test.tests", f"{PKG}.mobile_next_nlx_test.examples"]
    return cases, helpers


class Receipt(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.ok = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.ok.append(test.id())


def run_local():
    cases, helpers = declared()
    wanted = Counter(cases + helpers)
    modules = [f"{PKG}.{p.stem}" for p in sorted(HERE.glob("test*.py"))]
    suite = unittest.TestLoader().loadTestsFromNames(modules)
    result = Receipt()
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        suite.run(result)
    got = Counter(result.ok)
    missing, extra = sorted(wanted - got), sorted(got - wanted)
    if (not result.wasSuccessful() or result.skipped or result.expectedFailures
            or result.testsRun != len(wanted) or len(wanted) != len(cases + helpers)
            or missing or extra):
        raise SystemExit(json.dumps(dict(
            tests_run=result.testsRun, failures=len(result.failures),
            errors=len(result.errors), skipped=len(result.skipped),
            missing_or_unsuccessful=missing, unexpected=extra,
        ), sort_keys=True))
    conventional = set(modules) - {f"{PKG}.{ADAPTER}"}
    rows = []
    for name in cases:
        group = "standard" if name.rsplit(".", 2)[0] in conventional else "extra_case"
        rows.append((group, name))
    rows.extend(("function", name) for name in helpers)
    return rows


def run_v11(profile):
    # Validate the upstream source manifest before importing its test modules.
    check = r'''
import hashlib, json, sys, unittest
from pathlib import Path
profile = Path(sys.argv[1]).resolve()
here = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(here))
import hia_v11_full166 as suite
manifest = (here / "hia_v11_sources.sha256").read_bytes()
if hashlib.sha256(manifest).hexdigest() != suite.MANIFEST:
    raise RuntimeError("changed V11 manifest")
for line in manifest.decode().splitlines():
    sha, rel = line.split("  ")
    if hashlib.sha256((profile / rel).read_bytes()).hexdigest() != sha:
        raise RuntimeError("changed V11 source " + rel)
sys.path.insert(0, str(profile))
results = suite.test_upstream()
names = []
for name in suite.SUITES:
    group = unittest.TestLoader().loadTestsFromName("tests.test_hia_hcsn_" + name)
    ids = [test.id() for sub in group for test in sub]
    identity = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    if identity != results[name]["method_ids_sha256"]:
        raise RuntimeError("upstream method list drift")
    names.extend(ids)
print(json.dumps(names))
'''
    cmd = [sys.executable, "-ISB", "-c", check, str(profile.resolve()), str(HERE)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode:
        raise SystemExit("V11 isolated replay failed")
    names = json.loads(proc.stdout)
    if len(set(names)) != len(names):
        raise SystemExit("duplicate V11 test ID")
    return [("upstream_v11", name) for name in names]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v11", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("optimized Python disables test assertions")
    if args.output.exists():
        raise SystemExit("output directory already exists")
    rows = sorted(run_local() + run_v11(args.v11))
    inventory = "group\ttest_id\tstatus\n" + "".join(
        f"{group}\t{name}\tok\n" for group, name in rows
    )
    summary = dict(
        schema="hepta.unittest.inventory.v1",
        groups=dict(Counter(group for group, _ in rows)),
        passed=len(rows), failed=0, errors=0, skipped=0,
        inventory_sha256=sha256(inventory.encode()).hexdigest(),
        sources={name: sha256((HERE / name).read_bytes()).hexdigest()
                 for name in (Path(__file__).name, ADAPTER + ".py", "test_hia_action.py")},
    )
    report = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    args.output.mkdir(parents=True)
    (args.output / "unittest_inventory.tsv").write_bytes(inventory.encode())
    (args.output / "unittest_summary.json").write_bytes(report.encode())
    print(report, end="")


if __name__ == "__main__":
    main()
