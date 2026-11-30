"""Re-derive the same old 32 TRAIN and 10 purged historical input rows.

This validates the supplied immutable historical snapshot. It does not replay
original live source-prefix files and never labels these rows prospective.
"""
import hashlib
from original.dataset import rows_for_training
from original.integrity import digest
from original.resident_row_accounting import row_id

def split_rows(dataset, job, current, parent):
    if len(dataset.get("samples",[]))!=512:
        raise ValueError("original full512 population required")
    for record in (current,parent):
        if digest({k:v for k,v in record.items() if k!="candidate_id"})!=record["candidate_id"]:
            raise ValueError("complete original candidate commitment")
    if job["window"]!=current["window"] or dataset["frozen_at_ms"]!=job["window"]["training_end_ms"]:
        raise ValueError("original frozen cutoff")
    rows,_=rows_for_training(dataset,job["window"])
    primary={row_id(r):r for r in rows if r["horizon_sec"]==300}
    samples={s["sample_id"]:s for s in dataset["samples"]}
    if len(primary)!=512 or len(samples)!=512:
        raise ValueError("original distinct primary source population")
    intervals={}
    for key,row in primary.items():
        sample=samples[row["sample_id"]];history=sample["input_snapshot"]["quotes"]
        if (digest(sample["input_snapshot"])!=sample["sample_id"] or
            any(q["known_at_ms"]>sample["known_at_ms"] or q["t"]>sample["anchor_ms"] for q in history) or
            any(not 0<b["t"]-a["t"]<=30000 for a,b in zip(history,history[1:]))):
            raise ValueError("original causal/gap identity")
        intervals[key]=(history[0]["t"],sample["outcome_receipts"][0]["available_at_ms"])
    wanted=current["row_accounting"]["applied_row_ids"]
    if len(wanted)!=32 or len(set(wanted))!=32 or set(wanted)!=set(job["training_row_ids"]):
        raise ValueError("original32 applied price row IDs")
    if [r["training_row_id"] for r in current["final_price_raw_forward_receipts"]]!=wanted:
        raise ValueError("original measurement ordering")
    for key,old,new in zip(wanted,current["parent_price_forward_receipts"],current["final_price_raw_forward_receipts"]):
        row=primary[key]
        if (new["target_class"]!=row["target_class"] or new["price_input_id"]!=digest(row["state"])
            or old["price_input_id"]!=new["price_input_id"] or
            old["price_input_profile"]!="LEGACY_RAW_CAUSAL_QUOTES_V1" or
            new["price_input_profile"]!="LEGACY_RAW_CAUSAL_QUOTES_V1"):
            raise ValueError("paired original source and labels")
    used=set(wanted); bounds=[intervals[k] for k in wanted]
    unused=[k for k in primary if k not in used]
    purged=[k for k in unused if all(intervals[k][1]<a or b<intervals[k][0] for a,b in bounds)]
    prospective=[k for k in unused if intervals[k][0]>max(b for _,b in bounds)]
    if len(purged)!=10 or prospective:
        raise ValueError("original10 historical purge and zero prospective scope")
    return [primary[k] for k in wanted],[primary[k] for k in purged],dict(
        training_ids=list(wanted),purged_historical_ids=purged,
        prospective_ids=prospective,source_prefix_files_replayed=False,
        full_original_population=512,overlapping_unused_rows=len(unused)-len(purged),
        stochastic_independence_claimed=False)
