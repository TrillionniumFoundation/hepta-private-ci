"""Source-pinned fixed reference checks; no native calls or study data."""

import argparse
import hashlib
import json
import struct
import sys
import time
import traceback
import types
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

NAMES = {
    "reference_iv.py",
    "fraction_oracle.py",
    "fixture_cases.py",
    "verify_reference.py",
    "freeze.py",
    "protocol.json",
    "CONTRACT_ZH.md",
    "README.md",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def read_capsule(manifest_path, pin):
    raw_manifest = manifest_path.read_bytes()
    require(sha(raw_manifest) == pin, "external reference source pin")
    manifest = json.loads(raw_manifest)
    publication = manifest.get("publication_commit")
    require(
        isinstance(publication, str)
        and len(publication) == 40
        and all(c in "0123456789abcdef" for c in publication),
        "published full commit required; root verifies source readback",
    )
    require(set(manifest["files"]) == NAMES, "complete eight-source closure")
    root, captured = manifest_path.parent / "source", {}
    require(
        {path.name for path in root.iterdir()} == NAMES, "fresh source-only capsule"
    )
    for name, row in manifest["files"].items():
        path = root / name
        require(not path.is_symlink(), "plain source file")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "source bytes")
        captured[name] = raw
    require(
        Path(__file__).resolve() == (root / "verify_reference.py").resolve(),
        "run copied verifier in pinned capsule",
    )
    modules = {}
    for short in ("reference_iv", "fraction_oracle", "fixture_cases"):
        name = "hepta_iv_w_reference_" + pin[:16] + "_" + short
        require(name not in sys.modules, "fresh private module")
        module = types.ModuleType(name)
        module.__file__ = str(root / (short + ".py"))
        sys.modules[name] = module
        exec(compile(captured[short + ".py"], module.__file__, "exec"), module.__dict__)  # noqa: S102 -- only complete externally pinned bytes, without pycache.
        modules[short] = module
    return manifest, captured, modules


def check_frames(modules, protocol, journal, cost):
    reference, oracle, fixtures = (
        modules[name] for name in ("reference_iv", "fraction_oracle", "fixture_cases")
    )
    valid, rejected = fixtures.valid_cases(), fixtures.rejection_cases()
    require([case[0] for case in valid] == protocol["valid_cases"], "fixed valid order")
    require(
        [case[0] for case in rejected] == protocol["rejection_cases"],
        "fixed rejection order",
    )
    require(
        len(set(protocol["valid_cases"] + protocol["rejection_cases"])) == 58,
        "distinct complete case identities",
    )
    details, outputs, rows_total, folded = {}, {}, 0, 0
    for name, rows, prior in valid:
        source = bytearray(b"".join(struct.pack("<iiiiHhhhh", *row) for row in rows))
        workspace = bytearray(struct.pack("<QHhI", len(rows), *prior, 1))
        output = bytearray([165] * 240)
        before = [bytes(source), bytes(output), bytes(workspace)]
        journal(
            {
                "event": "before",
                "name": name,
                "observations": rows,
                "prior": prior,
                "buffers_hex": [raw.hex() for raw in before],
            }
        )
        status = reference.apply_abi(source, output, workspace, cost)
        expected, detail = oracle.observation_oracle(rows, prior, cost)
        actual = [bytes(source), bytes(output), bytes(workspace)]
        wanted = before[1] if expected is None else expected
        passed = (
            status == detail["return_status"]
            and actual[1] == wanted
            and actual[0] == before[0]
            and actual[2] == before[2]
        )
        journal(
            {
                "event": "after",
                "name": name,
                "returned": status,
                "buffers_hex": [raw.hex() for raw in actual],
                "expected_output_hex": wanted.hex(),
                "oracle": detail,
                "passed": passed,
            }
        )
        require(passed, "integer reference disagrees with physical oracle: " + name)
        require(
            (status == 0) == (name in protocol["hold_names"]), "fixed HOLD identity"
        )
        if name in protocol["expected_coefficients"]:
            require(
                list(detail["coefficients"]) == protocol["expected_coefficients"][name],
                "predeclared algebraic/boundary coefficients",
            )
        details[name], outputs[name] = detail, actual[1]
        rows_total += len(rows)
        folded += len(rows) if status == 240 else 0
    for name, raw, header, output_length in rejected:
        buffers = [bytearray(raw), bytearray([165] * output_length), bytearray(header)]
        before = [bytes(item) for item in buffers]
        journal(
            {
                "event": "before",
                "name": name,
                "buffers_hex": [item.hex() for item in before],
            }
        )
        status = reference.apply_abi(*buffers, cost)
        after = [bytes(item) for item in buffers]
        passed = status == 0xFFFFFFFF and before == after
        journal(
            {
                "event": "after",
                "name": name,
                "returned": status,
                "buffers_hex": [item.hex() for item in after],
                "passed": passed,
            }
        )
        require(passed, "reject must leave every payload unchanged: " + name)
    require(rows_total == protocol["counts"]["valid_input_rows"], "valid row count")
    require(folded == protocol["counts"]["candidate_fold_rows"], "candidate row count")
    require(
        details["mixed_exact_512"] == details["mixed_exact_reversed_512"],
        "exact row-order invariance",
    )
    require(
        outputs["exact_single_x"] == outputs["alternate_prior"],
        "prior does not alter informative solve",
    )
    boundary = details["max_det_negative_numerator_512"]["statistics"]
    require(
        int(boundary["D"]) == 1 << 133
        and int(boundary["N_lambda"]) == -(18 << 137)
        and int(boundary["N_omega"]) == 1 << 138,
        "reachable >128-bit witness",
    )
    return details


def check_ratios(modules, protocol, cost):
    reference, fixtures = modules["reference_iv"], modules["fixture_cases"]
    cases, records = fixtures.ratio_cases(), []
    require(len(cases) == protocol["counts"]["ratio_cases"], "fixed ratio cases")
    for name, numerator, denominator in cases:
        for lower, upper in ((64, 512), (-768, 768)):
            value = Fraction(numerator, denominator) + Fraction(1, 2)
            expected = max(lower, min(upper, value.numerator // value.denominator))
            actual = reference.rounded_box(numerator, denominator, lower, upper, cost)
            records.append(
                {
                    "name": name,
                    "numerator": str(numerator),
                    "denominator": str(denominator),
                    "box": [lower, upper],
                    "actual": actual,
                    "expected": expected,
                }
            )
            require(actual == expected, "wide signed half-grid comparison")
    require(len(records) == protocol["counts"]["ratio_box_checks"], "fixed box checks")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--authorized-fixed-fixtures", action="store_true")
    args = parser.parse_args()
    require(
        args.authorized_fixed_fixtures, "root publication and authorization required"
    )
    require(
        sys.flags.optimize == 0, "optimized Python is not a qualification execution"
    )
    manifest, source, modules = read_capsule(args.manifest, args.source_pin)
    protocol = json.loads(source["protocol.json"])
    args.output.mkdir(parents=True, exist_ok=False)
    snapshot = args.output / "SOURCE_SNAPSHOT"
    snapshot.mkdir()
    for name, raw in source.items():
        with (snapshot / name).open("xb") as stream:
            stream.write(raw)
    started = datetime.now(UTC).isoformat()
    wall, cpu, cost = time.perf_counter_ns(), time.process_time_ns(), {}
    write(
        args.output / "INPUT.json",
        {
            "argv": sys.argv,
            "source_pin": args.source_pin,
            "started_utc": started,
            "native_calls": 0,
        },
    )
    result = {
        "status": "FAIL",
        "source_pin": args.source_pin,
        "publication_commit": manifest["publication_commit"],
        "new_native_calls": 0,
        "new_study_samples": 0,
        "scope": "fixed arithmetic/ABI qualification, not statistical validity",
    }
    failure = None
    try:
        with (args.output / "ABI_TRACE.jsonl").open("x") as stream:

            def journal(value):
                stream.write(json.dumps(value, sort_keys=True) + "\n")
                stream.flush()

            details = check_frames(modules, protocol, journal, cost)
        ratios = check_ratios(modules, protocol, cost)
        write(args.output / "VALID_CASES.json", details)
        write(args.output / "RATIO_CASES.json", ratios)
        counts = protocol["counts"]
        require(
            cost["reference_abi_calls"] == counts["native_calls_if_one_per_frame"],
            "complete reference frame count",
        )
        require(
            cost["reference_candidates"] == counts["candidate_cases"]
            and cost["reference_HOLD"] == counts["hold_cases"],
            "fixed outcomes",
        )
        require(
            cost["integer_moment_rows"] == counts["valid_input_rows"]
            and cost["fraction_oracle_rows"] == counts["valid_input_rows"],
            "actual independent row visits",
        )
        result.update(
            status="PASS_REFERENCE_ONLY",
            cases=counts,
            maximum_magnitude_bits={
                key: max(row["magnitude_bits"][key] for row in details.values())
                for key in ("A", "B", "C", "E", "Q", "D", "N_lambda", "N_omega")
            },
        )
    except BaseException as error:  # noqa: BLE001 -- retain failure evidence, then re-raise.
        failure = error
        result["error"] = traceback.format_exc()
    finally:
        try:
            require(
                sha(args.manifest.read_bytes()) == args.source_pin,
                "external source manifest changed",
            )
            root = args.manifest.parent / "source"
            require(
                all((root / name).read_bytes() == raw for name, raw in source.items()),
                "source changed after execution",
            )
            result["source_after"] = {name: sha(raw) for name, raw in source.items()}
            result["source_recheck_passed"] = True
        except BaseException as error:  # noqa: BLE001 -- retain both original and final-check errors.
            result["source_recheck_passed"] = False
            result["source_recheck_error"] = traceback.format_exc()
            if failure is None:
                failure = error
            result["status"] = "FAIL"
        result["cost"] = cost
        result["runtime"] = {
            "started_utc": started,
            "ended_utc": datetime.now(UTC).isoformat(),
            "wall_ns": time.perf_counter_ns() - wall,
            "process_cpu_ns": time.process_time_ns() - cpu,
            "python_version": sys.version,
        }
        write(args.output / "RESULT.json", result)
        artifacts = [
            {
                "path": str(path.relative_to(args.output)),
                "bytes": path.stat().st_size,
                "sha256": sha(path.read_bytes()),
            }
            for path in sorted(args.output.rglob("*"))
            if path.is_file()
        ]
        write(
            args.output / "ARTIFACT_MANIFEST.json",
            {"files": artifacts, "stage_status": result["status"]},
        )
    if failure is not None:
        raise RuntimeError(
            "fixed reference failed; original records retained"
        ) from failure
    print(
        json.dumps(
            {
                "status": result["status"],
                "cost": cost,
                "result_sha256": sha((args.output / "RESULT.json").read_bytes()),
            }
        )
    )


if __name__ == "__main__":
    main()
