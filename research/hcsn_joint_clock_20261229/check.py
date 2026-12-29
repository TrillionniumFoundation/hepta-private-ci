"""Run from the audit directory. Data paths never appear in the report."""
import argparse
import json
import math
from pathlib import Path
import replay
import boundaries
import service


def compare(a, b, key=""):
    if isinstance(a, dict):
        assert set(a) == set(b), key
        for name, v in a.items():
            if name == "tied_raw_disagreements":
                continue  # BLAS-dependent ordering inside exact ties
            compare(v, b[name], key+"/"+name)
    elif isinstance(a, list):
        assert len(a) == len(b), key
        for i, v in enumerate(a):
            compare(v, b[i], key+"/"+str(i))
    elif isinstance(a, float):
        assert math.isclose(a, b, abs_tol=2e-13, rel_tol=2e-12), key
    else:
        assert a == b, key


def main():
    if not __debug__:
        raise RuntimeError("assertions must stay enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path("../.."))
    parser.add_argument("--portfolio-root", type=Path)
    parser.add_argument("--dependency-root", type=Path)
    parser.add_argument("--banking-data", type=Path)
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.runtime and not args.banking_data:
        parser.error("--runtime requires --banking-data")
    path = (args.portfolio_root or args.repo)/replay.PORTFOLIO
    q, files = replay.verify(path, args.dependency_root or args.repo)
    report = dict(schema="hepta.joint-clock.independent-cpu.v1", files=files,
                  structural=replay.structure(q), derivatives=replay.derivatives(q),
                  trajectory_records=replay.trajectories(q), analytic=replay.calibration(path, q),
                  counterexamples=boundaries.evidence())
    if args.banking_data:
        report["banking77"] = service.evidence(args.repo, args.banking_data, args.runtime)
    if args.check:
        expected = json.loads(args.check.read_text())
        if args.banking_data is None:
            expected.pop("banking77")
        elif args.runtime is None:
            e = expected["banking77"]
            e["actual_arrays_verified"] = False
            for z in e["tensor_bindings"].values():
                for k in list(z):
                    if not k.endswith("_grid"):
                        del z[k]
        compare(report, expected)
        print("OK", "CPU replay", "BANKING77" if args.banking_data else "without BANKING77",
              "including original arrays" if args.runtime else "without original arrays")
    else:
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
