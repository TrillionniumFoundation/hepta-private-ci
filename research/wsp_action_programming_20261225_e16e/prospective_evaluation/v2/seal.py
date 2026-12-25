import gzip
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from common import document, pin, read, require, save, wire


def main():
    started = time.monotonic()
    result = document(ROOT / "run1/RESULT.public.json")
    frozen = document(ROOT / "run1/SOURCE_FREEZE.json", result["source_freeze"])
    require(result["completed"] and result["command_exit"] == 0, "COMPLETE_QUALIFICATION")
    for name, expected in frozen["source_pins"].items():
        read(ROOT / name, expected)
    parent_seal = document(ROOT.parent / "QUALIFICATION_SEAL.json", frozen["parent_seal"])
    parent_inventory = document(ROOT.parent / "PUBLICATION_ALLOWLIST.json", parent_seal["publication_allowlist"])
    for name, expected in parent_inventory["files"].items():
        read(ROOT.parent / name, expected)
    traces = document(ROOT / "run1/REACHED_TRACES.private.json.gz")
    read(ROOT / "run1/EXACT_STREAM.private.jsonl.gz", result["retained_stream"])
    policies = tuple(document(ROOT / "PROTOCOL.json")["labels"])
    records = 0
    with gzip.open(ROOT / "run1/EXACT_STREAM.private.jsonl.gz", "rt", encoding="utf-8") as stream:
        for receipt, line in zip(traces, stream, strict=True):
            record = json.loads(line)
            require(record["index"] == records == receipt["index"] and record["split"] == receipt["split"], "STREAM_ORDER")
            require(hashlib.sha256(wire(record)).hexdigest() == receipt["record_sha256"] and hashlib.sha256(wire(receipt["reached_decisions"])).hexdigest() == record["reached_decisions_sha256"], "STREAM_TRACE_IDENTITY")
            require(set(record["laws"]) == {"learned", "independent"}, "LAWS")
            for law in record["laws"].values():
                require(set(law) == set(policies), "FOUR_POLICY_RECORD")
                require(all(set(value) == {"payoff", "mean", "calls", "fees", "completion"} for value in law.values()), "EXACT_SCHEMA")
            records += 1
    require(records == 512, "STREAM_COMPLETE")
    attempts = [json.loads(line) for line in read(ROOT / "ATTEMPTS.public.jsonl").splitlines()]
    precheck = document(ROOT / "PRECHECK.public.json")
    names = ["PROTOCOL.json", "lazy.py", "run.py", "README.md", "seal.py", "PRECHECK.public.json", "ATTEMPTS.public.jsonl", "run1/SOURCE_FREEZE.json", "run1/SOURCE_SNAPSHOT.json.gz", "run1/RESULT.public.json", "run1/PROGRESS.public.jsonl"]
    public = {name: read(ROOT / name) for name in names}
    for name, body in public.items():
        text = (gzip.decompress(body) if name.endswith(".gz") else body).decode()
        require(all(prefix not in text for prefix in ("/" + "workspace/", "/" + "home/", "/" + "tmp/")), "PUBLIC_PATH_SANITIZATION")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    static_cpu, static_wall = usage.ru_utime + usage.ru_stime, time.monotonic() - started
    total_cpu = precheck["CPU_seconds"] + sum(row["CPU_seconds"] for row in attempts) + static_cpu
    total_wall = precheck["wall_seconds"] + sum(row["wall_seconds"] for row in attempts) + static_wall
    require(total_cpu <= 600 and total_wall <= 900, "BUDGET")
    counts = dict(result["counts"])
    counts["zero_probability_branches_excluded"] = counts.get("zero_probability_branches_excluded", 0)
    require(counts["raw_selected_outcome_branches"] - counts["positive_branches_constructed"] == counts["zero_probability_branches_excluded"] == counts["reference_zero_branches"], "ZERO_EXCLUSION_ACCOUNTING")
    summary = dict(schema="reachable-four-policy-summary.v2", completed=True, command_exit=0, worlds=records, laws=2, policies=list(policies), counts=counts, exact_PMF_mismatches=0, action_mismatches=0, posterior_word_mismatches=0, edge_probability_or_fee_mismatches=0, Actor_word_mismatches=0, runtime_full_graphs=0, whole_vector_or_first_divergence_PMF_reuse=False, evaluator_CPU_seconds=result["measured_evaluator_CPU_seconds"], CPU_seconds_per_world=result["CPU_seconds_per_world"], maximum_physical_states=result["maximum_physical_states_per_world"], maximum_augmented_states=result["maximum_augmented_states_per_world"], phase_CPU_seconds=result["phase_CPU_seconds"], detail_phases_nested_not_additive=True, projections={str(total): result["measured_evaluator_CPU_seconds"] * total / 512 / 3600 for total in (56234, 68550, 131072, 128374, 320568)}, projection_units="CPU hours; evaluator only, excluding sampler/provider/population reducer", all_publication_records_flat_gate_schema=True, parent_v1_unchanged=True, current_population_qualification=False, production_adoption=False, new_scientific_worlds=0, new_entropy=0, new_training_steps=0, new_cloud_dispatches=0, source_freeze=result["source_freeze"], result=pin(public["run1/RESULT.public.json"]), private_stream=result["retained_stream"])
    ledger = dict(schema="reachable-four-policy-costs.v2", completed=True, command_exit=0, precheck_CPU_seconds=precheck["CPU_seconds"], qualification_CPU_seconds=sum(row["CPU_seconds"] for row in attempts), static_seal_CPU_seconds=static_cpu, total_v2_measured_CPU_seconds=total_cpu, total_v2_execution_wall_seconds=total_wall, preserved_v1_measured_CPU_seconds=parent_seal["full_measured_CPU_seconds"], combined_v1_v2_measured_CPU_seconds=parent_seal["full_measured_CPU_seconds"] + total_cpu, attempts=len(attempts), failed_attempts=sum(row["command_exit"] != 0 for row in attempts), evaluator_CPU_seconds=result["measured_evaluator_CPU_seconds"], peak_rss_kib=result["peak_rss_kib"], retained_stream_compressed_bytes=result["retained_stream"]["bytes"], measurement_scope="Measured Python precheck, qualification and seal; source inspection/editing overhead not benchmarked; no population-gate execution included")
    allowlist = document(ROOT.parent / "ALLOWLIST.public.json")
    allowlist.update(schema="reachable-four-policy-allowlist.v2", parent_seal=frozen["parent_seal"], lazy_source_freeze=result["source_freeze"], role="Exact positive-occupancy evaluator on four fixed policies; no statistical or production admission")
    for name, value in (("QUALIFICATION_SUMMARY.json", summary), ("COST_LEDGER.public.json", ledger), ("ALLOWLIST.public.json", allowlist)):
        save(ROOT / name, value)
        public[name] = read(ROOT / name)
    save(ROOT / "PUBLICATION_ALLOWLIST.json", dict(schema="reachable-four-policy-publication.v2", files={name: pin(body) for name, body in public.items()}, scope="Source, source/input hashes and aggregates only", private_stream_and_reached_traces_excluded=True))
    seal = dict(schema="reachable-four-policy-seal.v2", completed=True, command_exit=0, publication_allowlist=pin(read(ROOT / "PUBLICATION_ALLOWLIST.json")), summary=pin(public["QUALIFICATION_SUMMARY.json"]), costs=pin(public["COST_LEDGER.public.json"]), immutable_from_this_seal=True, total_measured_CPU_seconds=total_cpu, total_execution_wall_seconds=total_wall, parent_v1_unchanged=True)
    save(ROOT / "QUALIFICATION_SEAL.json", seal)
    print(json.dumps(dict(completed=True, command_exit=0, total_measured_CPU_seconds=total_cpu, static_CPU_seconds=static_cpu, total_execution_wall_seconds=total_wall, seal=pin(read(ROOT / "QUALIFICATION_SEAL.json"))), sort_keys=True))


if __name__ == "__main__":
    main()
