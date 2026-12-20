"""Independent frozen numerical checks for the column-scaled exporter."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time
import traceback

Q = 4096
SOURCE_FILES = {
    "column_exporter.py",
    "check.py",
    "fixtures.py",
    "protocol.json",
    "QUALIFICATION_PLAN.md",
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run_fixture(spec, head, radii, rows, api, np, native, reference, output):
    started, cpu = time.perf_counter(), time.process_time()
    directory = output / spec["name"]
    directory.mkdir()
    before, arrays = head.digest, tuple(value.tobytes() for value in head.arrays)
    tick = time.perf_counter()
    created = api.export_head(head, radii)
    export_wall = time.perf_counter() - tick
    (directory / "model.bin").write_bytes(created.artifact)
    (directory / "manifest.json").write_bytes(created.manifest)
    tick = time.perf_counter()
    bundle = api.load_bundle(
        (directory / "model.bin").read_bytes(),
        (directory / "manifest.json").read_bytes(),
        expected_binding=created.binding_digest,
    )
    restore_wall = time.perf_counter() - tick
    require(bundle == created, "full export/load round trip")
    parsed = api.parse_export_artifact(bundle.artifact)
    require(
        [parsed.n, parsed.b] == spec["shape"] and len(rows) == spec["rows"],
        "fixed case",
    )
    a, bias, bounds = verify_math_descriptor(bundle, parsed, head, radii)
    maxima = {
        key: [F(0)] * parsed.b
        for key in ("rational_error", "blas_error", "native_blas_error")
    }
    calls_before = dict(native.calls)
    adapter_wall = pipeline_wall = comparison_wall = 0.0
    clip_positive = clip_negative = 0
    with (directory / "rows.jsonl").open("x") as log:
        for index, row in enumerate(rows):
            tick = time.perf_counter()
            adapted = bundle.adapt(row, expected_binding=bundle.binding_digest)
            adapter_wall += time.perf_counter() - tick
            tick = time.perf_counter()
            raw, bits, native_trace = native_row(native, reference, parsed, adapted)
            pipeline_wall += time.perf_counter() - tick
            clip_positive += sum(v > Q for v in native_trace["unclipped_hidden_q12"])
            clip_negative += sum(v < -Q for v in native_trace["unclipped_hidden_q12"])
            tick = time.perf_counter()
            x = tuple(F.from_float(value) for value in row)
            target = tuple(
                bias[k] + sum((x[i] * a[i][k] for i in range(parsed.n)), F(0))
                for k in range(parsed.b)
            )
            deployed = tuple(F(value, Q * Q) for value in raw)
            machine = head.predict(np.array([row], dtype=np.float64))[0]
            require(np.isfinite(machine).all(), "nonfinite observed BLAS result")
            machine_exact = tuple(F.from_float(float(value)) for value in machine)
            errors = tuple(abs(value - target[k]) for k, value in enumerate(deployed))
            clipped = tuple(
                abs(reference.clamp(value, 8) - reference.clamp(target[k], 8))
                for k, value in enumerate(deployed)
            )
            require(
                all(
                    errors[k] <= bounds[k] and clipped[k] <= min(bounds[k], 16)
                    for k in range(parsed.b)
                ),
                "end-to-end rational error bound",
            )
            observed = {
                "rational_error": errors,
                "blas_error": tuple(
                    abs(machine_exact[k] - target[k]) for k in range(parsed.b)
                ),
                "native_blas_error": tuple(
                    abs(deployed[k] - machine_exact[k]) for k in range(parsed.b)
                ),
            }
            for key, values in observed.items():
                maxima[key] = [max(old, new) for old, new in zip(maxima[key], values)]
            comparison_wall += time.perf_counter() - tick
            log.write(
                json.dumps(
                    {
                        "native_trace": native_trace,
                        "row": index,
                        "input_binary64_hex": adapted.input_binary64_hex,
                        "q12": adapted.q12,
                        "q24": adapted.q24,
                        "raw_logits": raw,
                        "bitset": bits,
                        "rational_reference": list(map(str, target)),
                        "blas_binary64_hex": [float(value).hex() for value in machine],
                        "rational_errors": list(map(str, errors)),
                        "same_clip_rational_errors": list(map(str, clipped)),
                    },
                    sort_keys=True,
                    allow_nan=False,
                )
                + "\n"
            )
    require(
        head.digest == before and tuple(v.tobytes() for v in head.arrays) == arrays,
        "source mutation",
    )
    calls = {phase: native.calls[phase] - calls_before[phase] for phase in native.calls}
    require(set(calls.values()) == {len(rows)}, "one real call per phase/row")
    result = {
        "case": spec["name"],
        "shape": spec["shape"],
        "rows": len(rows),
        "status": "PASS",
        "source_head_digest": before,
        "binding_digest": bundle.binding_digest,
        "artifact_sha256": sha(directory / "model.bin"),
        "artifact_bytes": len(bundle.artifact),
        "manifest_sha256": sha(directory / "manifest.json"),
        "rows_sha256": sha(directory / "rows.jsonl"),
        "E_per_output": list(map(str, bounds)),
        "observed_maxima": {
            key: list(map(str, values)) for key, values in maxima.items()
        },
        "native_calls": calls,
        "quantized_clip_crossings": {
            "positive": clip_positive,
            "negative": clip_negative,
        },
        "column_scales": json.loads(bundle.manifest)["column_scales"],
        "column_l1": json.loads(bundle.manifest)["column_l1"],
        "raw_owner_no_clip_sufficient": json.loads(bundle.manifest)[
            "raw_owner_no_clip_sufficient"
        ],
        "work_per_row": json.loads(bundle.manifest)["work"],
        "export_wall_seconds": export_wall,
        "restore_wall_seconds": restore_wall,
        "adapter_wall_seconds": adapter_wall,
        "host_native_pipeline_wall_seconds": pipeline_wall,
        "reference_comparison_wall_seconds": comparison_wall,
        "wall_seconds": time.perf_counter() - started,
        "process_cpu_seconds": time.process_time() - cpu,
        "machine_error_certified": False,
        "production_owner_clip_executed": False,
    }
    if spec["name"] == "clip_ties_mirror":
        require(clip_positive > 0 and clip_negative > 0, "both actual clip crossings")
    write(directory / "CASE_RESULT.json", result)
    return result


def native_row(native, reference, parsed, adapted):
    features = tuple((value + Q // 2) // Q for value in adapted.q24)
    require(features == adapted.q12, "Q24 conversion identity")
    require(
        struct.unpack("<" + "i" * parsed.n, adapted.q24_le_i32) == adapted.q24,
        "Q24 bytes",
    )
    sums = tuple(
        sum(features[i] * parsed.w[i * parsed.b + k] for i in range(parsed.n))
        for k in range(parsed.b)
    )
    state, kept = native.call(
        "dot",
        reference.shorts(parsed.w),
        bytes(8 * (parsed.b + 1)),
        reference.shorts(features),
    )
    require(kept == reference.shorts(features), "dot input mutation")
    require(
        reference.unpack(state) == tuple(reference.OFFSET + s for s in sums) + (0,),
        "actual dot",
    )
    rounded = tuple((value + Q // 2) // Q for value in sums)
    hidden = tuple(reference.clamp(value, Q) for value in rounded)
    state, workspace = native.call(
        "clip", reference.shorts(parsed.hidden_bias), state, b""
    )
    require(
        reference.unpack(state) == tuple(value & 65535 for value in hidden) + (Q,)
        and workspace == b"",
        "actual rounded/clipped hidden",
    )
    raw, after = native.call(
        "logits", reference.shorts(parsed.v + parsed.c), bytes(8 * parsed.b), state
    )
    logits = reference.unpack(raw, "q")
    expected = tuple(
        Q * parsed.c[k]
        + sum(hidden[j] * parsed.v[j * parsed.b + k] for j in range(parsed.b))
        for k in range(parsed.b)
    )
    bits = sum((value >= 0) << k for k, value in enumerate(expected))
    require(
        logits == expected
        and after[:-8] == state[:-8]
        and reference.unpack(after)[-1] == bits,
        "actual logits/bit order/hidden",
    )
    return (
        logits,
        bits,
        {
            "dot_sums": sums,
            "quantized_preactivation": [str(F(s, Q * Q)) for s in sums],
            "unclipped_hidden_q12": rounded,
            "hidden_q12": hidden,
            "unclipped_hidden_origin": "exact integer reference from verified native dot",
            "hidden_origin": "verified native clip output",
        },
    )


def verify_math_descriptor(bundle, parsed, head, radii):
    a = tuple(tuple(F.from_float(float(value)) for value in row) for row in head.first)
    bias = tuple(F.from_float(float(value)) for value in head.bias)
    radius = tuple(F.from_float(value) for value in radii)
    scaled = tuple(
        tuple(radius[i] * a[i][k] for k in range(parsed.b)) for i in range(parsed.n)
    )
    l1 = tuple(
        sum((abs(scaled[i][k]) for i in range(parsed.n)), F(0)) for k in range(parsed.b)
    )
    scales = []
    for value in l1:
        require(value <= 4, "oracle supported L1")
        scale = F(1, Q)
        while scale < value:
            scale *= 2
        scales.append(scale)
    expected_w = tuple(
        math.floor(Q * scaled[i][k] / scales[k] + F(1, 2))
        for i in range(parsed.n)
        for k in range(parsed.b)
    )
    expected_v = tuple(
        int(Q * scales[k]) if j == k else 0
        for j in range(parsed.b)
        for k in range(parsed.b)
    )
    expected_c = tuple(math.floor(Q * value + F(1, 2)) for value in bias)
    require(
        parsed.w == expected_w and parsed.v == expected_v and parsed.c == expected_c,
        "independent integer parameter oracle",
    )
    record = json.loads(bundle.manifest)
    pair = lambda value: F(int(value[0]), int(value[1]))
    require(
        tuple(map(pair, record["column_l1"])) == l1
        and list(map(pair, record["column_scales"])) == scales,
        "exact minimal scales",
    )
    bounds, guards = [], []
    for k, terms in enumerate(record["error_terms"]):
        expected = {
            "bias": abs(bias[k] - F(parsed.c[k], Q)),
            "weight_quantization_pre_scale": sum(
                (
                    abs(scaled[i][k] / scales[k] - F(parsed.w[i * parsed.b + k], Q))
                    for i in range(parsed.n)
                ),
                F(0),
            ),
            "input_rounding_pre_scale": sum(
                (
                    F(abs(parsed.w[i * parsed.b + k]), 2 * Q * Q)
                    for i in range(parsed.n)
                ),
                F(0),
            ),
            "hidden_rounding_pre_scale": F(1, 2 * Q),
        }
        expected["scaled_hidden_total"] = scales[k] * sum(
            (expected[key] for key in expected if key != "bias"), F(0)
        )
        expected["total"] = expected["bias"] + expected["scaled_hidden_total"]
        require(
            {key: pair(value) for key, value in terms.items()} == expected,
            "exact error decomposition",
        )
        bounds.append(expected["total"])
        guards.append(abs(bias[k]) + l1[k] + expected["total"] <= 8)
    require(
        len(bounds) == parsed.b and record["raw_owner_no_clip_sufficient"] == guards,
        "per-output bounds and raw compatibility sufficient conditions",
    )
    return a, bias, tuple(bounds)


def rejection_cases(api, LocalHead, np, native):
    records = []
    head = LocalHead(np.zeros((2, 2)), np.zeros(2))
    before = head.digest
    created = api.export_head(head, [1.0, 2.0])
    bundle = api.load_bundle(
        created.artifact, created.manifest, expected_binding=created.binding_digest
    )
    require(
        bundle.adapt([0.0, 0.0], expected_binding=bundle.binding_digest).q12 == (0, 0),
        "valid control",
    )

    def reject(label, action):
        calls = dict(native.calls)
        try:
            action()
        except (ValueError, TypeError) as error:
            require(native.calls == calls, "rejection invoked native")
            records.append(
                {"case": label, "error_type": type(error).__name__, "native_calls": 0}
            )
        else:
            raise AssertionError("invalid accepted: " + label)

    reject(
        "low_rank",
        lambda: api.export_head(
            LocalHead(np.ones((1, 1)), np.zeros(1), np.ones((1, 1))), [1.0]
        ),
    )
    reject(
        "n_over_limit",
        lambda: api.export_head(
            LocalHead(np.zeros((513, 1)), np.zeros(1)), [1.0] * 513
        ),
    )
    reject(
        "b_over_limit",
        lambda: api.export_head(LocalHead(np.zeros((1, 33)), np.zeros(33)), [1.0]),
    )
    for value in (math.nextafter(4.0, math.inf), math.nextafter(-4.0, -math.inf)):
        reject(
            "unsupported_L1_" + value.hex(),
            lambda value=value: api.export_head(
                LocalHead(np.array([[value]]), np.zeros(1)), [1.0]
            ),
        )
    reject(
        "exact_L1_above_four_float_sum_rounds_down",
        lambda: api.export_head(
            LocalHead(np.array([[2.0], [math.nextafter(2.0, math.inf)]]), np.zeros(1)),
            [1.0, 1.0],
        ),
    )
    for label, values in [
        ("zero_radius", [0.0, 2.0]),
        ("negative_radius", [-1.0, 2.0]),
        ("nan_radius", [math.nan, 2.0]),
        ("infinite_radius", [math.inf, 2.0]),
        ("radii_shape", [1.0]),
        ("radii_float32", np.ones(2, dtype=np.float32)),
    ]:
        reject(label, lambda values=values: api.export_head(head, values))
    for value in (32767.5 / Q, -32768.75 / Q):
        reject(
            "bias_overflow_" + value.hex(),
            lambda value=value: api.export_head(
                LocalHead(np.zeros((1, 1)), np.array([value])), [1.0]
            ),
        )
    for label, values in [
        ("input_above", [math.nextafter(1.0, math.inf), 0.0]),
        ("input_below", [math.nextafter(-1.0, -math.inf), 0.0]),
        ("input_nan", [0.0, math.nan]),
        ("input_infinite", [0.0, math.inf]),
        ("input_length", [0.0]),
        ("input_matrix", np.zeros((1, 2))),
        ("input_float32", np.zeros(2, dtype=np.float32)),
        ("input_implicit_int", [0, 0.0]),
    ]:
        reject(
            label,
            lambda values=values: bundle.adapt(
                values, expected_binding=bundle.binding_digest
            ),
        )
    reject(
        "adapter_wrong_binding",
        lambda: bundle.adapt([0.0, 0.0], expected_binding="0" * 64),
    )
    reject(
        "load_wrong_binding",
        lambda: api.load_bundle(
            bundle.artifact, bundle.manifest, expected_binding="0" * 64
        ),
    )
    for label, raw in [
        ("artifact_short", bundle.artifact[:-1]),
        ("artifact_extra", bundle.artifact + b"\0"),
    ]:
        reject(label, lambda raw=raw: api.parse_export_artifact(raw))
    for label, offset, kind, value in [
        ("bad_version", 8, "H", 2),
        ("h_not_b", 12, "H", 1),
        ("bad_Q", 16, "I", Q - 1),
        ("W_over_Q", 24, "h", Q + 1),
        ("B_nonzero", 32, "h", 1),
        ("V_zero", 36, "h", 0),
        ("V_nondyadic", 36, "h", 3),
        ("V_over_max", 36, "h", 16385),
        ("V_off_diagonal", 38, "h", 1),
    ]:
        changed = bytearray(bundle.artifact)
        struct.pack_into("<" + kind, changed, offset, value)
        reject(label, lambda raw=bytes(changed): api.parse_export_artifact(raw))
    for label, mutate in [
        ("understated_error", lambda r: r["error_terms"][0].update(total=["0", "1"])),
        ("false_source", lambda r: r.update(source_head_digest="0" * 64)),
        ("wrong_scale", lambda r: r["column_scales"].__setitem__(0, ["2", "1"])),
        ("other_adapter", lambda r: r["adapter"].update(profile="unreviewed")),
    ]:
        record = json.loads(bundle.manifest)
        mutate(record)
        manifest = api.base.canonical(record)
        reject(
            label,
            lambda manifest=manifest: api.load_bundle(
                bundle.artifact, manifest, expected_binding=api.base.sha(manifest)
            ),
        )
    other = api.export_head(head, [2.0, 2.0])
    require(
        other.artifact == bundle.artifact
        and other.binding_digest != bundle.binding_digest,
        "radii binding",
    )
    reject(
        "same_artifact_other_radii_binding",
        lambda: api.load_bundle(
            other.artifact, other.manifest, expected_binding=bundle.binding_digest
        ),
    )
    require(head.digest == before, "source mutated by negative controls")
    return records


def verify_freeze(args):
    source = Path(__file__).resolve().parent
    frozen = json.loads(args.freeze.read_bytes())
    require(frozen["schema"] == "hepta.affine-column.freeze.v1", "freeze schema")
    require(set(frozen["files"]) == SOURCE_FILES, "complete frozen source inventory")
    for name, expected in frozen["files"].items():
        require(sha(source / name) == expected, "frozen source: " + name)
    protocol = json.loads((source / "protocol.json").read_bytes())
    require(set(protocol["source_files"]) == SOURCE_FILES, "protocol source inventory")
    require(frozen["inputs"] == protocol["input_sha256"], "fixed inputs")
    require(
        frozen["identity_dependencies"] == protocol["identity_dependencies_sha256"],
        "fixed identity dependencies",
    )
    for name, expected in frozen["inputs"].items():
        require(
            Path(name).name == name and sha(args.inputs / name) == expected,
            "input: " + name,
        )
    for name, expected in frozen["identity_dependencies"].items():
        require(
            Path(name).name == name and sha(args.identity_source / name) == expected,
            "identity dependency: " + name,
        )
    for name, expected in protocol["repository_dependencies_sha256"].items():
        require(
            sha(args.repository / name) == expected, "repository dependency: " + name
        )
    return frozen, protocol


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verify_native_pins(reference, args):
    for phase, (source_sha, library_sha) in reference.PINS.items():
        name = "memory_cell_q12_" + phase
        require(
            sha(args.native_sources / "hia" / (name + ".hepta")) == source_sha,
            "native source",
        )
        require(
            sha(args.libraries / ("libcodex_hia_" + name + ".so")) == library_sha,
            "native library",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "inputs",
        "identity-source",
        "native-sources",
        "libraries",
        "freeze",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    for protected in (
        source,
        args.inputs.resolve(),
        args.identity_source.resolve(),
        args.repository.resolve(),
    ):
        require(
            args.output.resolve() != protected
            and protected not in args.output.resolve().parents,
            "output outside immutable inputs and source",
        )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    report = {
        "schema": "hepta.affine-column-qualification.result.v1",
        "status": "FAIL",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "cases": [],
        "rejections": [],
        "training_executed": False,
        "confirmation_labels_read": False,
        "production_manifest_integrated": False,
        "ordinary_owner_or_issuer_changed": False,
        "new_native_build": False,
        "machine_blas_error_certified": False,
        "identity_artifact_constructed": False,
    }
    native = None
    try:
        frozen, protocol = verify_freeze(args)
        require(
            platform.system() == "Linux" and platform.machine() == "x86_64",
            "native target",
        )
        for key, value in protocol["process_environment"].items():
            require(
                os.environ.get(key) == value,
                "set process environment before launch: " + key,
            )
        limits = protocol["limits"]
        resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"],) * 2)
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (limits["core_bytes"],) * 2)
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(args.repository / "scripts"))
        import numpy as np
        from hepta_cells.semantic import LocalHead

        helpers = load_module(
            "affine_identity_helpers", args.identity_source / "exporter.py"
        )
        api = load_module("affine_column_exporter", source / "column_exporter.py")
        fixtures = load_module("affine_column_fixtures", source / "fixtures.py")
        reference = load_module(
            "affine_column_native_reference",
            args.repository
            / "research/seven_cell_audit_20261219/hia_gate_numeric_check.py",
        )
        verify_native_pins(reference, args)
        require(
            helpers.LIBRARIES
            == {key: value[1] for key, value in reference.PINS.items()},
            "native profile",
        )
        native = reference.Native(args.native_sources, args.libraries)
        report.update(
            python=sys.version,
            numpy=np.__version__,
            platform=platform.platform(),
            process_environment=protocol["process_environment"],
            freeze_sha256=sha(args.freeze),
            frozen_files=frozen["files"],
            input_sha256=frozen["inputs"],
            identity_dependencies_sha256=frozen["identity_dependencies"],
            repository_dependencies_sha256=protocol["repository_dependencies_sha256"],
            native_source_and_library_pins=reference.PINS,
        )
        for planned, actual in zip(
            protocol["fixtures"],
            fixtures.cases(LocalHead, np, args.inputs, require),
            strict=True,
        ):
            name, head, radii, rows = actual
            require(planned["name"] == name, "fixed fixture identity/order")
            print(json.dumps({"case_started": name, "rows": len(rows)}), flush=True)
            report["cases"].append(
                run_fixture(
                    planned, head, radii, rows, api, np, native, reference, args.output
                )
            )
        report["rejections"] = rejection_cases(api, LocalHead, np, native)
        require(
            len(report["rejections"])
            == protocol["planned_rejections_without_native_calls"],
            "complete negative controls",
        )
        require(
            sum(row["rows"] for row in report["cases"])
            == protocol["planned_input_rows"],
            "complete inputs",
        )
        require(
            native.calls
            == {
                phase: protocol["planned_native_calls_per_phase"]
                for phase in reference.PINS
            }
            and sum(native.calls.values()) == protocol["planned_total_native_calls"],
            "complete native calls",
        )
        require(
            verify_freeze(args) == (frozen, protocol),
            "post-run source/input/dependency drift",
        )
        verify_native_pins(reference, args)
        report["dense_terms_without_bias"] = {
            side: sum(row["rows"] * row["work_per_row"][key] for row in report["cases"])
            for side, key in (
                ("source", "source_dense_terms_without_bias"),
                ("native", "native_dense_terms_without_bias"),
            )
        }
        report.update(
            status="PASS", source_drift=False, raw_native_operators_executed=True
        )
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        report.update(
            native_calls={} if native is None else native.calls,
            finished_utc=datetime.now(timezone.utc).isoformat(),
            wall_seconds=time.perf_counter() - started,
            process_cpu_seconds=time.process_time() - cpu,
        )
        write(args.output / "RESULT.json", report)
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "cases": len(report["cases"]),
                    "native_calls": report["native_calls"],
                    "wall_seconds": report["wall_seconds"],
                },
                sort_keys=True,
            ),
            flush=True,
        )
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
