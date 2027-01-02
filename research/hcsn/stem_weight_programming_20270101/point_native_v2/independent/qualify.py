"""First-run point qualification against an independent stored-word oracle."""
import argparse
import ctypes
import hashlib
import importlib
import json
import math
from pathlib import Path
import shutil
import struct
import sys
import time
import traceback
from unittest.mock import patch

from rational_reference import bounds_panel, controls, expected, head_bytes


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def write(path, value):
    with path.open("x") as out:
        json.dump(value, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def refusal(call, reason):
    try:
        call()
    except (ValueError, OSError):
        return
    raise ValueError("required refusal absent: " + reason)


def raw_cases(entry, protocol, emit, totals):
    cases = protocol["raw_abi_checks"]
    for index, case in enumerate(cases):
        payload = bytearray(struct.pack("<Q15d", 2, 0, 1, 0, 0, 0, 0, 0, 0,
                                        2, 0, 0, 0, 0, 0, 0))
        source_length, output_length, work_length = 128, 8, 2176
        kind = case["kind"]
        if kind == "source_length":
            source_length = case["length"]
        elif kind == "output_length":
            output_length = case["length"]
        elif kind == "workspace_length":
            work_length = case["length"]
        elif kind == "opcode":
            struct.pack_into("<Q", payload, 0, case["opcode"])
        elif kind in ("nonfinite_weight", "nonfinite_feature"):
            struct.pack_into("<Q", payload, 16 if kind.endswith("weight") else 72,
                             int(case["word_bits"], 16))
        elif kind == "success_extra_output_capacity":
            output_length = case["output_length"]
        else:
            raise ValueError("unknown frozen raw case")
        source = ctypes.create_string_buffer(bytes(payload), 256)
        output = ctypes.create_string_buffer(b"\xa5"*16, 16)
        work = ctypes.create_string_buffer(2176)
        before = source.raw
        status = int(entry(source, source_length, output, output_length, work, work_length))
        totals["raw_abi_calls"] += 1
        emit(dict(layer="raw_abi", index=index, case=case, status=status, output=output.raw.hex()))
        need(status == case["expected_return_u64"], "complete u64 ABI/Core return differs")
        need(source.raw == before, "generic kernel changed source bytes")
        expected_output = (struct.pack("<d", 2.0)+b"\xa5"*8 if status == 8 else b"\xa5"*16)
        need(output.raw == expected_output, "generic kernel changed a refused output or extra capacity")
    return len(cases)


def run(args, output, emit, totals):
    runtime = Path(args.runtime).resolve(strict=True)
    sys.path.insert(0, str(runtime))
    policy = importlib.import_module("tools.hcsn.program_cell_20261231.object_tasks.policy")
    native = importlib.import_module("tools.hcsn.program_cell_20261231.object_tasks.hia_point")
    need(Path(policy.__file__).resolve().is_relative_to(runtime), "Model escaped source checkout")
    need(Path(native.__file__).resolve().is_relative_to(runtime), "point adapter escaped source checkout")
    protocol = json.loads(Path(args.protocol).read_bytes())
    admission_raw = Path(args.admission).read_bytes()
    admission = json.loads(admission_raw)
    keys = dict(expected_build_sha256=admission["build_sha256"],
                expected_artifact_sha256=admission["artifact_sha256"])
    build = Path(args.build).resolve(strict=True)
    parent_raw, child_raw = Path(args.parent).read_bytes(), Path(args.child).read_bytes()
    need(sha(parent_raw) == "7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d", "fixed parent identity")
    need(sha(child_raw) == "5da40d819cb8bbd9f6c68818f4b673bee73263fa3aa98710aef2ae0c0a9daf1c", "fixed child identity")
    parent, child = policy.Model.loads(parent_raw), policy.Model.loads(child_raw)
    checks = controls()
    boxes = bounds_panel(protocol)
    heads = [head_bytes(*pair) for pair in protocol["head_fraction_numerators_xy"]]
    variant = bytearray(heads[protocol["signed_zero_variant"]["base_head_index"]])
    for i in protocol["signed_zero_variant"]["set_negative_zero_word_indices"]:
        struct.pack_into("<I", variant, i*4, 0x80000000)
    heads.append(bytes(variant))
    need(heads[0] == parent.point_bytes == child.point_bytes, "actual published point head differs")
    need(len(heads)*len(boxes) == protocol["valid_cases_total"], "frozen case count differs")
    first = None
    for head_index, raw in enumerate(heads):
        model = policy.Model(parent.program, raw)
        model_raw = model.dumps()
        instance = native.NativePointHead(build, model, **keys)
        if first is None:
            first = instance
        need(instance.calls == 0, "cold binding already executed native arithmetic")
        for index, bounds in enumerate(boxes):
            wanted = expected(raw, bounds)
            old = model.point(bounds)
            before = instance.calls
            try:
                point = instance.point(model, bounds)
            except BaseException as error:
                emit(dict(layer="point_failure", head=head_index, index=index, bounds=bounds,
                          ffi_calls=instance.calls-before, error=repr(error)))
                raise
            finally:
                totals["adapter_ffi_calls"] += instance.calls-before
            bits = [struct.pack("<d", x).hex() for x in point]
            old_bits = [struct.pack("<d", x).hex() for x in old]
            floors = [math.floor(x) for x in point]
            emit(dict(layer="point", head=head_index, index=index, bounds=bounds,
                      model_id=model.identity, point_bytes_sha256=sha(raw), expected=wanted,
                      actual_binary64_le=bits, old_binary64_le=old_bits, actual_floor=floors))
            need(bits == old_bits == wanted["binary64_le"], "continuous point word mismatch")
            need(floors == wanted["floor"], "mathematical floor mismatch")
            need(instance.calls-before == 2, "valid point must use exactly two native folds")
            totals["valid_points"] += 1
        for bounds in protocol["invalid_bounds_adapter"]:
            before = instance.calls
            refusal(lambda b=tuple(bounds): instance.point(model, b), "geometry")
            need(instance.calls == before, "invalid geometry reached FFI")
            totals["invalid_geometry"] += 1
        for bounds in protocol["typed_adapter_refusals"]:
            before = instance.calls
            refusal(lambda b=tuple(bounds): instance.point(model, b), "Python bounds type")
            need(instance.calls == before, "invalid Python bounds reached FFI")
            totals["invalid_python_types"] += 1
        for wrong in (child, policy.Model(parent.program, heads[(head_index+1) % len(heads)])):
            before = instance.calls
            refusal(lambda m=wrong: instance.point(m, boxes[0]), "complete Model binding")
            need(instance.calls == before, "wrong Model reached FFI")
            totals["wrong_model_refusals"] += 1
        need(model.dumps() == model_raw, "head/model mutated during qualification")
    raw_cases(first.entry, protocol, emit, totals)
    for name in ("expected_build_sha256", "expected_artifact_sha256"):
        changed = dict(keys)
        changed[name] = ("1" if keys[name][0] == "0" else "0") + keys[name][1:]
        with patch.object(native, "_image", side_effect=AssertionError("rejected metadata reached loader")):
            refusal(lambda kw=changed: native.NativePointHead(build, parent, **kw), name)
        totals["loader_refusals"] += 1
    for name in ("build.json", "binary64_affine.so", "binary64_affine.hepta", "checked_core.json"):
        changed_dir = output / ("tampered_" + name.replace(".", "_"))
        shutil.copytree(build, changed_dir)
        target = changed_dir/name
        raw = bytearray(target.read_bytes())
        raw[len(raw)//2] ^= 1
        target.write_bytes(raw)
        with patch.object(native, "_image", side_effect=AssertionError("tampered files reached loader")):
            refusal(lambda path=changed_dir: native.NativePointHead(path, parent, **keys), name)
        totals["loader_refusals"] += 1
    need(sha(Path(args.admission).read_bytes()) == sha(admission_raw), "external admission changed")
    need(totals["adapter_ffi_calls"] == protocol["point_ffi_calls_for_valid_matrix"], "FFI accounting")
    return dict(totals=totals, controls=checks, model_heads=len(heads), bounds_per_head=len(boxes),
                numpy_version=importlib.import_module("numpy").__version__,
                native_recipe=first.receipt["recipe"], build_admission_sha256=sha(admission_raw),
                generic_kernel_enforces_geometry=False, native_floor_implemented=False,
                application_calls=0, gradient_steps=0, production_adoptions=0)


def main():
    parser = argparse.ArgumentParser()
    for name in ("runtime", "build", "admission", "protocol", "parent", "child", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = dict(schema="hepta.object-point.independent-result.v2", status="running")
    totals = dict(valid_points=0, adapter_ffi_calls=0, invalid_geometry=0,
                  invalid_python_types=0, wrong_model_refusals=0, raw_abi_calls=0, loader_refusals=0)
    with (output/"TRACE.jsonl").open("x") as stream:
        def emit(value):
            stream.write(json.dumps(value, sort_keys=True, allow_nan=False)+"\n")
            stream.flush()
        try:
            report.update(run(args, output, emit, totals), status="passed")
        except BaseException as error:
            report.update(status="failed", error_type=type(error).__name__, error=str(error),
                          traceback=traceback.format_exc())
    report.update(totals=totals, elapsed_seconds=time.perf_counter()-started,
                  trace_sha256=sha((output/"TRACE.jsonl").read_bytes()), python=sys.version)
    write(output/"RESULT.json", report)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
