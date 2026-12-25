"""Aggregate already audited saved scalar results; no model, graph, or optimization."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import time

import controller_common as c
from seal_construct import verify_job


def exact(value):
    c.need(type(value) is str and 0 < len(value) <= 10000, "saved exact scalar")
    q = F(value)
    c.need(str(q) == value and abs(q.numerator).bit_length() <= 16384 and
           q.denominator.bit_length() <= 16384, "saved scalar identity and bit cap")
    return q


def enc(value):
    if type(value) is F:
        return str(value)
    if type(value) is dict:
        return {k: enc(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [enc(x) for x in value]
    return value


def groups(cases):
    out = {"all": cases}
    for field in ("group", "split"):
        for value in sorted({x[field] for x in cases}):
            out[field + ":" + value] = [x for x in cases if x[field] == value]
    return out


def summaries(rows):
    result = {}
    for name, selected in groups(rows).items():
        report = {"worlds": len(selected), "audit_outcomes": dict(Counter(x["outcome"] for x in selected)),
                  "candidate_outcomes": dict(Counter(x.get("candidate_outcome", "MISSING")
                                                      for x in selected)), "laws": {}}
        for law in ("learned", "independent"):
            data = [x["laws"][law] for x in selected if x["outcome"] == "AUDITED"]
            chosen = [x for x in data if x["chosen"] is not None]
            law_report = {"audited_worlds": len(data), "feasible_candidates": len(chosen),
                          "root_gate_worlds": sum(x["root_gate"] for x in data),
                          "complete_axis_has_feasible_candidate": len(chosen) == len(selected)}
            if chosen:
                def average(key, source="chosen"):
                    return sum((exact(x[source][key]) if source else exact(x[key])
                                for x in chosen), F(0)) / len(chosen)
                law_report.update(
                    mean_task_payoff=average("mean"), mean_CVaR95=average("cvar"),
                    mean_terminal_control_calls=average("control_calls"),
                    mean_fractional_control_draws=average("fractional_control_draws"),
                    mean_C_relative_first_change_probability=average("C_relative_first_change_probability"),
                    mean_fixed_C_decision_calls=average("fixed_C_calls", None),
                    mean_continuation_count=average("continuation_count", None),
                    mean_task_fee=average("expected_task_fee", None),
                    comparisons={})
                for baseline in ("e6", "r3", "C"):
                    changes = [x["chosen"]["comparisons"][baseline] for x in chosen]
                    gains = [exact(x["mean_delta"]) for x in changes]
                    risks = [exact(x["cvar_delta"]) for x in changes]
                    controls = [exact(x["chosen"]["control_calls"]) for x in chosen]
                    ceilings = [g / call for g, call in zip(gains, controls) if call > 0]
                    costless_bad = any(call == 0 and g < 0 for g, call in zip(gains, controls))
                    law_report["comparisons"][baseline] = dict(
                        positive_roots=sum(g > 0 for g in gains), negative_roots=sum(g < 0 for g in gains),
                        zero_roots=sum(g == 0 for g in gains), mean_root_gain=sum(gains, F(0))/len(gains),
                        worst_root_gain=min(gains), CVaR95_better_roots=sum(r < 0 for r in risks),
                        CVaR95_worse_roots=sum(r > 0 for r in risks), CVaR95_equal_roots=sum(r == 0 for r in risks),
                        mean_CVaR95_delta=sum(risks, F(0))/len(risks),
                        pooled_break_even_per_terminal_control_call=(
                            sum(gains, F(0))/sum(controls, F(0)) if sum(controls, F(0)) else None),
                        all_root_common_price_ceiling=(None if costless_bad or not ceilings else min(ceilings)),
                        costless_negative_root_exists=costless_bad,
                        metric_denominator_is_feasible_candidate_worlds=len(chosen))
            report["laws"][law] = law_report
        result[name] = report
    return result


def main(args):
    start, cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    source_raw = c.read(root / "SOURCE_MANIFEST_FROZEN.json", 1 << 20)
    source_manifest = c.unique(source_raw)
    for row in source_manifest["files"]:
        c.read(root / row["name"], 1 << 20, row)
    _metadata, cases = c.load_master(Path(args.master))
    seal_raw = c.read(Path(args.seal), 4 << 20)
    seal = c.unique(seal_raw)
    c.need(seal["event"] == c.EVENT and seal["all_305_cases_sealed"] is True and
           seal["unknown_jobs"] == [] and [x["index"] for x in seal["cases"]] == list(range(305)),
           "same complete original candidate seal")
    prepared_raw = c.read(Path(args.prepared), 1 << 20)
    prepared = c.unique(prepared_raw)
    receipt_raw = c.read(Path(args.receipts), 1 << 20)
    receipt_index = c.unique(receipt_raw)
    c.need(prepared["schema"] == "fixed-c-prepared-batches-v2" and prepared["phase"] == "audit" and
           prepared["event"] == c.EVENT and prepared["source_manifest"] == c.pin(source_raw) and
           prepared["global_seal"] == c.pin(seal_raw) and len(prepared["batches"]) == 20 and
           receipt_index["schema"] == "fixed-c-formal-receipt-index-v2" and
           receipt_index["event"] == c.EVENT and receipt_index["phase"] == "audit" and
           receipt_index["prepared_index"] == c.pin(prepared_raw) and
           [x["batch_index"] for x in receipt_index["batches"]] == list(range(20)),
           "fixed audited batch receipt axis")
    rows, bindings, jobs = [], [], set()
    work_counts = Counter()
    for index, (item, prepared_batch) in enumerate(zip(receipt_index["batches"], prepared["batches"])):
        c.need(time.monotonic()-start <= 90 and time.process_time()-cpu <= 60,
               "aggregation bounded saved-data budget")
        c.need(prepared_batch["batch_index"] == index, "audit preparation order")
        raw, docs, binding = verify_job(item, prepared_batch, source_manifest, "audit")
        c.need(binding["job_id"] not in jobs, "unique audit dispatch identity")
        jobs.add(binding["job_id"])
        report, decoded = c.read_case_archive(raw["result"], index,
                                              cases[index*16:min(305, (index+1)*16)])
        c.need(report["phase"] == "audit" and report["request_id"] == prepared_batch["request_id"] and
               report["batch_input"] == prepared_batch["batch"] and
               report["entry_sha256"] == source_manifest["entry"]["sha256"] and
               report["modules"] == source_manifest["modules"] and
               report["runtime_identity_sha256"] == binding["runtime_identity_sha256"] and
               report["input_attestation_sha256"] == binding["before_attestation_sha256"] and
               report["resources_sha256"] == binding["resources_sha256"],
               "audit child source and formal receipt chain")
        c.need(report["global_release"] == {
            "global_seal": c.pin(seal_raw), "candidate_artifact": seal["batches"][index]["artifact"],
            "all_case_byte_pins_verified_before_law_read": True}, "same pre-evaluation sealed candidates")
        c.need(all(x["permitted"] is True for x in report["source_open_audit"]) and
               all(report["counts"][k] == 0 for k in ("Actor", "Bellman_max_DP", "new_worlds")),
               "audit scope")
        for k, value in report["counts"].items():
            c.need(type(value) is int and value >= 0, "exact work counter")
            work_counts[k] += value
        for (_record, value, expanded_pin), case in zip(decoded, cases[index*16:min(305, (index+1)*16)]):
            c.need(value["group"] == case["group"] and value["split"] == case["split"],
                   "original group and split; no filtered world selection")
            if value["outcome"] == "AUDITED":
                c.need(value["candidate_outcome"] == seal["cases"][case["index"]]["record"]["outcome"] and
                       value["extra_price"] == "0" and value["production_NDU"] is False and
                       value["all_state_gate_claim"] is False and
                       value["independent_law_used_for_construction"] is False,
                       "frozen candidate and qualified audit scope")
            rows.append(value)
        bindings.append(binding)
    c.need([x["index"] for x in rows] == list(range(305)), "complete report axis")
    summaries_by_group = summaries(rows)
    all_optimal = seal["all_305_optimal"]
    all_audited = all(x["outcome"] == "AUDITED" for x in rows)
    gate = all_optimal and all_audited and all(x["root_gate"] for x in rows)
    for split in ("iid", "ood"):
        for law in ("learned", "independent"):
            for baseline in ("e6", "r3"):
                subgroup = summaries_by_group.get("split:" + split, {})
                comp = subgroup.get("laws", {}).get(law, {}).get("comparisons", {}).get(baseline)
                gate = gate and comp is not None and comp["mean_root_gain"] > 0
    output = Path(args.output)
    c.need(output.is_absolute() and not output.exists(), "new immutable aggregate directory")
    output.mkdir(mode=0o700)
    result = dict(schema="fixed-c-terminal-305-result-v2", event=c.EVENT,
                  complete_formal_audit_axis=True, actual_worlds=305,
                  all_candidates_optimal=all_optimal, all_worlds_audited=all_audited,
                  frozen_root_research_gate=bool(gate), production_NDU_qualified=False,
                  original_196_weight_equivalence=False, extra_price=F(0),
                  all_state_nonregression_claim=False, fixed_C_information_policy=True,
                  new_control_capacity="terminal-cell retention probability; at most one fractional own cell",
                  source_manifest=c.pin(source_raw), candidate_global_seal=c.pin(seal_raw),
                  audit_prepared_index=c.pin(prepared_raw), audit_receipt_index=c.pin(receipt_raw),
                  summaries=summaries_by_group, work_counts=dict(work_counts), formal_bindings=bindings,
                  missing_external_price=True, original_NDU_objective_not_instantiated=True,
                  aggregation_CPU_seconds=time.process_time()-cpu,
                  aggregation_wall_seconds=time.monotonic()-start,
                  controller_new_Actor=0, controller_new_DP=0, controller_new_LP=0)
    raw = c.jb(enc(result))
    c.need(len(raw) <= 4 << 20, "aggregate output cap")
    c.create(output / "RESULT.json", raw)
    print(json.dumps({"result": c.pin(raw), "frozen_root_research_gate": bool(gate),
                      "production_NDU_qualified": False}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--master", required=True)
    p.add_argument("--seal", required=True)
    p.add_argument("--prepared", required=True)
    p.add_argument("--receipts", required=True)
    p.add_argument("--output", required=True)
    main(p.parse_args())
