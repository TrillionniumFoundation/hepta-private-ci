"""Targeted causal-clock regression; no model calls or real scoring labels."""
import argparse
import copy
import json
from pathlib import Path
import tempfile
import types

from freeze_decisions import HERE, sha, write
from .online_reconcile import reconcile
from .verify_online_semantics import synthetic_run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    leaf = HERE / "constrained_controller"
    previous_path = leaf / "online_timing_fix_v1/previous_online_reconcile.py"
    previous = previous_path.read_bytes()
    assert sha(previous) == "7f0f5e6c9e210f6a24bc62cd75ad35810e177c824c1213ff7c4e1f31eb88ed6f"
    old = '        need(previous_ticket_time <= ticket_time <= runtime["wall_seconds"], "ordered decision checkpoint clocks")'
    new = '        need(previous_ticket_time <= initial["dispatch_elapsed_task_seconds"] <= ticket_time <= runtime["wall_seconds"],\n             "causal initial/decision checkpoint clocks")'
    current = (leaf / "online_reconcile.py").read_bytes()
    assert previous.decode().count(old) == 1 and current.decode() == previous.decode().replace(old, new)
    checks = ["only the causal-clock admission guard changed from preserved reviewed source"]
    module = types.ModuleType("constrained_controller._preserved_online_reconcile")
    module.__package__ = "constrained_controller"
    exec(compile(previous, str(previous_path), "exec"), module.__dict__)
    with tempfile.TemporaryDirectory(prefix="ndu-online-clock-") as temporary:
        values, indexed, entries, gate_sha = synthetic_run(Path(temporary) / "artificial_runtime", "stop")
        assert reconcile(values, indexed, entries, gate_sha) == module.reconcile(values, indexed, entries, gate_sha)
        checks.append("valid 128-call/96-slot artificial serial run unchanged, including observed refinements")
        for label in ("ticket before its own initial dispatch", "next initial before previous durable ticket"):
            v, i, e = copy.deepcopy(values), copy.deepcopy(indexed), copy.deepcopy(entries)
            first_dispatch = i[0]["dispatch_elapsed_task_seconds"]
            first_ticket = v["POLICY_RUNS.json"]["policy_runs"][0]["decision_ticket"]
            if label == "ticket before its own initial dispatch":
                first_ticket["durable_checkpoint_elapsed_task_seconds"] = first_dispatch / 2
            else:
                i[2]["dispatch_elapsed_task_seconds"] = (first_dispatch + first_ticket["durable_checkpoint_elapsed_task_seconds"]) / 2
            # All prior checks pass, so this is a genuine missing-clock counterexample.
            module.reconcile(v, i, e, gate_sha)
            try:
                reconcile(v, i, e, gate_sha)
            except ValueError as error:
                assert str(error) == "causal initial/decision checkpoint clocks"
                checks.append("prior version admits and revised version rejects " + label)
            else:
                raise AssertionError("causal violation accepted: " + label)
    sources = [leaf / name for name in ("online_reconcile.py", "verify_online_timing.py", "verify_online_semantics.py")]
    sources += [HERE / "constrained_online_v1" / name for name in ("online_contract.py", "online_flow.py", "online_artifact_store.py")]
    write(args.out, {"schema": "hepta.ndu.raw-online-causal-clock-delta-verification.v1", "passed": True,
        "checks": checks, "check_count": len(checks), "previous_reconcile_sha256": sha(previous),
        "source_sha256": {str(path.relative_to(HERE)): sha(path.read_bytes()) for path in sources},
        "real_model_calls": 0, "real_scoring_targets_read": False, "synthetic_calls": 128,
        "earlier_27_checks_not_rerun": True, "earlier_receipts_preserved_with_their_exact_sources": True,
        "not_a_claim_of_independently_authenticated_timestamps_or_power_loss_durability": True})
    print(json.dumps({"passed": True, "checks": len(checks), "real_model_calls": 0, "real_scoring_targets_read": False}))


if __name__ == "__main__":
    main()
