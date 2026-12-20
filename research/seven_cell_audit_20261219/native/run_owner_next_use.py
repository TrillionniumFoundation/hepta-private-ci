"""Exercise unchanged reference/native memory_cell_read binaries in fresh processes.

This is a synthetic Q12 qualification workload, not a float-head conversion,
serving admission, training experiment, or operation-id replay implementation.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time
import traceback


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x") as output:
        output.write(
            json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )


def golden(n, h, bits, weights, features):
    """Unbounded Python integer oracle for the declared Q12 arithmetic."""
    hidden = []
    for column in range(h):
        accumulator = 4096 * weights[n * h + column]
        accumulator += sum(
            features[row] * weights[row * h + column] for row in range(n)
        )
        hidden.append(max(-4096, min(4096, (accumulator + 2048) // 4096)))
    hidden.append(4096)
    second = (n + 1) * h
    logits = [
        sum(hidden[row] * weights[second + row * bits + bit] for row in range(h + 1))
        for bit in range(bits)
    ]
    value = sum(1 << bit for bit, logit in enumerate(logits) if logit >= 0)
    return {"value": value, "logits_q24": logits}


def create_case(root, name, n, h, bits, weights, a, b):
    directory = root / name
    directory.mkdir()
    count = (n + 1) * h + (h + 1) * bits
    assert len(weights) == count and all(-32768 <= x <= 32767 for x in weights)
    artifact = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, n, h, bits, 4096, count)
    artifact += struct.pack("<" + "h" * count, *weights)
    (directory / "model.bin").write_bytes(artifact)
    scope = json.dumps(
        {"fixture": name, "shape": [n, h, bits]}, sort_keys=True
    ).encode()
    manifest = {
        "schema": "hepta.memory.native-model.v1",
        "model_id": "memory.qualification.seven-cell." + name,
        "generation": 1,
        "weights_sha256": sha(artifact),
        "encoder_sha256": sha(b"seven-cell.identity-q12-encoder.v1"),
        "preprocessor_sha256": sha(b"seven-cell.already-quantized-q12.v1"),
        "source_set_sha256": sha(scope),
        "input_dimension": n,
        "hidden_width": h,
        "output_bits": bits,
    }
    write_json(directory / "manifest.json", manifest)
    for mode, features in (("a", a), ("b", b)):
        assert features and all(len(row) == n for row in features)
        assert all(-4096 <= value <= 4096 for row in features for value in row)
        write_json(directory / ("queries-" + mode + ".json"), {"queries_q12": features})
    expected = [golden(n, h, bits, weights, row) for row in a + b]
    write_json(directory / "expected.json", expected)
    return {
        "name": name,
        "shape": [n, h, bits],
        "artifact_bytes": len(artifact),
        "artifact_sha256": sha(artifact),
        "a_count": len(a),
        "b_count": len(b),
        "expected": expected,
    }


def state_hashes(directory):
    return {
        path.name: sha(path.read_bytes())
        for path in sorted(directory.iterdir())
        if path.is_file()
    }


def invoke(binary, case_dir, profile_dir, batch, mode, label):
    command = [
        str(binary),
        str(case_dir / "model.bin"),
        str(case_dir / "manifest.json"),
        str(case_dir / ("queries-" + batch + ".json")),
        str(profile_dir / "state"),
        mode,
    ]
    started = time.monotonic_ns()
    process = subprocess.run(command, capture_output=True, timeout=120)
    elapsed = time.monotonic_ns() - started
    (profile_dir / (label + ".stdout")).write_bytes(process.stdout)
    (profile_dir / (label + ".stderr")).write_bytes(process.stderr)
    record = {
        "label": label,
        "exit_code": process.returncode,
        "wall_ns": elapsed,
        "stdout_sha256": sha(process.stdout),
        "stderr_sha256": sha(process.stderr),
    }
    write_json(profile_dir / (label + "-process.json"), record)
    return process, record


def validate_run(
    result, expected, binary_sha, case, sequence_before, checkpoint_before
):
    assert result["schema"] == "hepta.memory.native-qualification.v1"
    assert result["calibration_admitted"] is False
    assert result["runtime_sha256"] == binary_sha
    assert result["weights_sha256"] == case["artifact_sha256"]
    assert result["sequence_before"] == sequence_before
    assert result["sequence_after"] == sequence_before + len(expected)
    assert (
        result["diagnostic_parameter_reads"]
        == result["native_owner_executions"]
        == len(expected)
    )
    assert len(result["reads"]) == len(expected)
    checkpoint = checkpoint_before
    for index, (row, oracle) in enumerate(zip(result["reads"], expected)):
        assert row["sequence"] == sequence_before + index + 1
        assert row["checkpoint_before"] == checkpoint
        assert row["raw_parameter_value"] == oracle["value"]
        assert row["raw_logits_q24"] == oracle["logits_q24"]
        assert row["owner_abstain"] is True and row["authority_granted"] is False
        # This label is shared by both compiled feature profiles. It alone does
        # not establish native execution; the binary/build identity is separate.
        assert row["backend_id"] == "memory.integer.cpu.v1"
        assert row["weights_sha256"] == case["artifact_sha256"]
        checkpoint = row["checkpoint_after"]
        assert len(checkpoint) == 64 and checkpoint != "0" * 64
    assert result["checkpoint_after"] == checkpoint


def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    binaries = {
        "native": args.native_binary.resolve(),
        "reference": args.reference_binary.resolve(),
    }
    binary_hashes = {name: sha(path.read_bytes()) for name, path in binaries.items()}
    report = {
        "schema": "hepta.seven-cell.native-owner-next-use.v1",
        "passed": False,
        "binary_sha256": binary_hashes,
        "cases": [],
        "scope": "Frozen synthetic integer models, unchanged Rust owner bootstrap/recover in new processes.",
        "serving_admission": False,
        "operation_id_replay_implemented": False,
        "float64_head_equivalence_claimed": False,
        "performance_benefit_claimed": False,
        "generic_rsi_claimed": False,
    }
    try:
        cases = [
            create_case(
                root,
                "rounding",
                1,
                1,
                2,
                [1, 0, 1, -1, 0, 0],
                [[-2049], [-2048], [-2047]],
                [[2047], [2048], [4096]],
            )
        ]
        n, h, bits = 512, 1024, 32
        count = (n + 1) * h + (h + 1) * bits
        weights = [((index * 257 + 12345) % 65536) - 32768 for index in range(count)]
        cases.append(
            create_case(
                root,
                "maximum",
                n,
                h,
                bits,
                weights,
                [[0] * n],
                [
                    [4096 if i % 2 else -4096 for i in range(n)],
                    [2048 if i % 2 else -2048 for i in range(n)],
                ],
            )
        )
        assert cases[1]["artifact_bytes"] == 1116248
        for case in cases:
            directory = root / case["name"]
            immutable = state_hashes(directory)
            case_report = {k: v for k, v in case.items() if k != "expected"}
            case_report["profiles"] = {}
            recorded = {}
            for profile, binary in binaries.items():
                output = directory / profile
                output.mkdir()
                first_process, first_cost = invoke(
                    binary, directory, output, "a", "bootstrap", "bootstrap"
                )
                assert first_process.returncode == 0, first_process.stderr.decode(
                    errors="replace"
                )
                first = json.loads(first_process.stdout)
                validate_run(
                    first,
                    case["expected"][: case["a_count"]],
                    binary_hashes[profile],
                    case,
                    0,
                    "0" * 64,
                )
                first_state = state_hashes(output / "state")
                second_process, second_cost = invoke(
                    binary, directory, output, "b", "recover", "recover"
                )
                assert second_process.returncode == 0, second_process.stderr.decode(
                    errors="replace"
                )
                second = json.loads(second_process.stdout)
                validate_run(
                    second,
                    case["expected"][case["a_count"] :],
                    binary_hashes[profile],
                    case,
                    first["sequence_after"],
                    first["checkpoint_after"],
                )
                assert first["process_id"] != second["process_id"]
                for key in (
                    "runtime_sha256",
                    "weights_sha256",
                    "source_set_sha256",
                    "manifest_sha256",
                    "device_profile",
                ):
                    assert first[key] == second[key]
                second_state = state_hashes(output / "state")
                assert first_state["selection.json"] == second_state["selection.json"]
                assert first_state["journal.bin"] != second_state["journal.bin"]
                assert first_state["witness.bin"] != second_state["witness.bin"]
                recorded[profile] = first["reads"] + second["reads"]
                case_report["profiles"][profile] = {
                    "bootstrap_pid": first["process_id"],
                    "recover_pid": second["process_id"],
                    "sequence_after_bootstrap": first["sequence_after"],
                    "sequence_after_recover": second["sequence_after"],
                    "bootstrap_checkpoint": first["checkpoint_after"],
                    "recover_checkpoint": second["checkpoint_after"],
                    "bootstrap_state_sha256": first_state,
                    "recover_state_sha256": second_state,
                    "costs": [first_cost, second_cost],
                    "continuity_passed": True,
                }
            assert [
                (r["raw_parameter_value"], r["raw_logits_q24"])
                for r in recorded["native"]
            ] == [
                (r["raw_parameter_value"], r["raw_logits_q24"])
                for r in recorded["reference"]
            ]
            case_report["native_reference_raw_parity"] = True
            native_output = directory / "native"
            before = state_hashes(native_output / "state")
            rejected, cost = invoke(
                binaries["reference"],
                directory,
                native_output,
                "b",
                "recover",
                "wrong-runtime",
            )
            assert rejected.returncode != 0
            assert b"recovery tuple differs" in rejected.stderr
            assert state_hashes(native_output / "state") == before
            case_report["wrong_runtime_recovery"] = {
                "rejected": True,
                "state_unchanged": True,
                "cost": cost,
            }
            assert state_hashes(directory) == immutable
            report["cases"].append(case_report)
        report["passed"] = True
        report["native_owner_ticks"] = sum(c["a_count"] + c["b_count"] for c in cases)
        report["reference_owner_ticks"] = report["native_owner_ticks"]
        report["successful_owner_processes"] = len(cases) * 2 * len(binaries)
    except Exception:
        report["error"] = traceback.format_exc()
    write_json(root / "RESULT.json", report)
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "native_owner_ticks": report.get("native_owner_ticks", 0),
            }
        ),
        flush=True,
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-binary", type=Path, required=True)
    parser.add_argument("--reference-binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
