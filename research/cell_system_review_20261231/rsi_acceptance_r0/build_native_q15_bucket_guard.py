"""Emit an equivalent one-guard candidate and retain unchanged baseline inputs."""
import argparse
import hashlib
import json
from pathlib import Path
from .build_native_q15_bucket import build as build_baseline, encode
from .native_q15_bucket_guard import FACTOR, core_program


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    baseline = build_baseline(output / "baseline_inputs")
    expected = {"rsi_acceptance_q15_bucket.core.json":
                "a0ede1646ee2a85daa465597007049eecd1fe2b86ffb1637bd607a895f5ace96",
                "workload.json": "9b82dcc82d0f51505542f3e2797bf9c9a042ea23e5079e45e2be62c83da31c9a"}
    for name, digest in expected.items():
        assert baseline["files"][name]["sha256"] == digest, name
    program = core_program()
    documents = {"rsi_acceptance_q15_bucket_guard.core.json": encode(program)}
    for name in ("workload.json", "objective.json", "cost_policy.json", "CONTRACT.json"):
        documents[name] = (output / "baseline_inputs" / name).read_bytes()
    identities = {}
    for name, data in documents.items():
        (output / name).write_bytes(data)
        identities[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    sources = dict(baseline["source_sha256"])
    for name in ("native_q15_bucket_guard.py", "test_native_q15_bucket_guard.py",
                 "build_native_q15_bucket_guard.py"):
        sources[name] = hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
    ops = program["functions"][0]["blocks"][0]["ops"]
    manifest = {
        "schema": "hepta.rsi.acceptance-q15-bucket-guard-inputs.v1",
        "files": identities, "source_sha256": sources,
        "baseline_core_sha256": expected["rsi_acceptance_q15_bucket.core.json"],
        "same_abi_and_function_name": True, "same_workload_bytes": True,
        "same_objective_bytes": True, "same_contract_bytes": True,
        "operation_count": len(ops), "checked_instruction_count": 1,
        "operators": sorted({item["op"] for item in ops}),
        "case_counts": baseline["case_counts"], "accepted_cases": baseline["accepted_cases"],
        "folded_factor": FACTOR, "gap_squared_max": (2 * 32767 * 32768) ** 2,
        "folded_rhs_max": 43 * 32767 * FACTOR,
        "equivalence_argument": [
            "All eight comparisons read original ABI words; an invalid n falsifies the conjunction even if n*65536 wraps.",
            "Valid n makes n*65536 exact; the conjunction is precisely the original input domain.",
            "One checked subtraction traps iff the domain conjunction is false; Q and gap follow this guard.",
            "Post-guard masks are identity on the original domain; all later arithmetic remains u64.",
            "The selected larger operand prevents gap subtraction underflow.",
            "3*32768^2 is even, so division of both inequality sides by two preserves the acceptance set."],
        "scope": "new expression only; old 47-op native evidence does not qualify this Core",
        "native_admitted": False, "native_executed": False,
        "independent_lowering_proved": False, "authorizes_adoption": False}
    (output / "SOURCE_MANIFEST.json").write_bytes(encode(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2))
