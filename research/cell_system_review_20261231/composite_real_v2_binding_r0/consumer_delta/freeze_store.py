"""Freeze identities and mechanical cases before any new store replay."""
from datetime import datetime, timezone
import json
from pathlib import Path

from bundle_io import ROOT, FROZEN, build_bundles, digest, document, regular_bytes, write_new
from artifact_binding_v2 import FINAL_SCHEMA, require_v2_protocol


def main():
    if (FROZEN / "STORE_PROTOCOL.json").exists():
        raise ValueError("store protocol is already frozen")
    require_v2_protocol(document(regular_bytes(FROZEN / "QUALITY_PROTOCOL.json")))
    paths = sorted([*ROOT.glob("*.py"), *(ROOT / "source").glob("*.py")])
    sources = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in paths}
    runtime_names = {"bundle_io.py", "qualification.py", "research_store.py", "cold_consumer.py", "store_cli.py", "artifact_binding_v2.py"}
    bundle_pins = {name: value for name, value in sources.items() if name in runtime_names or name.startswith("source/")}
    bundles = build_bundles(bundle_pins)
    for kind, raw in bundles.items():
        with (FROZEN / (kind + ".bundle.json")).open("xb") as stream:
            stream.write(raw)
    quality_sha = digest(regular_bytes(FROZEN / "QUALITY_PROTOCOL.json"))
    eligible = dict(schema="hepta.composite-store.test-only-fixture.v1", test_only=True,
                    scientific_adoption=False, eligible=True,
                    target_bundle_id=digest(bundles["safe_composite"]), quality_protocol_sha256=quality_sha,
                    warning="FABRICATED MECHANICAL TRANSACTION INPUT; NOT SCIENTIFIC ACCEPTANCE")
    write_new(FROZEN / "TEST_ONLY_ELIGIBLE.json", eligible)
    write_new(FROZEN / "TEST_ONLY_REJECTED.json", dict(eligible, eligible=False))
    write_new(FROZEN / "FAKE_FINAL/FINAL_EXECUTION_DECISION.json", eligible)
    write_new(FROZEN / "FAILED_FINAL/FINAL_EXECUTION_DECISION.json", dict(
        schema="hepta.safe-gate.final-execution-decision.v1", status="NoUpdate", execution_succeeded=False,
        test_only=True, warning="FABRICATED NEGATIVE EXECUTION FIXTURE; NEVER AN ADOPTION"))
    write_new(FROZEN / "RAW_SCORE_ONLY/ADOPTION_RESULT.json", dict(
        status="OfflineCompositeAccepted", test_only=True,
        warning="FABRICATED RAW SCORE WITHOUT FINAL EXECUTION DECISION; MUST REJECT"))
    inputs = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in sorted(FROZEN.rglob("*.json"))}
    histories = json.loads(regular_bytes(FROZEN / "HISTORIES.json"))
    events = sum(len(row["observations"]) for row in histories)
    protocol = dict(schema="hepta.composite-research-store.protocol.v1",
        frozen_utc=datetime.now(timezone.utc).isoformat(), sources=sources, frozen_inputs=inputs,
        bundle_source_pins=bundle_pins, bundles={kind: digest(raw) for kind, raw in bundles.items()},
        quality_protocol_sha256=quality_sha, qualification_final_schema=FINAL_SCHEMA, max_history=8, maximum_state_bytes=524288,
        lock_timeout_seconds=10, platform_scope="cooperative Linux single-host owned directory",
        identity_semantics="explicit bundle kind and ordered original F32 artifacts; composite is not one weight edit",
        modes={"qualified_research": "only complete recovered V2 FINAL_EXECUTION_DECISION and its exact 18-member original set",
               "test_only": "separate fabricated fixture schema; no scientific acceptance"},
        final_evidence_policy="missing/failed/raw-score-only/changed final evidence rejects without state mutation",
        atomicity="flock; fsync pending; os.replace one state containing revision, bundles and receipt; directory fsync",
        history_policy="hard capacity; no request identity eviction; exact retries remain readable at capacity",
        crash_scope="pre-replace failure keeps old state; after-replace fsync failure needs same-operation reconciliation; not power-loss testing",
        cold_state_policy="initial and full ordinary-history replay per fresh process; no external checkpoint import",
        stale_consumer_policy="compare complete snapshot before and after replay; reject stale output",
        mechanical_cases=["parent cold", "missing final", "failed evaluation", "pre-replace fault",
            "test-only adopt", "safe cold", "exact retry", "conflicting operation", "stale revision",
            "wrong store", "stale consumer", "rollback", "parent cold restored", "late adoption retry",
            "rollback retry", "scientific mode rejects test fixture", "scientific failure", "raw score only",
            "two concurrent writers", "bounded history", "late retry at capacity", "modified bundle"],
        expected_cold_counts=dict(episodes=3 * len(histories), actual_model_initial=4 * len(histories),
            actual_model_observe=4 * events, actual_model_forecast=4 * len(histories), safety_calls=len(histories)),
        new_independent_samples=0, task_labels_read=False, scientific_adoptions_in_mechanical_run=0,
        production_model_modified=False, native_HeptaCell_or_NDU_ABI_integration=False,
        old_single_context_decision="NoUpdate", source_commit="565e0daa7b861b4f1d2f731a4bc57c58f8fe5570",
        NDU_contract_inspiration=dict(ref="0ac7f92c397b8d2d0935bd4eb447dfc5f411831c",
             path="research/ndu_rl_continuation_20270101/cell_integration/native_edit_store.py",
             git_blob="bab499e81b3851d9d52607a131328fe28a09251f", implementation_reused=False))
    write_new(FROZEN / "STORE_PROTOCOL.json", protocol)
    print(digest(regular_bytes(FROZEN / "STORE_PROTOCOL.json")))


if __name__ == "__main__":
    main()
