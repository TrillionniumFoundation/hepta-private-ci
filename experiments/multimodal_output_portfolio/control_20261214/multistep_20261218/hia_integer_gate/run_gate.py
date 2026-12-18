"""Execute a new, source-published recovery experiment, never reconstruct old raw data."""
from pathlib import Path
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
import gzip
import hashlib
import json
import platform
import subprocess
import sys
import time

from gate_cases import I32_MIN, I32_MAX, cases, corpus_identity, encode, reference

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--published-repo", required=True, type=Path)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--published-prefix", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    assert len(args.published_commit) == 40 and all(c in "0123456789abcdef" for c in args.published_commit)
    freeze = json.loads((ROOT / "FREEZE.json").read_text())
    for name, expected in freeze["files"].items():
        assert digest(ROOT / name) == expected, ("frozen file changed", name)
    # Before compilation/execution, bind every frozen byte to the fetched GitHub commit.
    for name in ["FREEZE.json", *freeze["files"]]:
        published = subprocess.check_output(
            ["git", "show", args.published_commit + ":" + args.published_prefix.rstrip("/") + "/" + name],
            cwd=args.published_repo, timeout=30)
        assert published == (ROOT / name).read_bytes(), ("published source mismatch", name)
    upstream = json.loads((ROOT / "SOURCE_SNAPSHOT.json").read_text())
    for name, expected in upstream["files"].items():
        assert digest(args.source_root / name) == expected, ("upstream source mismatch", name)
    assert corpus_identity() == freeze["corpus"]
    assert platform.system() == "Linux" and platform.machine() == "x86_64"
    assert not args.output.exists(), "new output directory required"
    args.output.mkdir()
    sys.path.insert(0, str(args.source_root.resolve()))
    from hepta.hia_core_api import build_core, execute_core, verify_core
    from hepta.hia_program_native import emit_program_machine

    started = datetime.now(timezone.utc).isoformat()
    began = time.monotonic()
    program = verify_core((ROOT / "actor_gate.hepta").read_bytes())
    document = program.as_dict()
    assert document["functions"][0]["effects"] == []
    assert len(document["functions"][0]["params"]) == 7
    assert len(document["functions"][0]["blocks"][0]["ops"]) == 25
    (args.output / "canonical_core.json").write_bytes(program.canonical_bytes)
    image = emit_program_machine(program)
    obj, shared = args.output / "actor_gate.o", args.output / "actor_gate.so"
    commands = []
    object_receipt = build_core(program, obj, backend="native", kind="object", command_log=commands)
    assert obj.read_bytes() == image.object_bytes
    shared_receipt = build_core(program, shared, backend="native", kind="shared",
                                linker="/usr/bin/ld", command_log=commands)
    for receipt in (object_receipt, shared_receipt):
        assert receipt["ok"] is True and receipt["claims"]["direct_machine_code"] is True
        assert receipt["core_sha256"] == program.sha256
        for excluded in ("rust_codegen_used", "c_codegen_used", "llvm_codegen_used", "fallback_used"):
            assert receipt["claims"][excluded] is False
    assert not any("llvm" in name for name in sys.modules if name.startswith("hepta."))
    write_json(args.output / "build_receipts.json", {
        "object": object_receipt, "shared": shared_receipt, "commands": commands,
        "source_program_sha256": digest(ROOT / "actor_gate.hepta"),
        "canonical_core_sha256": program.sha256,
    })
    for path in (obj, shared):
        (args.output / (path.name + ".hex")).write_text(path.read_bytes().hex() + "\n")
    library = ctypes.CDLL(str(shared.resolve()))
    native = library.select_action
    native.argtypes = [ctypes.c_int32, ctypes.c_uint32] + [ctypes.c_int32] * 5
    native.restype = ctypes.c_uint32
    histogram, groups, regimes, ticks = Counter(), Counter(), Counter(), Counter()
    observations, mismatches, count = hashlib.sha256(), [], 0
    corpus_path = args.output / "case_observations.jsonl.gz"
    with corpus_path.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as sink:
        for group, arguments in cases():
            budget, steps, *scores = arguments
            assert I32_MIN <= budget <= I32_MAX and 0 <= steps <= (1 << 32) - 1
            assert all(I32_MIN <= value <= I32_MAX for value in scores)
            expected, actual_native = reference(arguments), int(native(*arguments))
            vm = execute_core(program, "select_action", arguments,
                              max_steps=64, max_heap_bytes=0, max_call_depth=1)
            assert vm["status"] == "returned" and vm["program_sha256"] == program.sha256
            assert vm["resources"]["live_owners"] == vm["resources"]["live_local_loans"] == 0
            row = {"index": count, "group": group, "arguments": arguments,
                   "reference": expected, "native": actual_native, "vm": vm["result"], "vm_ticks": vm["steps"]}
            encoded = encode(row)
            sink.write(encoded)
            observations.update(encoded)
            if actual_native != expected or vm["result"] != expected:
                mismatches.append(row)
            regime = "invalid" if budget < 1 else "forced_emit" if steps == 0 or budget == 1 else "ranked"
            histogram[str(expected)] += 1
            groups[group] += 1
            regimes[regime] += 1
            ticks[str(vm["steps"])] += 1
            count += 1
            if count % 2048 == 0:
                print(json.dumps({"completed_cases": count, "mismatches": len(mismatches)}), flush=True)
    assert count == freeze["corpus"]["count"]
    result = {
        "schema": "hepta.ndu.actor-integer-gate.recovery-v3",
        "status": "passed" if not mismatches else "failed",
        "started_utc": started, "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds_for_reproduction_only": time.monotonic() - began,
        "published_source_commit": args.published_commit, "published_prefix": args.published_prefix,
        "upstream_commit": upstream["commit"], "freeze_sha256": digest(ROOT / "FREEZE.json"),
        "source_program_sha256": digest(ROOT / "actor_gate.hepta"), "canonical_core_sha256": program.sha256,
        "source_snapshot_sha256": digest(ROOT / "SOURCE_SNAPSHOT.json"),
        "object_sha256": digest(obj), "shared_sha256": digest(shared), "case_corpus": freeze["corpus"],
        "native_calls": count, "vm_calls": count, "reference_calls": count, "mismatches": mismatches,
        "groups": dict(groups), "regimes": dict(regimes), "expected_action_histogram": dict(histogram),
        "vm_tick_histogram": dict(ticks), "observations_uncompressed_sha256": observations.hexdigest(),
        "observations_gzip_sha256": digest(corpus_path),
        "host": {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version},
        "claims": {"new_run_after_durable_source_publication": True, "preloss_raw_data_recovered": False,
                   "real_shared_elf_loaded_and_called": True, "finite_three_way_agreement": not mismatches,
                   "native_full_domain_refinement_proof": False, "native_mlp_or_ce_solver": False,
                   "scores_are_ndu_q_values": False, "quantization_preserves_float_policy": False,
                   "real_generator_connected": False, "performance_improvement_established": False},
    }
    write_json(args.output / "RESULTS.json", result)
    print(json.dumps({"status": result["status"], "native_calls": count, "vm_calls": count,
                      "mismatches": len(mismatches), "shared_sha256": result["shared_sha256"]}), flush=True)
    assert not mismatches


if __name__ == "__main__":
    main()
