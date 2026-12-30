"""Strict new values and controller state; persisted proofs never grant a ticket."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
import re
import math
import struct
from .three_contract import (SetupQuery,CONTROL_PROFILE,VALUE_SCHEMA,POLICIES,
    FIXED_SETUP_TICKS,MAX_NATIVE_WORK,MAX_VALUE_BYTES,MAX_PROOF_BYTES,Unsupported,
    all_plans,catalog_identity,digest,sha,canonical)
from .identity import source_identity

def strict_json(text):
    if type(text) is not str:raise Unsupported("JSON text, no arbitrary object")
    def pairs(rows):
        out={}
        for k,v in rows:
            if k in out:raise Unsupported("duplicate JSON key")
            out[k]=v
        return out
    def reject(_):raise Unsupported("nonfinite JSON constant")
    return json.loads(text,object_pairs_hook=pairs,parse_constant=reject)

def query_from_mapping(row):
    if type(row) is not dict:raise Unsupported("full query object")
    row=dict(row);row["remaining"]=tuple(row["remaining"])
    return SetupQuery(**row)

def read_value(text):
    if type(text) is not str or len(text.encode())>MAX_VALUE_BYTES:
        raise Unsupported("bounded persisted selector value")
    v=strict_json(text)
    required={"schema","authority","control_profile","source_generation","policy","planner_identity",
        "query","query_sha256","objective_digest","selected_key","selected_plan","catalog_identity",
        "retained_keys","dominance_record","law","native_completed_work","native_successful_calls",
        "native_evidence","setup_fee_ticks","catalog_generation_intervals_f64_bits",
        "selected_generation_interval_f64_bits","estimated_full_catalog_regret_upper_f64_bits",
        "pre_declared_setup_h_argument_interval_f64_bits","full_setup_ndu_value",
        "true_conditional_model_error_bound","failure_continuation_value","optimal_stopping_claim",
        "host_planning_wall_seconds_f64_bits","storage_scope_digest","storage_proof_digest",
        "route","complete_host_cost_ticks","net_value_in_measured_cost_units","host_price_semantics"}
    if (type(v) is not dict or set(v)!=required or v["schema"]!=VALUE_SCHEMA
            or v["authority"]!="DENY_ALL" or v["control_profile"]!=CONTROL_PROFILE
            or v["source_generation"]!=source_identity() or v["policy"] not in POLICIES):
        raise Unsupported("new source/task/value namespace")
    for k in ("planner_identity","query_sha256","objective_digest","storage_scope_digest","storage_proof_digest"):
        sha(v[k],"value "+k)
    q=query_from_mapping(v["query"])
    if (q.identity()!=v["query_sha256"] or q.objective_digest!=v["objective_digest"]
            or q.storage_scope_digest!=v["storage_scope_digest"]
            or v["catalog_identity"]!=catalog_identity()):
        raise Unsupported("query, objective and complete three-member catalog")
    index={x["key"]:x for x in all_plans()}
    if (v["selected_key"] not in index or v["selected_plan"]!=index[v["selected_key"]]
            or type(v["retained_keys"]) is not list or not 1<=len(v["retained_keys"])<=5
            or len(set(v["retained_keys"]))!=len(v["retained_keys"])
            or any(k not in index or not k.startswith("copy_video") for k in v["retained_keys"])
            or v["selected_key"] not in v["retained_keys"]):
        raise Unsupported("persisted exact feasible plan and bounded retained set")
    work,calls=v["native_completed_work"],v["native_successful_calls"]
    if (type(work) is not int or not 0<=work<=MAX_NATIVE_WORK or type(calls) is not int
            or calls not in (0,1) or (calls==0)!=(work==0)
            or v["setup_fee_ticks"]!=FIXED_SETUP_TICKS+work):
        raise Unsupported("real native work, distinct fixed setup fee")
    if (any(v[k] is not None for k in ("complete_host_cost_ticks","net_value_in_measured_cost_units","full_setup_ndu_value",
        "true_conditional_model_error_bound","failure_continuation_value"))
            or v["optimal_stopping_claim"] is not False):
        raise Unsupported("unknown complete values remain null")
    if v["host_price_semantics"]!="declared-flat-1000000-not-measured-CPU-cost":
        raise Unsupported("explicit host price, no free analysis or measured-cost claim")
    if v["route"]=="fixed_direct":
        if (v["policy"]!=POLICIES[0] or v["selected_key"]!="copy_video4"
                or v["retained_keys"]!=["copy_video4"] or calls or v["dominance_record"] is not None
                or v["law"] is not None or v["estimated_full_catalog_regret_upper_f64_bits"] is not None):
            raise Unsupported("fixed direct is not a claimed catalog optimum")
    elif v["route"] in ("analytic_direct","one_native"):
        if (v["policy"]!=POLICIES[1] or type(v["dominance_record"]) is not dict
                or v["dominance_record"].get("retained_keys")!=v["retained_keys"]
                or set(v["dominance_record"].get("coverage",{}))!=set(index)
                or (v["route"]=="analytic_direct")!=(calls==0)):
            raise Unsupported("full empirical coverage and actual computation route")
        if not calls and len(v["retained_keys"])!=1:raise Unsupported("one analytical survivor")
    else:raise Unsupported("declared successful routes")
    if not calls and (v["native_evidence"]!=[] or any(v[k] is not None for k in
            ("catalog_generation_intervals_f64_bits","selected_generation_interval_f64_bits",
             "pre_declared_setup_h_argument_interval_f64_bits"))):
        raise Unsupported("no invented native absolute intervals")
    if calls:
        intervals=v["catalog_generation_intervals_f64_bits"]
        if type(intervals) is not dict or set(intervals)!=set(v["retained_keys"]):
            raise Unsupported("all actually solved retained intervals")
        for pair in intervals.values():
            if type(pair) is not list or len(pair)!=2 or any(type(w) is not str or not re.fullmatch("[0-9a-f]{16}",w) for w in pair):
                raise Unsupported("two canonical endpoint bitwords")
            ends=[struct.unpack(">d",bytes.fromhex(w))[0] for w in pair]
            if not all(math.isfinite(x) for x in ends) or not -4<=ends[0]<=ends[1]<=0:
                raise Unsupported("bounded ordered native action interval")
        for k in ("selected_generation_interval_f64_bits","pre_declared_setup_h_argument_interval_f64_bits"):
            pair=v[k]
            if type(pair) is not list or len(pair)!=2 or any(type(w) is not str or not re.fullmatch("[0-9a-f]{16}",w) for w in pair):
                raise Unsupported("generated value and declared setup argument")
            ends=[struct.unpack(">d",bytes.fromhex(w))[0] for w in pair]
            if not all(math.isfinite(x) for x in ends) or ends[0]>ends[1]:raise Unsupported("finite ordered value interval")
        gap=v["estimated_full_catalog_regret_upper_f64_bits"]
        if type(gap) is not str or not re.fullmatch("[0-9a-f]{16}",gap):raise Unsupported("finite gap word")
        if not 0<=struct.unpack(">d",bytes.fromhex(gap))[0]<=1e-8:raise Unsupported("unchanged precision gate")
        if (type(v["native_evidence"]) is not list or len(v["native_evidence"])!=1
                or type(v["native_evidence"][0]) is not dict or v["native_evidence"][0]["work"]!=work):
            raise Unsupported("one real input/output/work record")
        for k in ("input_sha256","output_sha256"):sha(v["native_evidence"][0][k],"native evidence")
    if type(v["host_planning_wall_seconds_f64_bits"]) is not str or not re.fullmatch(
            "[0-9a-f]{16}",v["host_planning_wall_seconds_f64_bits"]):
        raise Unsupported("measured wall time bitword")
    wall=struct.unpack(">d",bytes.fromhex(v["host_planning_wall_seconds_f64_bits"]))[0]
    if not math.isfinite(wall) or wall<0:raise Unsupported("finite nonnegative actual wall time")
    return v

CONTROL_KEYS={"schema","phase","profile","objective_digest","execution_generation",
    "original_decoder_family","catalog_identity","source_generation","policy","planner_identity",
    "slot","value_json","value_digest","storage_proof_json","storage_proof_digest",
    "member_digests","declared_charged_fee_ticks"}

def validate_control(c):
    if (type(c) is not dict or set(c)!=CONTROL_KEYS
            or c["schema"]!="hepta.joint-controller-state.v1" or c["profile"]!=CONTROL_PROFILE
            or c["phase"] not in ("NEW","READY","CLEANED","TERMINAL")
            or c["policy"] not in POLICIES or type(c["slot"]) is not int or not 0<=c["slot"]<=8
            or type(c["declared_charged_fee_ticks"]) is not int or not 0<=c["declared_charged_fee_ticks"]<(1<<63)):
        raise Unsupported("exact three-member controller structure")
    for k in ("objective_digest","execution_generation","original_decoder_family",
              "catalog_identity","source_generation","planner_identity"):
        sha(c[k],"controller "+k)
    if c["source_generation"]!=source_identity() or c["catalog_identity"]!=catalog_identity():
        raise Unsupported("the current complete frozen source and three-member catalog")
    if c["phase"]=="NEW":
        if (c["slot"]!=0 or c["declared_charged_fee_ticks"]!=0 or any(c[k] is not None for k in
            ("value_json","value_digest","storage_proof_json","storage_proof_digest","member_digests"))):
            raise Unsupported("fresh setup has no prior free plan")
        return
    v=read_value(c["value_json"])
    proof=c["storage_proof_json"]
    if (type(proof) is not str or len(proof.encode())>MAX_PROOF_BYTES
            or hashlib.sha256(proof.encode()).hexdigest()!=c["storage_proof_digest"]
            or hashlib.sha256(c["value_json"].encode()).hexdigest()!=c["value_digest"]
            or v["storage_proof_digest"]!=c["storage_proof_digest"]
            or v["objective_digest"]!=c["objective_digest"] or v["planner_identity"]!=c["planner_identity"]
            or v["policy"]!=c["policy"] or v["query"]["model_family_generation"]!=c["original_decoder_family"]):
        raise Unsupported("one bound immutable value and complete proof")
    r=strict_json(proof)
    if (r.get("schema")!="hepta.copy-three-storage-proof.v1" or r.get("authority")!="DENY_ALL"
            or r.get("scope_sha256")!=v["storage_scope_digest"]
            or r.get("source_generation")!=c["source_generation"]):
        raise Unsupported("the historical paid setup scope, not a new authorization")
    if (type(c["member_digests"]) is not dict or set(c["member_digests"])!={"image","video"}
            or c["declared_charged_fee_ticks"]<v["setup_fee_ticks"]):
        raise Unsupported("both actual member successor digests and incurred setup fee")
    for x in c["member_digests"].values():sha(x,"member successor")
    if c["phase"] in ("CLEANED","TERMINAL") and c["slot"]!=8:
        raise Unsupported("deadline precedes cleanup and close")
