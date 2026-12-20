"""Frozen, label-free qualification of the identity direct-affine exporter."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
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
SOURCE_FILES = {"exporter.py", "check.py", "protocol.json", "PROOF_AND_PROTOCOL.md"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def verify_freeze(args):
    source = Path(__file__).resolve().parent
    frozen = json.loads(args.freeze.read_bytes())
    require(frozen["schema"] == "hepta.affine-export.freeze.v1", "freeze schema")
    require(set(frozen["files"]) == SOURCE_FILES, "complete source inventory")
    for name, expected in frozen["files"].items():
        require(sha(source / name) == expected, "frozen source: " + name)
    protocol = json.loads((source / "protocol.json").read_bytes())
    require(set(protocol["source_files"]) == SOURCE_FILES, "protocol source inventory")
    require(frozen["inputs"] == protocol["input_sha256"], "fixed input identities")
    for name, expected in frozen["inputs"].items():
        require(Path(name).name == name, "flat input name")
        require(sha(args.inputs / name) == expected, "frozen input: " + name)
    for name, expected in protocol["repository_dependencies_sha256"].items():
        require(
            sha(args.repository / name) == expected, "repository dependency: " + name
        )
    return frozen, protocol


def fixtures(LocalHead, np, inputs):
    def head(a, bias):
        return LocalHead(
            np.array(a, dtype=np.float64), np.array(bias, dtype=np.float64)
        )

    yield "zero", head([[0.0]], [0.0]), [1.0], [(-1.0,), (0.0,), (1.0,)]
    yield (
        "identity",
        head([[1.0, 0.0], [0.0, 1.0]], [0.0, 0.0]),
        [1.0, 1.0],
        list(itertools.product((-1.0, 0.0, 1.0), repeat=2)),
    )
    yield (
        "signed_parameter_ties",
        head(
            [
                [0.5 / Q, -0.5 / Q, 1.5 / Q, -1.5 / Q],
                [32767.0 / Q, -32768.0 / Q, -32768.5 / Q, 32767.25 / Q],
            ],
            [0.5 / Q, -0.5 / Q, 1.5 / Q, -1.5 / Q],
        ),
        [1.0, 1.0],
        [
            (-1.0, -1.0),
            (1.0, 1.0),
            (0.0, 0.0),
            (-0.5 / Q, 0.5 / Q),
            (1.5 / Q, -1.5 / Q),
        ],
    )
    yield (
        "mixed_radii",
        head(
            [[0.1, -0.2, 0.3], [0.7, 0.4, -0.5], [-0.25, 0.125, 0.0625]],
            [0.1, -0.1, 0.01],
        ),
        [0.5, 3.0, 2.0],
        [
            (0.0, 0.0, 0.0),
            (-0.5, -3.0, -2.0),
            (0.5, 3.0, 2.0),
            (0.25, 1.0, -1.0),
            (-0.125, -2.0, 0.5),
        ],
    )
    tiny = float.fromhex("0x0.0000000000001p-1022")
    yield (
        "subnormal_radius",
        head([[1.0, -1.0]], [tiny, -tiny]),
        [tiny],
        [(-tiny,), (0.0,), (tiny,)],
    )
    small = float.fromhex("0x1.0p-1022")
    large = float.fromhex("0x1.fffffffffffffp+1023")
    yield (
        "small_radius_large_coefficient",
        head([[large]], [0.0]),
        [small],
        [(-small,), (-small / 2,), (0.0,), (small / 2,), (small,)],
    )
    for block in range(4):
        start = -32768 + block * 16384
        coefficients = (
            np.arange(start, start + 16384, dtype=np.float64).reshape(512, 32) / Q
        )
        rows = [(-1.0,) * 512, (1.0,) * 512]
        rows += [
            tuple(1.0 if i % 2 else -1.0 for i in range(512)),
            tuple((i % 5 - 2) / (2 * Q) for i in range(512)),
        ]
        yield (
            f"all_i16_{block}",
            LocalHead(coefficients, np.zeros(32)),
            [1.0] * 512,
            rows,
        )
    with np.load(
        inputs / "initial-mem-2026121941-rho0.npz", allow_pickle=False
    ) as data:
        require(
            set(data.files) == {"first", "bias"}, "original direct checkpoint fields"
        )
        require(
            data["first"].shape == (11, 2)
            and data["bias"].shape == (2,)
            and data["first"].dtype == np.dtype("float64")
            and data["bias"].dtype == np.dtype("float64"),
            "original direct checkpoint shape/dtype",
        )
        original = LocalHead(data["first"], data["bias"])
    rows = list(itertools.product((-1.0, 1.0), repeat=11)) + [(0.0,) * 11]
    for axis in range(11):
        for value in (-1.0, -0.5, 0.5, 1.0):
            row = [0.0] * 11
            row[axis] = value
            rows.append(tuple(row))
    yield "original_postwarmup", original, [1.0] * 11, rows


def rational_parameters(head, radii):
    a = tuple(tuple(F.from_float(float(x)) for x in row) for row in head.first)
    bias = tuple(F.from_float(float(x)) for x in head.bias)
    return a, bias, tuple(F.from_float(x) for x in radii)


def native_row(native, reference, parsed, adapted):
    features = tuple((value + Q // 2) // Q for value in adapted.q24)
    require(features == adapted.q12, "Q24 reader arithmetic identity")
    require(
        struct.unpack("<" + "i" * parsed.n, adapted.q24_le_i32) == adapted.q24,
        "Q24 signed little-endian representation",
    )
    state, kept = native.call(
        "dot",
        reference.shorts(parsed.w),
        bytes(8 * (parsed.n + 1)),
        reference.shorts(features),
    )
    require(kept == reference.shorts(features), "native dot changed input")
    require(
        reference.unpack(state)
        == tuple(reference.OFFSET + Q * x for x in features) + (0,),
        "native identity dot",
    )
    state, workspace = native.call(
        "clip", reference.shorts(parsed.hidden_bias), state, b""
    )
    require(
        reference.unpack(state) == tuple(x & 65535 for x in features) + (Q,)
        and workspace == b"",
        "native H=F",
    )
    raw, after = native.call(
        "logits",
        reference.shorts(parsed.v + parsed.c),
        bytes(8 * parsed.b),
        state,
    )
    logits = reference.unpack(raw, "q")
    expected = tuple(
        Q * parsed.c[k]
        + sum(features[i] * parsed.v[i * parsed.b + k] for i in range(parsed.n))
        for k in range(parsed.b)
    )
    bits = sum((value >= 0) << k for k, value in enumerate(expected))
    require(
        logits == expected
        and after[:-8] == state[:-8]
        and reference.unpack(after)[-1] == bits,
        "native raw logits/hidden/bit order",
    )
    return logits, bits


def verify_math_descriptor(bundle, parsed, head, radii):
    a, bias, radius = rational_parameters(head, radii)
    expected_v = tuple(
        math.floor(Q * radius[i] * a[i][k] + F(1, 2))
        for i in range(parsed.n)
        for k in range(parsed.b)
    )
    expected_c = tuple(math.floor(Q * value + F(1, 2)) for value in bias)
    require(
        parsed.v == expected_v and parsed.c == expected_c, "quantized parameter oracle"
    )
    record = json.loads(bundle.manifest)
    bounds = []
    for k, terms in enumerate(record["error_terms"]):
        expected = {
            "bias": abs(bias[k] - F(parsed.c[k], Q)),
            "coefficient_l1": sum(
                (
                    abs(radius[i] * a[i][k] - F(parsed.v[i * parsed.b + k], Q))
                    for i in range(parsed.n)
                ),
                F(0),
            ),
            "input_rounding": sum(
                (
                    F(abs(parsed.v[i * parsed.b + k]), 2 * Q * Q)
                    for i in range(parsed.n)
                ),
                F(0),
            ),
        }
        expected["total"] = sum(expected.values(), F(0))
        actual = {key: F(int(value[0]), int(value[1])) for key, value in terms.items()}
        require(actual == expected, "independent exact error decomposition")
        bounds.append(expected["total"])
    require(len(bounds) == parsed.b, "per-output error coverage")
    return a, bias, tuple(bounds)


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
    if spec["name"].startswith("all_i16_"):
        start = -32768 + int(spec["name"][-1]) * 16384
        require(
            parsed.v == tuple(range(start, start + 16384)), "complete int16 sequence"
        )
    maxima = {
        key: [F(0)] * parsed.b
        for key in ("rational_error", "blas_error", "native_blas_error")
    }
    calls_before = dict(native.calls)
    adapter_wall = pipeline_wall = comparison_wall = 0.0
    with (directory / "rows.jsonl").open("x") as log:
        for index, row in enumerate(rows):
            tick = time.perf_counter()
            adapted = bundle.adapt(row, expected_binding=bundle.binding_digest)
            adapter_wall += time.perf_counter() - tick
            tick = time.perf_counter()
            raw, bits = native_row(native, reference, parsed, adapted)
            pipeline_wall += time.perf_counter() - tick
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
    write(directory / "CASE_RESULT.json", result)
    return result


def rejection_cases(api, LocalHead, np, native):
    records = []
    head = LocalHead(np.zeros((1, 1)), np.zeros(1))
    before = head.digest
    original = api.export_head(head, [1.0])
    bundle = api.load_bundle(
        original.artifact,
        original.manifest,
        expected_binding=original.binding_digest,
    )
    require(
        bundle.adapt([0.0], expected_binding=bundle.binding_digest).q12 == (0,),
        "valid rejection control",
    )

    def reject(label, action):
        calls = dict(native.calls)
        try:
            action()
        except (ValueError, TypeError) as error:
            require(native.calls == calls, "rejection invoked native: " + label)
            records.append(
                {"case": label, "error_type": type(error).__name__, "native_calls": 0}
            )
        else:
            raise AssertionError("invalid input accepted: " + label)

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
    for label, values in [
        ("zero_radius", [0.0]),
        ("negative_radius", [-1.0]),
        ("nan_radius", [math.nan]),
        ("infinite_radius", [math.inf]),
        ("radius_shape", [1.0, 1.0]),
        ("radius_float32", np.array([1.0], dtype=np.float32)),
    ]:
        reject(label, lambda values=values: api.export_head(head, values))
    for label, value in [("positive", 32767.5 / Q), ("negative", -32768.75 / Q)]:
        reject(
            "coefficient_" + label,
            lambda value=value: api.export_head(
                LocalHead(np.array([[value]]), np.zeros(1)), [1.0]
            ),
        )
        reject(
            "bias_" + label,
            lambda value=value: api.export_head(
                LocalHead(np.zeros((1, 1)), np.array([value])), [1.0]
            ),
        )
    reject(
        "large_coefficient",
        lambda: api.export_head(
            LocalHead(np.array([[sys.float_info.max]]), np.zeros(1)), [1.0]
        ),
    )
    for label, values in [
        ("input_above", [math.nextafter(1.0, math.inf)]),
        ("input_below", [math.nextafter(-1.0, -math.inf)]),
        ("input_nan", [math.nan]),
        ("input_infinite", [math.inf]),
        ("input_length", [0.0, 0.0]),
        ("input_matrix", np.zeros((1, 1))),
        ("input_float32", np.zeros(1, dtype=np.float32)),
        ("input_implicit_int", [0]),
    ]:
        reject(
            label,
            lambda values=values: bundle.adapt(
                values, expected_binding=bundle.binding_digest
            ),
        )
    reject(
        "adapter_wrong_binding", lambda: bundle.adapt([0.0], expected_binding="0" * 64)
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
        ("artifact_magic", b"X" + bundle.artifact[1:]),
        (
            "artifact_not_identity",
            bundle.artifact[:24] + b"\0\0" + bundle.artifact[26:],
        ),
    ]:
        reject(label, lambda raw=raw: api.parse_export_artifact(raw))
    changed = bytearray(bundle.artifact)
    changed[-2:] = struct.pack("<h", 1)
    reject(
        "artifact_bias_changed",
        lambda: api.load_bundle(
            bytes(changed), bundle.manifest, expected_binding=bundle.binding_digest
        ),
    )
    for label, mutate in [
        (
            "underived_error",
            lambda record: record["error_terms"][0].update(total=["1", "1"]),
        ),
        (
            "false_source_identity",
            lambda record: record.update(source_head_digest="0" * 64),
        ),
        (
            "other_adapter",
            lambda record: record["adapter"].update(profile="unreviewed"),
        ),
    ]:
        record = json.loads(bundle.manifest)
        mutate(record)
        manifest = api.canonical(record)
        reject(
            label,
            lambda manifest=manifest: api.load_bundle(
                bundle.artifact, manifest, expected_binding=api.sha(manifest)
            ),
        )
    other = api.export_head(head, [2.0])
    require(
        other.artifact == bundle.artifact
        and other.binding_digest != bundle.binding_digest,
        "radii are bound even when artifact bytes are unchanged",
    )
    reject(
        "same_artifact_other_radii_binding",
        lambda: api.load_bundle(
            other.artifact, other.manifest, expected_binding=bundle.binding_digest
        ),
    )
    require(head.digest == before, "rejection checks mutated source")
    return records


def verify_native_pins(reference, args):
    for phase, (source_sha, library_sha) in reference.PINS.items():
        name = "memory_cell_q12_" + phase
        require(
            sha(args.native_sources / "hia" / (name + ".hepta")) == source_sha,
            "native source drift",
        )
        require(
            sha(args.libraries / ("libcodex_hia_" + name + ".so")) == library_sha,
            "native library drift",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "inputs",
        "native-sources",
        "libraries",
        "freeze",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    for protected in (source, args.inputs.resolve(), args.repository.resolve()):
        require(
            args.output.resolve() != protected
            and protected not in args.output.resolve().parents,
            "qualification output must be outside immutable inputs/source/repository",
        )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    report = {
        "schema": "hepta.affine-export-qualification.result.v1",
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
        import exporter as api
        from hepta_cells.semantic import LocalHead

        checker = (
            args.repository
            / "research/seven_cell_audit_20261219/hia_gate_numeric_check.py"
        )
        spec = importlib.util.spec_from_file_location(
            "affine_native_reference", checker
        )
        reference = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reference)
        verify_native_pins(reference, args)
        require(
            api.LIBRARIES == {key: value[1] for key, value in reference.PINS.items()},
            "adapter native pins",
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
            repository_dependencies_sha256=protocol["repository_dependencies_sha256"],
            native_source_and_library_pins=reference.PINS,
        )
        for planned, actual in zip(
            protocol["fixtures"], fixtures(LocalHead, np, args.inputs), strict=True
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
            sum(row["rows"] for row in report["cases"])
            == protocol["planned_input_rows"],
            "complete fixed inputs",
        )
        require(
            native.calls
            == {
                phase: protocol["planned_native_calls_per_phase"]
                for phase in reference.PINS
            }
            and sum(native.calls.values()) == protocol["planned_total_native_calls"],
            "complete native phase calls",
        )
        require(
            verify_freeze(args) == (frozen, protocol),
            "post-run frozen input/source drift",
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
