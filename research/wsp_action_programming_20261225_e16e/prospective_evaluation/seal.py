from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import resource
import time
from common import document, pin, read, require, save, wire
from stream_adapter import LABELS, expand_laws, iter_records


def main():
    started = time.monotonic()
    root = Path(__file__).resolve().parent
    frozen = document(root / "SOURCE_FREEZE.json")
    result = document(root / "run1/RESULT.public.json")
    preparation = document(root / "FREEZE_RESULT.public.json")
    protocol = document(root / "PROTOCOL.json")
    require(result["completed"] and result["command_exit"] == 0, "QUALIFICATION_COMPLETE")
    for name, expected in frozen["own_sources"].items():
        read(root / name, expected)
    read(root / "SOURCE_FREEZE.json", result["source_freeze"])
    for folder, manifest in ((root.parent / "tail_risk_admission", "V1_SEAL.public.json"), (root.parent / "tail_risk_admission/v2", "PUBLICATION_ALLOWLIST.json")):
        for name, expected in document(folder / manifest)["files"].items():
            read(folder / name, expected)
    package_names = ("stream_adapter.py", "seal.py", "README.md")
    package_sources = {name: pin(read(root / name)) for name in package_names}
    save(root / "ADAPTER_SOURCE_FREEZE.json", dict(schema="four-policy-adapter-freeze.v1", frozen_at_UTC=datetime.now(timezone.utc).isoformat(), before_adapter_stream_qualification=True, sources=package_sources, core_source_freeze=result["source_freeze"], core_result=pin(read(root / "run1/RESULT.public.json"))))
    stream_path = root / "run1/EXACT_STREAM.private.jsonl.gz"
    read(stream_path, result["retained_stream"])
    receipts = document(root / "run1/WORLD_RECEIPTS.private.json")
    with gzip.open(stream_path, "rt", encoding="utf-8") as stream:
        for receipt in receipts:
            actions, pmfs = json.loads(next(stream)), json.loads(next(stream))
            require(actions["index"] == pmfs["index"] == receipt["index"] and actions["split"] == pmfs["split"] == receipt["split"], "STREAM_WORLD_BINDING")
            require(hashlib.sha256(wire(actions)).hexdigest() == receipt["action_sha256"] and hashlib.sha256(wire(pmfs["laws"])).hexdigest() == receipt["PMF_sha256"], "STREAM_RECEIPT_IDENTITY")
        require(next(stream, None) is None, "STREAM_TRAILING_RECORD")
    adapted, comparisons = 0, 0
    for record in iter_records(stream_path):
        require(record["index"] == adapted and record["split"] == receipts[adapted]["split"], "ADAPTER_BINDING")
        for policies in record["laws"].values():
            require(set(policies) == set(LABELS), "ADAPTER_POLICY_SET")
            comparisons += len(policies)
        adapted += 1
    require(adapted == 512 and comparisons == 4096, "ADAPTER_COMPLETE")
    invalid = {law: dict(distributions=[dict(payoff=[], mean="0", calls="1", fees="0", completion="0")], aliases={label: 0 for label in LABELS}) for law in ("learned", "independent")}
    invalid["learned"]["aliases"][LABELS[0]] = True
    try:
        expand_laws(invalid)
    except ValueError as error:
        require(str(error) == "DISTRIBUTION_ALIAS", "ALIAS_REJECTION_REASON")
    else:
        raise ValueError("BOOLEAN_ALIAS_NOT_REJECTED")
    attempts = [json.loads(line) for line in read(root / "ATTEMPTS.public.jsonl").splitlines()]
    require(len(attempts) == 1 and attempts[0]["command_exit"] == 0, "QUALIFICATION_LEDGER")
    public_names = ["PROTOCOL.json", "common.py", "engine.py", "freeze.py", "run.py", "stream_adapter.py", "seal.py", "README.md", "SOURCE_FREEZE.json", "ADAPTER_SOURCE_FREEZE.json", "FREEZE_RESULT.public.json", "ATTEMPTS.public.jsonl", "run1/RESULT.public.json", "run1/PROGRESS.public.jsonl"]
    public = {name: read(root / name) for name in public_names}
    for body in public.values():
        text = body.decode()
        require(all(prefix not in text for prefix in ("/" + "workspace/", "/" + "home/", "/" + "tmp/")), "PUBLIC_SANITIZATION")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    static_cpu, static_wall = usage.ru_utime + usage.ru_stime, time.monotonic() - started
    total_cpu = preparation["CPU_seconds"] + sum(row["CPU_seconds"] for row in attempts) + static_cpu
    total_wall = preparation["wall_seconds"] + sum(row["wall_seconds"] for row in attempts) + static_wall
    require(total_cpu <= 600 and total_wall <= 900, "FINAL_BUDGET")
    counts = result["counts"]
    projections = {str(total): dict(evaluator_CPU_hours=result["measured_evaluator_CPU_seconds"] * total / 512 / 3600, whole_qualification_run_linear_CPU_hours=result["CPU_seconds"] * total / 512 / 3600, historical15_label_CPU_hours=result["historical_15_label_CPU_seconds"] * total / 512 / 3600) for total in (56234, 68550, 128374, 320568)}
    summary = dict(schema="four-policy-qualification-summary.v1", completed=True, command_exit=0, original_worlds=512, laws=2, policies=list(LABELS), original_graph_bytes_equal=True, Actor_word_mismatches=0, hidden_parent_hash_mismatches=0, action_mismatches=0, exact_PMF_mismatches=0, counts=counts, adapter_records=adapted, adapter_policy_queries=comparisons, invalid_boolean_alias_rejected=True, adapter_does_not_recompute_PMFS=True, measured_evaluator_CPU_seconds=result["measured_evaluator_CPU_seconds"], CPU_seconds_per_world=result["measured_CPU_seconds_per_world"], worlds_per_CPU_second=result["measured_worlds_per_CPU_second"], projections=projections, projection_scope=protocol["cost_scope"], new_scientific_worlds=0, new_entropy=0, new_training_steps=0, new_cloud_dispatches=0, current_population_qualification=False, production_adoption=False, primary_family_unchanged=True, sealed_tail_versions_unchanged=True, core_source_freeze=result["source_freeze"], core_result=pin(public["run1/RESULT.public.json"]), retained_private_stream=result["retained_stream"])
    ledger = dict(schema="four-policy-cost-ledger.v1", completed=True, command_exit=0, preparation_CPU_seconds=preparation["CPU_seconds"], qualification_CPU_seconds=sum(row["CPU_seconds"] for row in attempts), adapter_and_static_CPU_seconds=static_cpu, full_measured_CPU_seconds=total_cpu, preparation_wall_seconds=preparation["wall_seconds"], qualification_wall_seconds=sum(row["wall_seconds"] for row in attempts), adapter_and_static_wall_seconds=static_wall, full_execution_wall_seconds=total_wall, evaluator_stage_CPU_seconds=result["measured_evaluator_CPU_seconds"], non_evaluator_qualification_CPU_seconds=result["CPU_seconds"] - result["measured_evaluator_CPU_seconds"], phases=result["phase_CPU_seconds"], attempts=len(attempts), failed_qualification_attempts=sum(row["command_exit"] != 0 for row in attempts), peak_rss_kib=result["peak_rss_kib"], exact_stream_compressed_bytes=result["retained_stream"]["bytes"], exact_stream_logical_bytes=result["logical_stream_bytes"], exact_PMF_computations=counts["exact_unique_PMF_computations"], PMF_aliases=counts["whole_action_PMF_aliases"], scope="Measured freeze, qualification, adapter and static Python processes; source inspection/editing overhead not benchmarked; population-gate reducer and future sampling/provider overhead excluded", no_new_worlds=True, no_cloud_dispatch=True)
    allowlist = dict(schema="four-policy-evaluator-allowlist.v1", policies=list(LABELS), original_checkpoint=protocol["model"], zero159=dict(bytes=1272, sha256=hashlib.sha256(bytes(1272)).hexdigest()), candidates=protocol["candidate_pins"], laws=protocol["laws"], fixture_worlds=512, core_source_freeze=result["source_freeze"], adapter_source_freeze=pin(public["ADAPTER_SOURCE_FREEZE.json"]), role="Exact replay evaluator; no parameter admission or population/production approval")
    for name, value in (("QUALIFICATION_SUMMARY.json", summary), ("COST_LEDGER.public.json", ledger), ("ALLOWLIST.public.json", allowlist)):
        save(root / name, value)
        public[name] = read(root / name)
    inventory = dict(schema="four-policy-publication-allowlist.v1", files={name: pin(body) for name, body in public.items()}, scope="Sources, identities and aggregates only", excludes=["input descriptor", "exact private PMF/action stream", "per-world private receipts", "private failure traces"], new_science_dispatched=False)
    save(root / "PUBLICATION_ALLOWLIST.json", inventory)
    seal = dict(schema="four-policy-qualification-seal.v1", completed=True, command_exit=0, publication_allowlist=pin(read(root / "PUBLICATION_ALLOWLIST.json")), summary=pin(public["QUALIFICATION_SUMMARY.json"]), costs=pin(public["COST_LEDGER.public.json"]), immutable_from_this_seal=True, full_measured_CPU_seconds=total_cpu, full_execution_wall_seconds=total_wall, new_scientific_worlds=0, new_cloud_dispatches=0)
    save(root / "QUALIFICATION_SEAL.json", seal)
    print(json.dumps(dict(completed=True, command_exit=0, full_measured_CPU_seconds=total_cpu, full_execution_wall_seconds=total_wall, adapter_CPU_seconds=static_cpu, adapter_records=adapted, projections=projections, seal=pin(read(root / "QUALIFICATION_SEAL.json"))), sort_keys=True))


if __name__ == "__main__":
    main()
