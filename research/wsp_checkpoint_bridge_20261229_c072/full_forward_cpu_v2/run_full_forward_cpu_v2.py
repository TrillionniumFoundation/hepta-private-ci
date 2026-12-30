"""Verify every local source before the fixed three-row CPU experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types


def load_verified_helpers(args):
    raw = args.protocol.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("PROTOCOL_SHA")
    protocol = json.loads(raw)
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != protocol["source_sha256"]:
        raise ValueError("ENTRY_SOURCE_SHA")
    names = ("forward_support", "forward_reporting", "forward_engine")
    if set(protocol["helper_source_sha256"]) != {name+".py" for name in names}:
        raise ValueError("EXACT_HELPER_SOURCE_SET")
    sources = {}
    for name in names:
        path = Path(__file__).parent/(name+".py")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise ValueError("REGULAR_BOUNDED_HELPER_SOURCE")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != protocol["helper_source_sha256"][name+".py"]:
            raise ValueError("HELPER_SOURCE_SHA")
        sources[name] = (path, data)
    modules = {}
    for name in names:
        path, data = sources[name]
        module = types.ModuleType(name)
        module.__file__ = str(path)
        sys.modules[name] = module
        exec(compile(data, str(path), "exec"), module.__dict__)
        modules[name] = module
    return modules


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("payload", "base", "protocol", "lock", "probe", "prior-native-result", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    tracker = {"output_created": False, "counts": {"encoder": 0, "original_full_child": 0,
                                                 "cached_downstream": 0, "PRICE": 0, "ACT": 0}}
    try:
        modules = load_verified_helpers(args)
        modules["forward_engine"].run(args, tracker)
    except Exception as exc:
        failure = {"schema": "hepta.laya.fixed-three-full-CPU-forward.failure.v2",
                   "status": "FAILED_FIXED_PROTOCOL_RETAINED_NO_AUTOMATIC_RETRY",
                   "error_type": type(exc).__name__, "error_code": str(exc),
                   "forward_counts": tracker["counts"], "new_fitting_steps": 0,
                   "production_writes": 0, "NDU_or_financial_return_evaluated": False}
        if tracker["output_created"] and not (args.output/"RESULT.public.json").exists():
            modules["forward_support"].write_json(args.output/"RESULT.public.json", failure)
        print(json.dumps(failure, sort_keys=True))
        raise
