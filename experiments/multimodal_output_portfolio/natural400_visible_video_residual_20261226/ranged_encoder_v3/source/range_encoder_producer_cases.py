"""Fifteen pure metadata cases for DNS-v3 and bounded-model-v3 source admission.

This module performs no file/network/model/target access and is not called by
the encoder role. Every completed result must be retained before its assertion.
"""
from copy import deepcopy
from range_public_cohort import (
    remaining_recovery_readback, remaining_source_and_public, remaining_dns_readback)
from range_encode_common import REMAINING_SOURCE_SHA

CASE_NAMES = ("P01_seeded_partial_bytes", "P02_unstarted_without_seed",
              "P03_exact_new_producer", "R04_broken_byte_conservation",
              "R05_old_failure_relabelled", "R06_invented_seed",
              "R07_old_source_profile", "R08_old_source_manifest",
              "R09_different_source_commit", "P10_index_one_three_returns",
              "P11_later_index_not_run", "R12_unexecuted_claimed_passed",
              "R13_missing_retained_return", "R14_wrong_child_call_count",
              "R15_different_original_readback")

def dns_fixture(index):
    stats = {"phase":"NOT_RUN_OTHER_INDEX","cases_attempted":0,
        "top_level_calls_attempted":0,"top_level_calls_returned":0,"returns_retained":0,
        "calls_raised":0,"raised_records_retained":0,"assertions_passed":0,
        "network_calls":0,"codec_calls":0,"first_failure":None}
    ids=["D01_temporary_dns","D02_permanent_dns","D03_other_url_error"]
    records=[]
    if index==1:
        stats.update(phase="PASSED",cases_attempted=3,top_level_calls_attempted=3,
                     top_level_calls_returned=3,returns_retained=3,assertions_passed=3)
        records=[{"request":{"case":name},"intent":{"synthetic":True},
                  "returned":{"synthetic":True}} for name in ids]
    report={"schema":"natural400.range-dns-classification.v1",
            "fixed_selection_index":index,"case_ids":ids,
            "status":stats["phase"],"records":records,"actual":stats,
            "scope":"Synthetic public gate metadata only, not predecessor evidence."}
    child={"pure_classification":deepcopy(stats),"new_pure_calls":3 if index==1 else 0}
    readback={"pure_classification":deepcopy(report),"new_pure_calls":3 if index==1 else 0}
    return [index,report,child,readback]

def run(retain):
    if not callable(retain):
        raise TypeError("The caller must supply a complete result retainer")
    block=1048576
    seed={"old_failed_window_relabelled":False,"imported_complete_bytes":block,
        "imported_partial_bytes":131072,"new_response_bytes":block-131072,
        "exception_partial_bytes":0,"complete_cached_fragment_bytes":2*block,
        "old_paid_actual":{"synthetic_metadata_only":True},"actual_backoffs":0,"actual_reconnects":0}
    empty={"old_failed_window_relabelled":False,"imported_complete_bytes":0,
        "imported_partial_bytes":0,"new_response_bytes":block,"exception_partial_bytes":0,
        "complete_cached_fragment_bytes":block,"old_paid_actual":None,
        "actual_backoffs":0,"actual_reconnects":0}
    commit="2b317f35dcaf48b5c85749ab0bda37f0338d1ac7"
    provenance={"source_profile":"natural400.remaining-range-window-source.v3",
        "source_manifest_sha256":REMAINING_SOURCE_SHA,"source_commit":commit,
        "publication_sha256":"2"*64,"input_binding_sha256":"3"*64}
    def branch(index,values):
        return lambda: remaining_recovery_readback(index,values)
    def profile(values):
        return lambda: remaining_source_and_public({"preparation_identity":values},
            {"preparation_identity":values},{"remaining_published_commit":commit})
    def dns(values):
        return lambda: remaining_dns_readback(*values)
    bad_sum=deepcopy(seed);bad_sum["complete_cached_fragment_bytes"]+=1
    relabel=deepcopy(seed);relabel["old_failed_window_relabelled"]=True
    old_profile=deepcopy(provenance);old_profile["source_profile"]="natural400.remaining-range-window-source.v2"
    old_manifest=deepcopy(provenance)
    old_manifest["source_manifest_sha256"]="5602a183c2480a4b0d1fcf18150d2e8b5327d78a696ce69ab5918a37299c76b1"
    wrong_commit=deepcopy(provenance);wrong_commit["source_commit"]="1"*40
    not_run_pass=dns_fixture(2);not_run_pass[1]["status"]="PASSED"
    missing=dns_fixture(1);missing[1]["actual"]["returns_retained"]=2
    wrong_count=dns_fixture(1);wrong_count[2]["new_pure_calls"]=0
    different=dns_fixture(1);different[3]["pure_classification"]["scope"]="changed"
    cases=(branch(2,seed),branch(3,empty),profile(provenance),
           branch(2,bad_sum),branch(2,relabel),branch(3,seed),
           profile(old_profile),profile(old_manifest),profile(wrong_commit),
           dns(dns_fixture(1)),dns(dns_fixture(2)),dns(not_run_pass),
           dns(missing),dns(wrong_count),dns(different))
    expected_returns={0,1,2,9,10}
    rows=[]
    for index,(name,call) in enumerate(zip(CASE_NAMES,cases)):
        rejected=None
        try:
            value=call()
        except ValueError as exc:
            rejected={"type":type(exc).__name__,"message":str(exc)}
            item={"name":name,"returned":False,"error":rejected}
        else:
            item={"name":name,"returned":True,"value":value}
        retain(name,item)
        if (rejected is None) is not (index in expected_returns):
            raise AssertionError("Fixed metadata outcome: "+name)
        rows.append(item)
    return {"schema":"natural400.ranged-encoder.producer-metadata-cases.v2",
        "passed":True,"cases":list(CASE_NAMES),"rows":rows,
        "normal_returns":5,"expected_rejections":10,
        "synthetic_metadata_not_predecessor_evidence":True,
        "new_file_reads":0,"new_network_calls":0,"new_model_forwards":0,
        "new_private_target_reads":0}
