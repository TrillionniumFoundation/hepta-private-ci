"""One bounded, create-only qualification entry; execution requires a frozen hash."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import warnings

from . import config as C
from .evidence import Evidence


def metadata(s):
    return {name: str(getattr(s, "st_"+name)) for name in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def read_pinned(path, size, digest, cleanup):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != size:
        raise ValueError("source must be exact single-link regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        if metadata(os.fstat(fd)) != metadata(before):
            raise RuntimeError("source identity changed before open")
        data = bytearray()
        while True:
            chunk = os.read(fd, min(65536, size+1-len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > size:
                raise ValueError("source read cap")
        after = os.fstat(fd)
        if metadata(after) != metadata(before) or metadata(path.lstat()) != metadata(before):
            raise RuntimeError("source identity changed during read")
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("source whole pin mismatch")
        return bytes(data), metadata(after)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            cleanup.append(type(error).__name__ + ": " + str(error))


def source_check(root, freeze_sha, cleanup):
    path = root / "SOURCE_FREEZE.json"
    if not 0 < path.lstat().st_size <= 65536:
        raise ValueError("source freeze byte cap")
    raw, meta = read_pinned(path, path.lstat().st_size, freeze_sha, cleanup)
    freeze = json.loads(raw)
    if freeze["schema"] != "ndu.scalar-qualification-source-freeze.v1":
        raise ValueError("source freeze schema")
    seen, observations = set(), [{"path": "SOURCE_FREEZE.json", "metadata_decimal": meta}]
    total = 0
    for row in freeze["files"]:
        name = row["path"]
        if name in seen or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("source allowlist path")
        seen.add(name)
        total += row["bytes"]
        if total > 262144:
            raise ValueError("public source/input deployment byte cap")
        _, meta = read_pinned(root / name, row["bytes"], row["sha256"], cleanup)
        observations.append(dict(path=name, bytes=row["bytes"], sha256=row["sha256"],
                                 metadata_decimal=meta))
    return observations


def module_binding(module):
    path = Path(module.__file__).resolve()
    before = path.stat()
    if before.st_size > 1024*1024:
        raise ValueError("runtime module metadata read cap")
    data = path.read_bytes()
    if metadata(before) != metadata(path.stat()):
        raise RuntimeError("runtime module file changed")
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                metadata_decimal=metadata(before))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    e = Evidence(args.output_dir)
    warning_records = []
    def observed_warning(message, category, filename, lineno, file=None, line=None):
        text = str(message)
        if len(text) > 4096 or len(filename) > 2048:
            raise RuntimeError("warning record size cap")
        key = (text, category.__name__, filename, lineno)
        for row in warning_records:
            if tuple(row[k] for k in ("message", "category", "filename", "lineno")) == key:
                row["count"] += 1
                return
        if len(warning_records) >= 64:
            raise RuntimeError("distinct warning cap")
        warning_records.append(dict(message=text, category=category.__name__,
                                    filename=filename, lineno=lineno, count=1))
    try:
        if not sys.dont_write_bytecode:
            raise RuntimeError("run this entry with Python -B")
        e.state["source_checks"]["before"] = source_check(root, args.source_freeze_sha256,
                                                        e.state["cleanup_errors"])
        e.state["source_freeze_sha256"] = args.source_freeze_sha256
        names = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")
        e.state["environment"]["prior_thread_settings"] = {n: os.environ.get(n) for n in names}
        for name in names:
            os.environ[name] = "1"
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            warnings.showwarning = observed_warning
            import numpy as np
            import scipy
            from scipy.optimize import _zeros_py, _slsqp_py
            import scalar_control
            from qualified_31d.finite_ndu_hcsn_bridge_20261229 import finite_control
            from qualified_31d.residual_controller_20261229 import policy_residual
            from . import cases
            from .oracle import Oracle
            e.checkpoint()
            if any(name == "torch" or name.startswith("torch.") for name in sys.modules):
                raise RuntimeError("unexpected model runtime in numeric-only process")
            runtime = dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                           float64_bytes=np.dtype(np.float64).itemsize,
                           modules={m.__name__: module_binding(m) for m in
                                    (np, scipy, _zeros_py, _slsqp_py)})
            e.state["environment"].update(runtime)
            expected = {scalar_control: "source/scalar_control.py",
                        finite_control: "source/qualified_31d/finite_ndu_hcsn_bridge_20261229/finite_control.py",
                        policy_residual: "source/qualified_31d/residual_controller_20261229/policy_residual.py"}
            for module, name in expected.items():
                if Path(module.__file__).resolve() != (root/name).resolve():
                    raise RuntimeError("wrong candidate/upstream import origin")
            e.write_json("PLAN.json", dict(profiles=C.profiles(), limits=C.LIMITS,
                         tolerances=C.TOL, fixed_bisection_steps=C.BISECTION_STEPS,
                         fixed_root_tolerance=C.ROOT_TOLERANCE,
                         independent_starts=C.optimizer_starts(),
                         gradient_policy=C.interior_policy(), all_cases=80))
            oracle = Oracle(e)
            cases.threshold_cases(e, oracle)
            cases.seam_cases(e, oracle)
            known = cases.profile_cases(e, oracle)
            cases.grid_cases(e, oracle, known)
            e.check("all-fixed-cases-consumed", e.state["counts"]["cases"] == 80,
                    e.state["counts"]["cases"])
            e.state["complete"] = True
    except BaseException as error:
        e.error(error)
    finally:
        e.state["warnings"] = warning_records
        try:
            after = source_check(root, args.source_freeze_sha256, e.state["cleanup_errors"])
            e.state["source_checks"]["after"] = after
            if after != e.state["source_checks"].get("before"):
                raise RuntimeError("source identity changed across qualification")
        except BaseException as error:
            e.error(error)
    try:
        final = e.finish()
    except BaseException as error:
        e.error(error)
        print(json.dumps(dict(complete=False, first_error=e.state["first_error"],
                              cleanup_errors=e.state["cleanup_errors"],
                              existing_output_prefix=str(args.output_dir))), flush=True)
        return 1
    print(json.dumps(dict(complete=e.state["complete"], all_passed=e.state["all_passed"],
                          first_error=e.state["first_error"], result=final)), flush=True)
    return 0 if e.state["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
