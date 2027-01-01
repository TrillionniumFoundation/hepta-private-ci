"""Strict versioned entry over the unchanged Gamma v1 scientific sources.

Use python3 -I -B qualify_cli_v2.py in a fresh frozen-source directory.
--check-saved validates an exit contract, not scientific provenance.
"""
import sys

sys.dont_write_bytecode = True
if not sys.flags.isolated:
    print("requires Python isolated mode: python3 -I -B qualify_cli_v2.py",
          file=sys.stderr)
    raise SystemExit(2)

import argparse
import hashlib
import json
from pathlib import Path
from types import ModuleType

FROZEN_MANIFEST_SHA256 = "d14f01b44c3638e0d2a79345469ee07b298d46a409d3c9c776733f438e63f4ee"
SOURCE_NAMES = frozenset(("PROTOCOL_V1.md", "THEORY_ZH.md", "model.py",
                          "oracles.py", "qualify.py", "weights_source.json"))
GATES = frozenset((
    "fraction_enclosures", "cumulative_monotone", "forecast_immutable",
    "integral_agreement", "main_width", "interval_validity",
    "input_boundaries", "truncation_budget_at_complete_width_limit",
    "retained_f64_width_at_complete_width_limit",
))
OUTPUT_NAMES = ("records_v1.jsonl", "results_v1.json",
                "state_bounds_v1.npz", "failure_v1.json")
ROOT = Path(__file__).resolve().parent


class ContractError(ValueError):
    """Malformed, incomplete, inconsistent, or mismatched qualification input."""


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(value):
    raise ContractError("non-finite JSON constant: " + value)


def read_json(path, maximum):
    with Path(path).open("rb") as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise ContractError("JSON byte budget exceeded")
    return raw, json.loads(raw, object_pairs_hook=unique_object,
                           parse_constant=invalid_constant)


def verify_sources(root):
    raw, frozen = read_json(root / "freeze_manifest_v1.json", 4096)
    if hashlib.sha256(raw).hexdigest() != FROZEN_MANIFEST_SHA256:
        raise ContractError("original frozen manifest mismatch")
    files = frozen["files"]
    if set(files) != SOURCE_NAMES:
        raise ContractError("original source names differ")
    sources = {}
    for name in sorted(SOURCE_NAMES):
        with (root / name).open("rb") as stream:
            source = stream.read(32769)
        if len(source) > 32768 or hashlib.sha256(source).hexdigest() != files[name]:
            raise ContractError("original frozen source mismatch: " + name)
        sources[name] = source
    return sources


def result_status(result):
    if type(result) is not dict or result.get("schema") != "hepta.gamma-phase.qualification.v1":
        raise ContractError("qualification schema mismatch")
    gates = result.get("gates")
    if type(gates) is not dict or set(gates) != GATES:
        raise ContractError("exact nine gates required")
    if any(type(value) is not bool for value in gates.values()):
        raise ContractError("all gate values must be JSON booleans")
    aggregate = result.get("all_gates_pass")
    if type(aggregate) is not bool or aggregate != all(gates.values()):
        raise ContractError("aggregate gate missing, malformed, or inconsistent")
    failed = sorted(name for name, value in gates.items() if not value)
    return (1 if failed else 0), failed


def inspect_saved(path):
    raw, result = read_json(path, 1 << 20)
    code, failed = result_status(result)
    return code, {
        "schema": "hepta.gamma-phase.cli-status.v2",
        "accepted": code == 0,
        "failed_gates": failed,
        "result_bytes": len(raw),
        "result_sha256": hashlib.sha256(raw).hexdigest(),
    }

def execute_verified_driver(sources):
    # Execute the verified byte snapshots. Do not search cwd/PYTHONPATH or read
    # candidate .pyc files; -I also isolates the dependency import search path.
    if "model" in sys.modules or "oracles" in sys.modules:
        raise ContractError("candidate namespace already loaded")
    for name in ("model", "oracles"):
        module = ModuleType(name)
        module.__file__ = str(ROOT / (name + ".py"))
        sys.modules[name] = module
        exec(compile(sources[name + ".py"], module.__file__, "exec"), module.__dict__)
    namespace = {"__name__": "__main__", "__file__": str(ROOT / "qualify.py")}
    # The unchanged v1 handler saves full results or its original failure report.
    exec(compile(sources["qualify.py"], namespace["__file__"], "exec"), namespace)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-saved", type=Path,
                        help="Only inspect a saved result; never execute the driver.")
    args = parser.parse_args(argv)
    try:
        if args.check_saved is None:
            sources = verify_sources(ROOT)
            if any((ROOT / name).exists() for name in OUTPUT_NAMES):
                raise ContractError("refusing to replace original scientific output")
            execute_verified_driver(sources)
            result_path = ROOT / "results_v1.json"
        else:
            result_path = args.check_saved
        code, status = inspect_saved(result_path)
        status["candidate_namespace_loaded"] = any(name in sys.modules for name in ("model", "oracles"))
        status["original_driver_executed"] = args.check_saved is None
        status["scope"] = ("new_driver_exit_contract" if args.check_saved is None
                           else "saved_result_contract_only")
        print(json.dumps(status, sort_keys=True, allow_nan=False))
        return code
    except Exception as error:
        print(json.dumps({
            "schema": "hepta.gamma-phase.cli-status.v2",
            "accepted": False,
            "candidate_namespace_loaded": any(name in sys.modules for name in ("model", "oracles")),
            "error_type": type(error).__name__,
            "error": str(error)[:2048],
        }, sort_keys=True, allow_nan=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
