"""Freeze the same gate/workload with explicit CFG; native qualification is separate."""
import argparse
import hashlib
import json
from pathlib import Path
from .build_native_q15_bucket import build as build_baseline, encode
from .native_q15_bucket_cfg import FACTOR, core_program


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    baseline = build_baseline(output / "baseline_inputs")
    expected = {
        "rsi_acceptance_q15_bucket.core.json": "a0ede1646ee2a85daa465597007049eecd1fe2b86ffb1637bd607a895f5ace96",
        "workload.json": "9b82dcc82d0f51505542f3e2797bf9c9a042ea23e5079e45e2be62c83da31c9a",
        "objective.json": "6c87074873de013163a1f38711addbc1452b6966e6c7d287e581469026a64b5a",
        "cost_policy.json": "4d4163dce701abe840ffbddafe5926809f71476a9276b55f9c0d80e432a1f93f",
        "CONTRACT.json": "9ebb3abf0809f671d1cbd3eede57a242378d70549b1ad9545417cde72393bb88"}
    for name, digest in expected.items():
        assert baseline["files"][name]["sha256"] == digest, name
    program = core_program()
    documents = {"rsi_acceptance_q15_bucket_cfg.core.json": encode(program)}
    for name in ("workload.json", "objective.json", "cost_policy.json", "CONTRACT.json"):
        documents[name] = (output / "baseline_inputs" / name).read_bytes()
    identities = {}
    for name, data in documents.items():
        (output / name).write_bytes(data)
        identities[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    sources = dict(baseline["source_sha256"])
    for name in ("native_q15_bucket_guard.py", "test_native_q15_bucket_guard.py",
                 "native_q15_bucket_cfg.py", "test_native_q15_bucket_cfg.py", "build_native_q15_bucket_cfg.py"):
        sources[name] = hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
    blocks = program["functions"][0]["blocks"]
    ops = [item for block in blocks for item in block["ops"]]
    manifest = {
        "schema": "hepta.rsi.acceptance-q15-bucket-cfg-inputs.v1",
        "files": identities, "source_sha256": sources,
        "same_abi_and_function_name": True, "same_workload_bytes": True,
        "same_objective_bytes": True, "same_cost_policy_bytes": True, "same_contract_bytes": True,
        "operation_count": len(ops), "block_count": len(blocks), "select_count": 0,
        "operators": sorted({item["op"] for item in ops}),
        "case_counts": baseline["case_counts"], "accepted_cases": baseline["accepted_cases"],
        "leaf_factors": {str(bits): bits * FACTOR for bits in (8, 16, 32, 43)},
        "equivalence_argument": [
            "The eight raw-word domain predicates branch to the same overflow trap before all masks and early returns.",
            "In the valid domain the post-guard masks are identity and n*d is exact.",
            "When A<=n*d the original saturated gap is zero and the positive threshold rejects.",
            "Otherwise the gap subtraction is exact, and the four inclusive Q boundaries select the original kbar.",
            "Each bucket passes the constant kbar*(3*S*S/2), so the shared comparison preserves the original inequality."],
        "scope": "same-domain expression; no claim that the retained SMT timeout is resolved",
        "native_admitted": False, "native_executed": False,
        "independent_lowering_proved": False, "authorizes_adoption": False}
    (output / "SOURCE_MANIFEST.json").write_bytes(encode(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output), indent=2))

