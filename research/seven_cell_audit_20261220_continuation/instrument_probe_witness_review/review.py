"""Read existing released witness evidence; no producer imports or native calls."""

import argparse
import datetime
import hashlib
import json
import struct
import sys
import time
import traceback
from pathlib import Path, PurePosixPath


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def native_cost(count, elapsed):
    return {
        "attempted_calls": count,
        "returned_calls": count,
        "returned_statuses": {"candidate": count, "hold": 0, "reject": 0, "other": 0},
        "validated_abi_calls": count,
        "validated_statuses": {"candidate": count, "hold": 0, "reject": 0},
        "completed_input_rows": 64 * count,
        "candidate_fold_rows": 64 * count,
        "native_ns": elapsed,
    }


class Reader:
    def __init__(self):
        self.files = {}
        self.reads = self.bytes = 0

    def read(self, path, pin=None, size=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        self.reads += 1
        self.bytes += len(raw)
        row = {"bytes": len(raw), "sha256": digest(raw)}
        require(pin is None or row["sha256"] == pin, "file pin: " + str(path))
        require(size is None or len(raw) == size, "file length: " + str(path))
        require(
            str(path) not in self.files or self.files[str(path)] == row, "file changed"
        )
        self.files[str(path)] = row
        return raw

    def json(self, path, pin=None, size=None):
        return json.loads(self.read(path, pin, size))

    def lines(self, path):
        return [json.loads(line) for line in self.read(path).splitlines()]

    def postcheck(self):
        errors = []
        for path, row in list(self.files.items()):
            try:
                self.read(path, row["sha256"], row["bytes"])
            except BaseException:  # noqa: BLE001 -- retain all postcheck failures.
                errors.append({"path": path, "error": traceback.format_exc()})
        return errors


def relative(name):
    value = PurePosixPath(name)
    require(
        not value.is_absolute() and ".." not in value.parts and str(value) == name,
        "relative artifact",
    )
    return value


def verify_observations(rows):
    require(len(rows) == 64, "one complete fixed factorial")
    for index, row in enumerate(rows):
        signs = [1 if index & (1 << (5 - k)) else -1 for k in range(6)]
        eta, zeta, probe = signs[:2], signs[2:4], signs[4:]
        sx, sy = eta[0] + probe[0], eta[1] + probe[1]
        zx, zy = 4096 * (6 * sx - 8 * sy), 4096 * (8 * sx + 6 * sy)
        expected = {
            "index": index,
            "H": [102400 * v for v in eta],
            "Z": [zx + 102400 * zeta[0], zy + 102400 * zeta[1]],
            "T": 512,
            "U": [25 * sx, 25 * sy],
            "probe_W": [25 * v for v in probe],
            "true_H": [0, 0],
            "true_Z": [zx, zy],
            "eta_signs": eta,
            "zeta_signs": zeta,
            "probe_signs": probe,
        }
        require(row == expected, "saved factorial row: " + str(index))
        ux, uy = row["U"]
        require(65536 * (zx - 8192 * ux) == -512 * (256 * zx + 512 * zy), "exact BE x")
        require(65536 * (zy - 8192 * uy) == 512 * (512 * zx - 256 * zy), "exact BE y")


def check_call(before, after, saved, label, frame, workspace, cost):
    require(
        before["event"] == "before" and after["event"] == "after", "trace event pair"
    )
    require(
        before["call"] == after["call"] and before["label"] == after["label"] == label,
        "call binding",
    )
    source, initial, work = [bytes.fromhex(value) for value in before["buffers_hex"]]
    require(
        source == frame and work == workspace and initial == b"\xa5" * 240,
        "exact recorded input",
    )
    require(
        struct.unpack("<QHhI", work) == (64, 64, 0, 1) and len(source) == 26 * 64,
        "ABI header",
    )
    guards = [
        [bytes([0x90 + i]).hex() * 16, bytes([0xD0 + i]).hex() * 16] for i in range(3)
    ]
    require(
        before["guards_hex"] == after["guards_hex"] == guards,
        "six complete raw canaries",
    )
    require(
        after["buffers_hex"][0] == source.hex()
        and after["buffers_hex"][2] == work.hex(),
        "readonly inputs",
    )
    require(
        after["returned"] is True
        and after["abi_checks_passed"] is True
        and after["status"] == 240,
        "candidate return",
    )
    require(
        type(after["native_ns"]) is int and after["native_ns"] >= 0,
        "actual native timing",
    )
    a = b = c = e = energy = 0
    for index, row in enumerate(struct.iter_unpack("<iiiiHhhhh", source)):
        hx, hy, zx, zy, ticks, ux, uy, wx, wy = row
        record = saved[index]
        w = record["U"] if label == "actual_U" else record["probe_W"]
        require(
            list(row) == [*record["H"], *record["Z"], record["T"], *record["U"], *w],
            "frame row matches saved observation",
        )
        require(
            hx * hx + hy * hy <= 1 << 54 and zx * zx + zy * zy <= 1 << 54, "state ball"
        )
        require(
            0 <= ticks <= 512 and all(abs(v) <= 4096 for v in (ux, uy, wx, wy)),
            "time/drive/instrument bounds",
        )
        rx, ry = zx - hx - 16 * ticks * ux, zy - hy - 16 * ticks * uy
        a += ticks * ticks * (wx * zx + wy * zy)
        b += ticks * ticks * (-wy * zx + wx * zy)
        c -= 65536 * ticks * (wx * rx + wy * ry)
        e += 65536 * ticks * (-wy * rx + wx * ry)
        energy += ticks * ticks * (wx * wx + wy * wy)
        cost["offline_integer_moment_rows"] += 1
    values = {
        "A": a,
        "B": b,
        "C": c,
        "E": e,
        "Q": energy,
        "D": a * a + b * b,
        "N_lambda": a * c - b * e,
        "N_omega": b * c + a * e,
    }
    constants = (
        (600, 800, 723200, 102400, 2500, 1000000, 352000000, 640000000)
        if label == "actual_U"
        else (300, 400, 281600, 51200, 1250, 250000, 64000000, 128000000)
    )
    expected = dict(
        zip(
            values,
            [
                v << shift
                for v, shift in zip(
                    constants, (36, 36, 36, 36, 24, 72, 72, 72), strict=True
                )
            ],
            strict=True,
        )
    )
    require(values == expected, "all eight moments match independent closed-form proof")
    denominator = values["D"]
    require(denominator > 0, "positive information")
    coeff = [
        max(lo, min(hi, (2 * values[key] + denominator) // (2 * denominator)))
        for key, lo, hi in (("N_lambda", 64, 512), ("N_omega", -768, 768))
    ]
    require(
        coeff == ([352, 640] if label == "actual_U" else [256, 512]),
        "exact expected Q8 coefficients",
    )
    raw = bytes.fromhex(after["buffers_hex"][1])
    require(
        len(raw) == 240 and struct.unpack_from("<IIHhI", raw) == (1, 1, *coeff, 64),
        "candidate header",
    )
    for key, offset in (
        ("A", 16),
        ("B", 48),
        ("C", 80),
        ("E", 112),
        ("N_lambda", 176),
        ("N_omega", 208),
    ):
        sign = struct.unpack_from("<q", raw, offset)[0]
        magnitude = int.from_bytes(raw[offset + 8 : offset + 32], "little")
        require(
            sign == (values[key] > 0) - (values[key] < 0)
            and magnitude == abs(values[key]),
            "canonical full-width field: " + key,
        )
    require(
        struct.unpack_from("<Q", raw, 144)[0] == energy
        and int.from_bytes(raw[152:176], "little") == denominator,
        "energy and determinant bytes",
    )
    cost["offline_output_bytes_checked"] += 240
    return {
        "label": label,
        "coefficients_q8": coeff,
        "statistics": {k: str(v) for k, v in values.items()},
        "native_ns": after["native_ns"],
        "output_hex": raw.hex(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-pin", "result-pin", "trace-pin", "self-pin"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument(
        "--authorized-existing-result", action="store_true", required=True
    )
    args = parser.parse_args()
    require(not sys.flags.optimize, "unoptimized offline review")
    require(
        digest(Path(__file__).read_bytes()) == args.self_pin,
        "external offline checker source pin",
    )
    root, output = args.root.resolve(), args.output.resolve()
    require(
        not output.is_relative_to(root), "review cannot modify original evidence tree"
    )
    output.mkdir(parents=True, exist_ok=False)
    reader, cost = (
        Reader(),
        {"offline_integer_moment_rows": 0, "offline_output_bytes_checked": 0},
    )
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    report = {
        "schema": "hepta.exogenous-probe.independent-review.v1",
        "status": "STARTED",
        "source_pin": args.source_pin,
        "result_pin": args.result_pin,
        "trace_pin": args.trace_pin,
        "review_source_pin": args.self_pin,
        "new_native_calls": 0,
        "new_diagnostic_input_rows": 0,
        "new_quality_samples": 0,
        "new_quality_seeds": 0,
        "producer_imports": 0,
        "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
    }
    failure = None
    try:
        reader.read(__file__, args.self_pin)
        result = reader.json(root / "RESULT.json", args.result_pin)
        require(
            result["schema"] == "hepta.exogenous-probe.result.v1"
            and result["status"] == "PASS",
            "actual completed witness",
        )
        require(
            result["source_pin"] == args.source_pin
            and not result["postcheck_errors"]
            and result["captured_inputs_unchanged"] is True,
            "source and postcheck binding",
        )
        for item in result["files"]:
            reader.read(root / relative(item["path"]), item["sha256"], item["bytes"])
        inputs = reader.json(root / "INPUT_MANIFEST.json")
        for name, item in inputs["files"].items():
            original = reader.read(item["original_path"], item["sha256"], item["bytes"])
            snapshot = reader.read(
                root / "INPUTS" / relative(name), item["sha256"], item["bytes"]
            )
            require(original == snapshot, "all consumed original/snapshot bytes")
        input_count, input_bytes = (
            len(inputs["files"]),
            sum(v["bytes"] for v in inputs["files"].values()),
        )
        require(input_count == 42, "42 consumed inputs, including all 30 sources")
        require(
            inputs["cost"]
            == result["input_cost"]
            == {
                "read_operations": 3 * input_count,
                "bytes_read_and_hashed": 3 * input_bytes,
                "postcheck_files": input_count,
            },
            "declared captured-input IO cost",
        )
        source = reader.json(
            root / "INPUTS/witness/SOURCE_MANIFEST.json", args.source_pin
        )
        require(
            source["schema"] == "hepta.exogenous-probe.source.v1"
            and len(source["files"]) == 8
            and source["publication_commit"] == result["publication_commit"],
            "published eight-file capsule",
        )
        for name, item in source["files"].items():
            reader.read(
                root / "INPUTS/witness/source" / relative(name),
                item["sha256"],
                item["bytes"],
            )
        protocol = reader.json(root / "INPUTS/witness/source/protocol.json")
        require(
            protocol["cases"] == ["actual_U", "independent_probe"]
            and protocol["rows"] == 64
            and protocol["native"] == result["native_identity"],
            "fixed protocol and native identity",
        )
        before_origins = reader.json(root / "IMPORTED_ORIGINS_BEFORE.json")
        require(
            before_origins == reader.json(root / "IMPORTED_ORIGINS_AFTER.json")
            and len(before_origins) == 6,
            "actual project origins unchanged",
        )
        for name, item in before_origins.items():
            require(
                name.startswith("_hepta_probe_witness_" + args.source_pin + "."),
                "private verified package",
            )
            reader.read(item["path"], item["sha256"])
        saved = reader.lines(root / "OBSERVATIONS.jsonl")
        verify_observations(saved)
        frames = reader.json(root / "INPUT_FRAMES.json")
        require(
            frames["observations_pin"]
            == digest(reader.read(root / "OBSERVATIONS.jsonl"))
            == result["observations_sha256"]
            and frames["source_pin"] == args.source_pin
            and frames["native_calls_before"] == 0,
            "saved observations precede both calls",
        )
        trace = [
            json.loads(line)
            for line in reader.read(
                root / "NATIVE_TRACE.jsonl", args.trace_pin
            ).splitlines()
        ]
        require(len(trace) == 4, "exactly two before/after native pairs")
        checks = []
        for index, label in enumerate(protocol["cases"]):
            before, after = trace[2 * index : 2 * index + 2]
            require(before["call"] == index + 1, "fixed native call order")
            checks.append(
                check_call(
                    before,
                    after,
                    saved,
                    label,
                    bytes.fromhex(frames["sources_hex"][label]),
                    bytes.fromhex(frames["workspace_hex"]),
                    cost,
                )
            )
        case_results = reader.lines(root / "CASE_RESULTS.jsonl")
        require(
            case_results == result["cases"] and len(case_results) == 2,
            "retained case results",
        )
        for index, (check, case) in enumerate(
            zip(checks, case_results, strict=True), 1
        ):
            require(
                case["status"] == "PASS"
                and all(case["checks"].values())
                and case["statistics"] == check["statistics"]
                and case["coefficients_q8"] == check["coefficients_q8"]
                and case["actual_output_hex"]
                == case["expected_output_hex"]
                == check["output_hex"],
                "independent recomputation matches complete original result",
            )
            require(
                case["native_cost_after"]
                == native_cost(index, sum(row["native_ns"] for row in checks[:index])),
                "native completed prefix cost",
            )
        total_native_ns = sum(item["native_ns"] for item in checks)
        expected_native = native_cost(2, total_native_ns)
        require(
            result["native_cost"] == expected_native,
            "actual native cost from raw completions",
        )
        expected_host = {
            "constructed_diagnostic_rows": 64,
            "constructed_true_state_vectors": 64,
            "true_relation_rows_checked": 64,
            "recorded_rows_reloaded": 64,
            "packed_native_rows": 128,
            "common_input_prefix_rows_compared": 64,
            "oracle_input_validation_rows": 128,
            "fraction_oracle_rows": 128,
            "fraction_incomplete_rows_upper_bound": 0,
            "candidate_solutions_encoded": 2,
            "compared_output_bytes": 480,
            "cases_started": 2,
            "cases_matched": 2,
        }
        require(result["cost"] == expected_host, "all declared host row visits")
        require(
            all(
                result[key] == 0
                for key in (
                    "new_quality_samples",
                    "new_quality_seeds",
                    "new_study_teacher_experiences",
                    "new_native_forward_calls",
                    "adoptions",
                )
            ),
            "no new learning-quality evidence",
        )
        report.update(
            status="PASS",
            checks=checks,
            original_native_cost=expected_native,
            original_host_cost=expected_host,
            original_input_cost=inputs["cost"],
            original_process_cpu_ns=result["process_cpu_ns"],
            original_wall_ns=result["wall_ns"],
            verified_saved_observations=64,
            verified_frame_rows=128,
            matched_output_bytes=480,
            watched_input_records=input_count,
            limits=protocol["limits"],
        )
    except BaseException as exc:  # noqa: BLE001 -- preserve actual review failure without retry.
        failure = exc
        report.update(status="FAIL", error=traceback.format_exc())
    finally:
        post_errors = reader.postcheck()
        if post_errors:
            report["status"] = "FAIL"
        report.update(
            postcheck_errors=post_errors,
            independent_cost=cost,
            verified_distinct_files=len(reader.files),
            read_operations=reader.reads,
            bytes_read_and_hashed=reader.bytes,
            process_cpu_ns=time.process_time_ns() - cpu,
            wall_ns=time.perf_counter_ns() - start,
            finished_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        )
        for name, value in (
            ("EVIDENCE_INDEX.json", reader.files),
            ("REVIEW.json", report),
        ):
            with (output / name).open("x", encoding="utf-8") as handle:
                json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
                handle.write("\n")
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "new_native_calls": 0,
                    "checked_rows": cost["offline_integer_moment_rows"],
                }
            )
        )
    if failure is not None:
        raise failure
    require(report["status"] == "PASS", "offline final postcheck")


if __name__ == "__main__":
    main()
