"""Actual online block execution with cold policy admission and complete costs."""

from dataclasses import asdict
import argparse
import json
import math
from pathlib import Path
import time

from .contract import digest
from .online_portfolio_analysis_v4 import analyze_online
from .online_portfolio_binding_v4 import load_bound_models, read_bound_frozen
from .online_portfolio_policy_v4 import ARMS
from .online_portfolio_study_v4 import OnlinePlanV4, validate_online_rows
from .sampled_branch_dataset_v3 import ANCESTOR_MANIFEST_SHA256
from .sampled_branch_worker_v3 import _cpu, _json, _sha, verify_source


SCHEMA = "hepta.online-portfolio.actual-invocation-row.v4"
MEDIA = {"image": "image.png", "audio": "audio.wav", "video": "video.gif", "text": "text.txt"}


def qualification_admission(path, pin, *, source_sha256, frozen_sha256):
    if path is None or pin is None or _sha(path) != pin:
        raise ValueError("Formal DEV requires the actual independently pinned bound qualification")
    receipt = json.loads(Path(path).read_text())
    if (receipt.get("schema") != "hepta.online-portfolio.bound-qualification.v4"
            or receipt.get("source_manifest_sha256") != source_sha256
            or receipt.get("FROZEN_BEFORE_DEV_sha256") != frozen_sha256
            or receipt.get("original_checkpoint_manifest_sha256") != ANCESTOR_MANIFEST_SHA256
            or receipt.get("unit_tests") != {"ran": 24, "failures": 0, "errors": 0, "skipped": 0, "success": True}
            or receipt.get("actual_bound_requests") != 160 or receipt.get("actual_bound_media_files") != 640
            or receipt.get("bound_failed_requests") != 0 or receipt.get("complete_archive_readback_verified") is not True
            or receipt.get("formal_DEV_accessed") is not False):
        raise ValueError("Formal admission cannot substitute static tests, a different source or an incomplete actual pipeline")
    return receipt


def verify_online_outputs(output, rows, cases, *, expected_profile_sha256, expected_policy_pins):
    from .budget_v3 import FEES, UNIT, ServiceBudget
    from .sampled_portfolio_runtime_v4 import TRAJECTORY_SCHEMA

    output = Path(output).resolve()
    cases = list(cases)
    validate_online_rows(rows, cases)
    totals = {"actual_requests": len(rows), "verified_media_files": 0, "failed_requests_retained": 0,
              "actual_query_count": 0}
    initial_bindings, blind_bindings, prefix_bindings = {}, {}, {}
    for row, case in zip(rows, cases):
        directory = output / "episodes" / case.case_id
        path = directory / "TRAJECTORY.json"
        if directory.is_symlink() or path.is_symlink() or _sha(path) != row["trajectory_sha256"]:
            raise ValueError("Actual trajectory path or byte identity changed")
        record = json.loads(path.read_text())
        audit_path = directory / "AUDIT_CLOSE.json"
        audit = json.loads(audit_path.read_text())
        if (_sha(audit_path) != row["audit_close_sha256"] or audit["trajectory_sha256"] != row["trajectory_sha256"]
                or record["schema"] != TRAJECTORY_SCHEMA or record["profile_sha256"] != expected_profile_sha256
                or digest(record["profile"]) != expected_profile_sha256 or record["source_id"] != case.source_id
                or record["strategy"] != case.arm or record["sampled_seed_plan"] != {**asdict(case.seeds),
                    "prefix_content_transitions": 1, "schema": "hepta.sampled-prefix-future-seed-plan.v3"}
                or record["public_selector_snapshot_sha256"] != expected_policy_pins[case.ancestor][case.arm]
                or digest(record["public_selector_snapshot"]) != expected_policy_pins[case.ancestor][case.arm]
                or record["input_sha256"] != row["expected_public_input_sha256"]
                or record["parameter_snapshot_sha256"] != record["public_selector_snapshot"]["expected_model_sha256"]):
            raise ValueError("An actual request changed its bound source, public policy, source ID or stream plan")
        if any(record.get(name + "_snapshot_unchanged") is not True for name in
                ("parameter", "auxiliary", "source", "model_execution", "observer", "public_selector")):
            raise ValueError("An executed request drifted outside the admitted immutable profile")
        budget = ServiceBudget(140)
        for event in record["events"]:
            if event["before"] != budget.receipt():
                raise ValueError("Broken service prefix")
            budget = budget.charge(event["action"])
            if (event["after"] != budget.receipt() or event["service_credits"] != FEES[event["action"]]
                    or event["service_cost"] != FEES[event["action"]] * UNIT
                    or not math.isclose(event["amount"], event["service_cost"] + event["physical_cost"], abs_tol=1e-13)):
                raise ValueError("Broken actual service/cost settlement")
        if (budget.phase != "delivered" or budget.receipt() != record["budget"]
                or not math.isclose(record["actual_cost"], math.fsum(e["amount"] for e in record["events"]), abs_tol=1e-13)
                or record["net_return"] != record["observed_utility"] - record["actual_cost"]):
            raise ValueError("Incomplete actual terminal population or ledger")
        for key in ("failure", "observed_utility", "service_cost", "service_only_return", "net_return", "artifact_sha256"):
            if row[key] != record[key]:
                raise ValueError("A row substituted an observed utility, failed result, fee or actual artifact")
        tariff = record["profile"]["physical_tariff"]
        cost = record["service_cost"] + tariff["cpu_second"] * row["invocation_cpu_seconds"] + tariff["wall_second"] * row["invocation_wall_seconds"]
        if (min(row["invocation_cpu_seconds"], row["invocation_wall_seconds"]) < 0
                or cost != row["full_invocation_cost"]
                or row["full_invocation_return"] != record["observed_utility"] - cost
                or row["net_with_audit_close"] != audit["net_with_audit_close"]
                or row["full_invocation_return"] > audit["net_with_audit_close"] + 1e-12):
            raise ValueError("Complete invocation charge omitted work or added the query diagnostic twice")
        if record["failure"] is None and set(record["artifact_sha256"]) != set(MEDIA):
            raise ValueError("A successful actual request omitted a required modality")
        for name, pin in record["artifact_sha256"].items():
            media = directory / "outputs" / MEDIA[name]
            if media.is_symlink() or _sha(media) != pin:
                raise ValueError("Actual output bytes changed")
            totals["verified_media_files"] += 1
        for trace in record["core_trace_files"]:
            if _sha(directory / trace["path"]) != trace["sha256"]:
                raise ValueError("Actual core trace bytes changed")
        if any(action["policy_head_executed"] or action["stochastic_draw"] for action in record["actions"]):
            raise ValueError("An unregistered actor head/draw entered a closed public policy")
        queries = record["public_queries"]
        expected_queries = int(case.arm not in {"stop0", "global_fixed"})
        if (record["failure"] is None and len(queries) != expected_queries) or len(queries) > expected_queries:
            raise ValueError("An actual policy hid or duplicated its live query")
        if (row["query_count"] != len(queries) or row["query_cpu_seconds"] != math.fsum(q["cpu_seconds"] for q in queries)
                or row["query_wall_seconds"] != math.fsum(q["wall_seconds"] for q in queries)):
            raise ValueError("Query diagnostics do not describe actual live invocations")
        if queries:
            query = queries[0]
            if (query["state_before_sha256"] != query["state_after_sha256"]
                    or query["rng_before_sha256"] != query["rng_after_sha256"] or query["service_credits"] != 0):
                raise ValueError("Live query changed state/RNG or concealed a different service tariff")
            if record["failure"] is None:
                source_key = (case.ancestor, case.source_id)
                if case.arm == "initial_public_q41":
                    binding = (query["feature_sha256"], query["choice"]["choice"], tuple(record["committed_actions"]))
                    if initial_bindings.setdefault(source_key, binding) != binding or query["action_index"] != 0:
                        raise ValueError("Initial planning read a later innovation or future draw")
                else:
                    if query["action_index"] != 1 or record["actions"][0]["selected_action"] != "shared":
                        raise ValueError("A continuation query skipped its own paid prefix")
                    prefix_key = (*source_key, case.prefix_draw)
                    bound = (record["actions"][0]["after_state_sha256"], query["state_before_sha256"])
                    if bound[0] != bound[1] or prefix_bindings.setdefault(prefix_key, bound) != bound:
                        raise ValueError("The shared prefix changed across paired arms or future draws")
                    if case.arm == "paid_prefix_input_history_q5":
                        binding = (query["feature_sha256"], query["choice"]["choice"])
                        if blind_bindings.setdefault(source_key, binding) != binding:
                            raise ValueError("The blind initial/history selector leaked prefix noise or future information")
                if [action["selected_action"] for action in record["actions"]] != record["committed_actions"]:
                    raise ValueError("A chosen complete schedule was changed after commitment")
        totals["failed_requests_retained"] += int(record["failure"] is not None)
        totals["actual_query_count"] += len(queries)
    return totals


def collect_online_block(checkpoint_manifest, frozen_path, frozen_sha256, parent_frozen_path,
                         source_manifest, source_sha256, output, *, index, integration=False,
                         qualification_path=None, qualification_sha256=None):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256)
    plan = OnlinePlanV4(integration)
    block, cases = plan.block(index)
    if not integration:
        qualification_admission(qualification_path, qualification_sha256,
                                source_sha256=source_sha256, frozen_sha256=frozen_sha256)
    elif qualification_path is not None or qualification_sha256 is not None:
        raise ValueError("Qualification uses its own separate population, not a formal gate bypass")
    import torch
    from .mechanism_data import batch
    from .model import tensor_digest
    from .runtime import TARIFF
    from .sampled_execution_contract_v3 import RestorationObserver
    from .sampled_portfolio_runtime_v4 import execute_portfolio
    from .sampled_random_streams_v3 import SampledSeedPlan

    torch.set_num_threads(1)
    models, policies, frozen, cold = load_bound_models(checkpoint_manifest, frozen_path, frozen_sha256,
        source_sha256=source_sha256, parent_frozen_path=parent_frozen_path)
    policy_pins = {label: value["policy_sha256"] for label, value in cold.items()}
    profile_sha = digest(frozen["runtime_profile"])
    output = Path(output).resolve(); output.mkdir(parents=True, exist_ok=False)
    _json(output / "PLAN.json", {"schema": SCHEMA, "source": source, "population": plan.declaration(), "block": block,
        "FROZEN_BEFORE_DEV_sha256": frozen_sha256, "source_manifest_sha256": source_sha256,
        "cold_policy_bindings": cold, "profile_sha256": profile_sha,
        "ordered_cases_sha256": digest([case.declaration() for case in cases]),
        "qualification_sha256": qualification_sha256, "actual_requests": len(cases)})
    data, rows, public_pins = {}, [], {}
    try:
        with (output / "ROWS.jsonl").open("x") as stream:
            for case in cases:
                if case.source_id not in data:
                    public, target = batch([case.source_id], case.source_namespace)
                    public = {key: value.double() if value.is_floating_point() else value for key, value in public.items()}
                    data[case.source_id] = (public, RestorationObserver(target, namespace=case.source_namespace, source_id=case.source_id))
                    public_pins[case.source_id] = tensor_digest(public)
                public, observer = data[case.source_id]
                directory = output / "episodes" / case.case_id
                invocation_wall, invocation_cpu = time.perf_counter(), _cpu()
                with torch.no_grad():
                    episode = execute_portfolio(models[case.ancestor], public, observer, directory,
                        selector=policies[case.ancestor][case.arm], seed=case.seeds.policy_seed, source_id=case.source_id,
                        sampled_seed_plan=SampledSeedPlan(**asdict(case.seeds)))
                elapsed_cpu, elapsed_wall = _cpu() - invocation_cpu, time.perf_counter() - invocation_wall
                record = episode.record
                cost = record["service_cost"] + TARIFF["cpu_second"] * elapsed_cpu + TARIFF["wall_second"] * elapsed_wall
                row = {"schema": SCHEMA, "case_id": case.case_id, "case": case.declaration(),
                    "expected_public_input_sha256": public_pins[case.source_id],
                    "trajectory_sha256": _sha(directory / "TRAJECTORY.json"), "audit_close_sha256": _sha(directory / "AUDIT_CLOSE.json"),
                    **{key: record[key] for key in ("artifact_sha256", "failure", "observed_utility", "service_cost",
                        "net_return", "net_with_audit_close", "service_only_return", "committed_actions")},
                    "invocation_cpu_seconds": elapsed_cpu, "invocation_wall_seconds": elapsed_wall,
                    "full_invocation_cost": cost, "full_invocation_return": record["observed_utility"] - cost,
                    "query_count": len(record["public_queries"]),
                    "query_cpu_seconds": math.fsum(q["cpu_seconds"] for q in record["public_queries"]),
                    "query_wall_seconds": math.fsum(q["wall_seconds"] for q in record["public_queries"]),
                    "query_cost_is_an_already_charged_subset": True}
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"); stream.flush(); rows.append(row)
        verification = verify_online_outputs(output, rows, cases, expected_profile_sha256=profile_sha, expected_policy_pins=policy_pins)
        if any(tensor_digest(model.state_dict()) != cold[name]["model_sha256"] for name, model in models.items()):
            raise ValueError("A frozen model changed during actual online evaluation")
        if any(digest(policy.snapshot()) != policy_pins[name][arm]
               for name, values in policies.items() for arm, policy in values.items()):
            raise ValueError("A frozen public head changed during actual evaluation")
        verify_source(source_manifest, source_sha256)
        read_bound_frozen(frozen_path, frozen_sha256, source_sha256=source_sha256, parent_frozen_path=parent_frozen_path)
        _json(output / "VERIFICATION.json", verification)
        if integration:
            _json(output / "QUALIFICATION_ANALYSIS.json", analyze_online(rows, plan))
        files = {str(path.relative_to(output)): _sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
        _json(output / "ALL_FILES.json", {"files": files})
        elapsed_cpu, elapsed_wall = _cpu() - started_cpu, time.perf_counter() - started
        service = math.fsum(row["service_cost"] for row in rows)
        seal = {"schema": "hepta.online-portfolio.actual-block-seal.v4", "source_manifest_sha256": source_sha256,
            "FROZEN_BEFORE_DEV_sha256": frozen_sha256, "block": block, "population": plan.declaration(), **verification,
            "all_files_sha256": _sha(output / "ALL_FILES.json"), "service_cost": service,
            "whole_process_cpu_seconds": elapsed_cpu, "whole_process_wall_seconds": elapsed_wall,
            "whole_process_cost": service + TARIFF["cpu_second"] * elapsed_cpu + TARIFF["wall_second"] * elapsed_wall,
            "cost_scope": "block_entry_through_inventory_including_cold_load_data_setup_and_verification",
            "nested_costs_are_not_disjoint": True, "formal_DEV_accessed": not integration}
        _json(output / "FINAL_SEAL.json", seal)
        return seal
    except BaseException as exc:
        _json(output / "ABORTED.json", {"type": type(exc).__name__, "error": str(exc),
            "completed_requested_rows": len(rows), "planned_requests": len(cases),
            "all_partial_files_preserved": True, "failed_requests_resampled": False})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checkpoint-manifest", "frozen", "parent-frozen", "source-manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--frozen-sha256", required=True); parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--index", required=True, type=int); parser.add_argument("--integration", action="store_true")
    parser.add_argument("--qualification", type=Path); parser.add_argument("--qualification-sha256")
    args = parser.parse_args()
    result = collect_online_block(args.checkpoint_manifest, args.frozen, args.frozen_sha256, args.parent_frozen,
        args.source_manifest, args.source_sha256, args.output, index=args.index, integration=args.integration,
        qualification_path=args.qualification, qualification_sha256=args.qualification_sha256)
    print(json.dumps(result, sort_keys=True), flush=True)
