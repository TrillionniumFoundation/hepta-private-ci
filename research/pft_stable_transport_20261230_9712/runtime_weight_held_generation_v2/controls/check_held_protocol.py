"""Fourteen wire controls plus ten concrete delivery-window controls; SOURCE_ONLY."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.worker_root)
    output = Path(args.output)
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError("CANONICAL_WORKER_SOURCE_REQUIRED")
    output.mkdir(mode=0o700, exist_ok=False)
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    report = {"schema": "hepta.weight.held-interface-controls.v1", "status": "entered",
        "controls": [], "helper_launches": 0, "native_calls": 0, "model_calls": 0,
        "geometry_queries": 0, "external_lease_claim": False,
        "scope": "Pure protocol plus fresh temporary filesystem; lifecycle object doubles are explicit"}
    try:
        from weight_runtime import pythia_held_wire as w
        from weight_runtime.errors import WeightError
        from weight_runtime.pythia_field_contract import blob_identity
        from weight_runtime.pythia_indexed12_held import merge_held_budget
        from weight_runtime.pythia_held_contract import BUDGET_SCHEMA
        from weight_runtime.pythia_indexed12_contract import COUNTER_KEYS
        from weight_runtime.pythia_held_router import PersistentIndexedRouter
        from weight_runtime.pythia_indexed12_held_loader import load_pythia_indexed12_held
        from weight_runtime.artifacts import ArtifactStore

        session = "1" * 64
        query = blob_identity(bytes(512))
        buffers = [{"argument": 0, "kind": "readbuf", "byte_length": 512,
                    "sha256": query["sha256"]},
                   {"argument": 1, "kind": "readbuf", "byte_length": 6272,
                    "sha256": w.BODY_PIN["sha256"]}]
        reply = {**w.envelope("reply", session), "ordinal": 1, "query": query,
            "body": dict(w.BODY_PIN), "native_u64_hex": "000000000000000c",
            "abi_status_u32": 0, "core_u32": 12, "elapsed_ns": "7", "buffers": buffers,
            "buffer_bytes_unchanged": True, "mappings_closed": True,
            "native_attempted": 1, "native_returned": 1,
            "reply_state": "reply_observed", "helper_terminal": False}

        def run(name, call, expected=None, expected_code=None):
            row = {"name": name, "returned": False, "pass": False}
            report["controls"].append(row)
            try:
                value = call()
                row.update(returned=True, value=value)
                if expected_code is not None or value != expected:
                    raise AssertionError("UNEXPECTED_RETURN")
            except WeightError as error:
                row["error"] = error.as_dict()
                if expected_code != error.code:
                    raise
            row["pass"] = True

        def accept(value):
            return w.validate_reply(value, session, 1, query, buffers)

        run("fresh_live_index_no_saved_expected", lambda: accept(reply),
            {"elapsed_ns": 7, "core_u32": 12, "route": 12, "reason": "cell_hit"})
        miss = {**reply, "native_u64_hex": "0000000000000000", "core_u32": 0}
        run("miss_zero", lambda: accept(miss),
            {"elapsed_ns": 7, "core_u32": 0, "route": 0, "reason": "miss"})
        domain = {**reply, "native_u64_hex": "0000000080000000", "core_u32": 0x80000000}
        run("domain_refusal_maps_parent_only", lambda: accept(domain),
            {"elapsed_ns": 7, "core_u32": 0x80000000, "route": 0,
             "reason": "invalid_query_domain_parent"})
        high = {**reply, "native_u64_hex": "000000010000000c", "abi_status_u32": 1}
        run("high_word_not_truncated", lambda: accept(high), expected_code="NATIVE_ABI_HIGH_WORD")
        invalid = {**reply, "native_u64_hex": "0000000080000001", "core_u32": 0x80000001}
        run("body_refusal_not_parent", lambda: accept(invalid), expected_code="NATIVE_CORE_ERROR")
        changed = copy.deepcopy(reply)
        changed["buffers"][0]["sha256"] = "2" * 64
        run("complete_readbuf_identity", lambda: accept(changed), expected_code="REPLY_READBUF")
        run("no_premature_terminal", lambda: accept({**reply, "helper_terminal": True}),
            expected_code="PREMATURE_TERMINAL_CLAIM")
        run("generation_fence", lambda: accept({**reply, "generation": "3"}),
            expected_code="WIRE_ENVELOPE")

        def finish_prefixes():
            out = []
            for n in (0, 1, 88):
                value = w.finish(session, n)
                w.validate_finish(w.decode_payload(w.encode_frame(value, "finish")[4:], "finish"),
                                  session, n)
                out.append(value["queries"])
            return out
        run("explicit_dynamic_finish_prefixes", finish_prefixes, [0, 1, 88])
        run("finish_count_mismatch", lambda: w.validate_finish(w.finish(session, 1), session, 2),
            expected_code="FINISH_COUNT")

        budget = {"schema": BUDGET_SCHEMA, "generation": "2", "binding_id": "3" * 64,
            "counts": {k: 0 for k in COUNTER_KEYS}, "poisoned": True,
            "held_state": "aborted", "helper_launch_attempted": False,
            "generation_finalized": False}
        run("sticky_abort_budget", lambda: merge_held_budget(budget, budget)["poisoned"], True)
        sealed = {**budget, "poisoned": False, "held_state": "sealed",
                  "helper_launch_attempted": True, "generation_finalized": True}
        sealed["counts"] = {k: 0 if k.startswith("parent_counterfactual") else 1 for k in COUNTER_KEYS}
        run("terminal_fence_conflict", lambda: merge_held_budget(budget, sealed),
            expected_code="HELD_RETAINED_FENCE_CONFLICT")

        class StorePathDouble:
            pass
        with tempfile.TemporaryDirectory(prefix="held-controls-", dir=output) as directory:
            store = StorePathDouble()
            store.root = Path(directory)
            (store.root / "indexed12-held-session-v1").mkdir(mode=0o700)
            config = {"profile": "pythia14m_indexed12_held_v1", "generation": "2",
                      "assets": {}, "worker_package_sha256": "4" * 64, "hepta_root": str(root)}
            run("existing_intent_blocks_before_model_import",
                lambda: load_pythia_indexed12_held(config, None, store),
                expected_code="HELD_RECOVERY_ONLY")
        router = object.__new__(PersistentIndexedRouter)
        router.state, router.poisoned, router.accepted = "live", False, False
        run("provisional_object_cannot_commit", lambda: router.prepare_acceptance([], {}, {}),
            expected_code="HELD_SEAL_STATE")
        from check_held_delivery import delivery_controls
        delivery_controls(output, run)
        if len(report["controls"]) != 24 or not all(x["pass"] for x in report["controls"]):
            raise AssertionError("CONTROL_ROSTER")
        if any(name == "torch" or name.startswith("hepta.") for name in sys.modules):
            raise AssertionError("FORBIDDEN_MODEL_OR_HELPER_IMPORT")
        report.update(status="controls_passed", planned=24, passed=24,
                      returned=sum(x["returned"] for x in report["controls"]))
    except BaseException as error:
        report.update(status="controls_failed", error={"type": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc()})
    raw = json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    if len(raw) > 262144:
        raise ValueError("CONTROL_OUTPUT_CAP")
    with (output / "CONTROLS.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if report["status"] == "controls_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
