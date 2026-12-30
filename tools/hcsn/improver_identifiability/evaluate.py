"""Validate identity shapes, then delegate unchanged factorial arithmetic."""

import argparse
from functools import lru_cache
import importlib.util
import json
import os
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parents[3]
ORIGINAL = ROOT / "research/cell_rsi_audit_20261228/improver_identifiability"
MAX_ID_BYTES = 256
ARMS = ("00", "01", "10", "11")


def identity(value, location):
    if type(value) is not str or not value or value != value.strip():
        raise ValueError(f"{location}: expected nonempty text without surrounding whitespace")
    if len(value.encode("utf-8")) > MAX_ID_BYTES:
        raise ValueError(f"{location}: identity exceeds {MAX_ID_BYTES} UTF-8 bytes")


def mapping(value, location):
    if type(value) is not dict:
        raise ValueError(f"{location}: expected an object")
    return value


def sequence(value, location):
    if type(value) is not list:
        raise ValueError(f"{location}: expected an array")
    return value


def validate_identities(request):
    request = mapping(request, "request")
    for name in ("evaluation_law_id", "training_budget_id"):
        identity(request.get(name), name)
    for name in ("parent_ids", "improver_ids"):
        values = sequence(request.get(name), name)
        if len(values) != 2:
            raise ValueError(f"{name}: expected exactly two identities")
        for index, value in enumerate(values):
            identity(value, f"{name}[{index}]")
    for index, value in enumerate(sequence(request.get("previously_used_final_batches"),
                                           "previously_used_final_batches")):
        identity(value, f"previously_used_final_batches[{index}]")
    for index, block in enumerate(sequence(request.get("blocks"), "blocks")):
        location = f"blocks[{index}]"
        block = mapping(block, location)
        for name in ("id", "evaluation_batch_id", "evaluation_law_id",
                     "training_budget_id", "training_data_id"):
            identity(block.get(name), f"{location}.{name}")
        arms = mapping(block.get("arms"), f"{location}.arms")
        if set(arms) != set(ARMS):
            raise ValueError(f"{location}.arms: expected all four crossed arms")
        for key in ARMS:
            arm = mapping(arms[key], f"{location}.arms.{key}")
            for name in ("parent_id", "improver_id", "training_data_id",
                         "child_frozen_id", "improvement_run_id"):
                identity(arm.get(name), f"{location}.arms.{key}.{name}")


@lru_cache(maxsize=1)
def consumer():
    spec = importlib.util.spec_from_file_location("hepta_frozen_factorial", ORIGINAL / "admission.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def evaluate(request):
    validate_identities(request)
    return consumer().evaluate_family(request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(json.loads(args.input.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError, ZeroDivisionError) as error:
        parser.error(str(error))
    payload = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=args.output.parent,
                                         prefix=f".{args.output.name}.", suffix=".tmp",
                                         delete=False) as stream:
            temporary = Path(stream.name)
            if stream.write(payload) != len(payload):
                raise OSError("Incomplete result write")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, args.output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
