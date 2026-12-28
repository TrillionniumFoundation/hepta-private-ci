"""Original shared-cost rows, never an implicit zero for missing prior work."""
from bindings import require,pinned,decode

def admitted(config,references):
    raw=decode(pinned(config["prior_shared_cost_projection"],4*1048576))
    expected=config["prior_shared_science_receipts"]
    require(type(expected) is list and 0<len(expected)<=64,
            "explicit complete prior scientific receipts, not missing-as-zero")
    require(raw["schema"]=="hepta.learn.har.a4-prior-shared-costs.v3"
            and raw["original_receipts"]==expected,
            "same root-reviewed original shared receipt list")
    require(type(raw["phases"]) is list and len(raw["phases"])==len(expected),
            "one original normalized phase per retained receipt")
    hashes=[]
    for original in expected:
        pinned(original,128*1048576)
        hashes.append(original["sha256"])
    require(len(set(hashes))==len(hashes),"no repeated prior shared receipt")
    seen=set()
    for record in raw["phases"]:
        references["ledger_schema"].validate_phase(record)
        require(record["category"]=="shared_science" and record["status"]=="COMPLETE"
                and record["finished_ns"]==record["observed_through_ns"]
                and record["receipt_sha256"] in hashes
                and record["receipt_sha256"] not in seen,
                "known original shared terminal, not an unresolved or duplicate row")
        seen.add(record["receipt_sha256"])
    require(seen==set(hashes)
            and {"build","prepare_data"}<=set(r["stage"] for r in raw["phases"]),
            "actual scientific build and original data preparation are included")
    report=references["cost_ledger"].audit(raw["phases"])
    shared=report["shared_scientific_cost"]
    require(type(shared["active_ns"]) is int and not shared["unresolved_phases"],
            "unknown prior active cost forbids first scientific admission")
    # Original projections remain offline structural inputs. The separately
    # reviewed exact GO binds their bytes; this helper creates no runtime fact.
    for original in config["prior_engineering_receipts"]:
        pinned(original,128*1048576)
    return {"projection":config["prior_shared_cost_projection"],"original_receipts":expected,
            "records":raw["phases"],"active_ns":shared["active_ns"],
            "original_report":report,"caller_owned_projection_not_runtime_authority":True}
