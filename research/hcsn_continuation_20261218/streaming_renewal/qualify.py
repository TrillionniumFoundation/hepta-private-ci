"""Run one predeclared stream panel into a new output directory."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    module = Path(__file__).resolve().parent
    reference = module.parents[1] / "hcsn_moving_boundary_20261218"
    paths = list(module.glob("*.py")) + [module / "protocol_v1.json"]
    paths += [reference / name for name in (
        "moving_boundary.py", "renewal_transport.py", "aggregate_renewal/forward.py",
        "aggregate_renewal/manual.py", "renewal_vjp/manual.py")]

    def identities():
        return {str(p.relative_to(module.parents[2])):
                hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}

    before = identities()
    (out / "sources_before.json").write_text(json.dumps(before, indent=2) + "\n")
    (out / "protocol.json").write_bytes((module / "protocol_v1.json").read_bytes())
    started, records = time.time(), []

    import numpy as np
    import scipy
    from threadpoolctl import threadpool_info, threadpool_limits
    from . import qualify_derivatives, qualify_forward

    def clean(value):
        if isinstance(value, np.ndarray):
            return clean(value.tolist())
        if isinstance(value, np.generic):
            return clean(value.item())
        if isinstance(value, dict):
            return {str(k): clean(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [clean(v) for v in value]
        if isinstance(value, float) and not math.isfinite(value):
            return {"nonfinite": repr(value)}
        return value

    def record(name, data):
        item = clean({"index": len(records), "name": name, **data})
        filename = f"{len(records):03d}_{name}.json"
        with (out / filename).open("x") as stream:
            json.dump(item, stream, indent=2, allow_nan=False)
            stream.write("\n")
        records.append({"name": name, "file": filename, "passed": bool(data["passed"])})
        print(json.dumps({"stage": name, "passed": bool(data["passed"])}), flush=True)

    failure = None
    try:
        with threadpool_limits(limits=1):
            qualify_forward.run(record)
            qualify_derivatives.run(record)
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        (out / "failure.json").write_text(json.dumps(failure, indent=2) + "\n")
    after = identities()
    summary = {"protocol": "protocol_v1.json", "records": records,
               "source_identity_unchanged": before == after, "sources_before": before,
               "sources_after": after, "failure": failure,
               "passed": failure is None and before == after and all(x["passed"] for x in records),
               "stages": len(records), "passed_stages": sum(x["passed"] for x in records),
               "elapsed_seconds": time.time() - started,
               "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
               "threadpools_after_context": threadpool_info(),
               "cost_scope": "qualification receipt, not a speed comparison"}
    (out / "summary.json").write_text(json.dumps(clean(summary), indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": summary["passed"], "stages": summary["stages"], "failure": failure}), flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
