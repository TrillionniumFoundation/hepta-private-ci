"""Provenance bridge around unchanged V3 data composition/cache transport.

The caller supplies a separately admitted completion report. Hash linkage does
not authenticate a self-issued worker report and does not grant resource access.
"""
import hashlib,json
import stream_composition as stream
from cache_codec import decode_cache
from limits_work import canonical_bytes
from protected_reduction import digest_object
need=stream.need

def compose_verified_data(*args,**kwargs):
    value=stream.compose_data(*args,**kwargs)
    value["source_verification"]="ORIGINAL_V3_RECOMPUTED"
    return value

def require_completed_data(value,contract):
    stream.validate_assembled(value)
    need(contract["schema"]==stream.PROFILE,"Frozen data-only composition profile required")
    need(value.get("source_verification") in
         ("ORIGINAL_V3_RECOMPUTED","EXTERNAL_PINNED_V3_COMPLETION"),
         "Data transport counters are not source verification")
    need(value["contract_sha256"]==digest_object(contract)
         and value["records_verified"]==contract["record_count"]
         and value["physical_prior_applied"] is False,"Incomplete data source coverage")
    need(canonical_bytes(value["groups"])==canonical_bytes(contract["groups"])
         and canonical_bytes(value["pair_order"])==canonical_bytes(contract["pair_order"]),
         "Data coordinate roster differs")

def bind_completed_v3_data(raw,contract,report_raw,external_report_pin,parent):
    """Only a fully completed original two-parent V3 report is admissible here.

    A prefix, UNKNOWN job, a decoder's copied records_verified, and a worker's
    own unadmitted report never qualify. Future runner schemas need new review.
    """
    need(type(raw) is bytes and type(report_raw) is bytes and len(report_raw)<=1024*1024,
         "Bounded raw cache and completion report")
    pin={"bytes":len(report_raw),"sha256":hashlib.sha256(report_raw).hexdigest()}
    need(type(external_report_pin) is dict and external_report_pin==pin,
         "Externally admitted original completion report differs")
    report=json.loads(report_raw)
    need(canonical_bytes(report)==report_raw
         and report["schema"]=="pft.q224-data-only-two-parent-run.v3"
         and report["status"]=="COMPLETED_Q224_DATA_COMPOSITION_PRIOR_PENDING"
         and report["completed_parents"]==2 and report["completed_source_records"]==1680
         and report["torch_imported"] is False,"Incomplete original V3 run")
    need(set(report["parents"])=={"configured_parent","latest_retained"}
         and parent in report["parents"],"Original parent roster")
    for item in report["parents"].values():
        need(item["status"]=="COMPLETED_DATA_ONLY" and item["data_cache_valid"] is True
             and item["summary"]["source_records_verified"]==840,
             "Every original parent must have completed source verification")
    need(contract["coordinates"]==224 and contract["observations"]==224
         and contract["record_count"]==840 and contract["row_shard_size"]==28,
         "Original V3 actual data contract required")
    entry=report["parents"][parent]
    need(entry["contract_sha256"]==digest_object(contract),"Foreign original data contract")
    identity={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    need(all(entry["data_cache"][k]==v for k,v in identity.items()),
         "Cache differs from complete original source output")
    need(type(entry["ledger"]["bytes"]) is int and entry["ledger"]["bytes"]>0
         and type(entry["ledger"]["sha256"]) is str and len(entry["ledger"]["sha256"])==64,
         "Original source ledger identity required")
    out=decode_cache(raw,identity["sha256"],contract)
    out["source_verification"]="EXTERNAL_PINNED_V3_COMPLETION"
    out["completion_report_sha256"]=pin["sha256"]
    out["source_verification_reperformed_by_decoder"]=False
    require_completed_data(out,contract)
    return out
