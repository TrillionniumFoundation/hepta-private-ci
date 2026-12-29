#!/usr/bin/env python3
"""Private retrospective wiring readback with an explicit frozen caller contract."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import sys
import argparse

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/cell_learning"))
import native_pair_utility as adapter
from sequential_utility import Contract, CostAxis, Refusal


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise Refusal("duplicate JSON field")
        result[key] = value
    return result


def _load(path, expected):
    adapter._digest(expected)
    raw = adapter._read(path, 16 * 1024 * 1024)
    if sha256(raw).hexdigest() != expected:
        raise Refusal("independent configuration pin differs")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=lambda _: (_ for _ in ()).throw(
        Refusal("nonfinite JSON value refused")))


def _closed(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise Refusal("closed configuration fields differ")


def _fraction(value):
    return adapter._fraction(value)


def _contract(value):
    _closed(value, (field.name for field in fields(Contract)))
    if type(value["costs"]) is not list or type(value["stakes"]) is not list:
        raise Refusal("explicit cost and stake arrays required")
    costs = []
    for item in value["costs"]:
        _closed(item, (field.name for field in fields(CostAxis)))
        costs.append(CostAxis(item["name"], item["unit"], _fraction(item["maximum"]),
                              _fraction(item["utility_per_unit"])))
    fixed = dict(value, alpha=_fraction(value["alpha"]), minimum_gain=_fraction(value["minimum_gain"]),
                 costs=tuple(costs), stakes=tuple(_fraction(item) for item in value["stakes"]))
    contract = Contract(**fixed)
    adapter._check_contract(contract)
    return contract


def _reader(directory, value):
    _closed(value, adapter.SOURCE_NAMES)
    path = Path(directory)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise Refusal("unredirected reader directory required")
    pins = adapter.ReaderPins(tuple((name, value[name]) for name in adapter.SOURCE_NAMES))
    for name, pin in pins.files:
        adapter._digest(pin)
        if sha256(adapter._read(path/name, 2*1024*1024)).hexdigest() != pin:
            raise Refusal("reader source pin differs before import")
    names = ("dev_native_head_next_use_pair", "dev_native_head_evaluation", "dev_owned_evaluation")
    if any(name in sys.modules for name in names):
        raise Refusal("fresh owner reader import required")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(path))
    reader = importlib.import_module("dev_native_head_next_use_pair")
    adapter._check_reader(reader, pins)
    return reader, pins


def _json_value(value):
    if type(value) is Fraction:
        return dict(numerator=value.numerator, denominator=value.denominator)
    if type(value) is bytes:
        return value.decode("utf-8")
    if is_dataclass(value):
        return {field.name: _json_value(getattr(value, field.name)) for field in fields(value)}
    if type(value) in (tuple, list):
        return [_json_value(item) for item in value]
    if type(value) is dict:
        return {key: _json_value(item) for key, item in value.items()}
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("contract", "reader-pins", "bindings"):
        parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--reader-directory", type=Path, required=True)
    parser.add_argument("--private-output", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.private_output.absolute()
    if output.is_relative_to(ROOT) or output.parent.resolve(strict=True) != output.parent:
        raise Refusal("new private output outside source checkout required")
    metadata = dict(
        schema="hepta-native-pair-utility-wiring-observation-v1",
        scope="retrospective-deterministic-wiring-only",
        contract_sha256=args.contract_sha256, bindings_sha256=args.bindings_sha256,
        reader_pins_sha256=args.reader_pins_sha256,
        prospective_registration_verified=False, statistical_significance_established=False,
        complete_training_costs_verified=False, production_reward_authorized=False,
        net_usefulness_established=False, production_activation=False,
    )
    try:
        contract = _contract(_load(args.contract, args.contract_sha256))
        reader, pins = _reader(args.reader_directory, _load(args.reader_pins, args.reader_pins_sha256))
        values = _load(args.bindings, args.bindings_sha256)
        if type(values) is not list:
            raise Refusal("explicit ordered binding array required")
        bindings = []
        for value in values:
            _closed(value, (field.name for field in fields(adapter.ArchiveBinding)))
            bindings.append(adapter.ArchiveBinding(**value))
        result = adapter.read_prefix(contract, tuple(bindings), reader=reader, reader_pins=pins)
        metadata.update(status="COMPLETED_RETROSPECTIVE_WIRING", readback=_json_value(result))
        code = 0
    except (Refusal, OSError, ValueError, KeyError, TypeError) as error:
        metadata.update(status="REFUSED_COMPLETE_PREFIX", error_type=type(error).__name__, error_message=str(error))
        code = 2
    raw = adapter._canonical(metadata) + b"\n"
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(dict(schema=metadata["schema"], status=metadata["status"])))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
