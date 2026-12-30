"""Fixed task, exact rational proof domain, and explicit computation alternatives."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from shared_capture_copy_catalog_v1.copy_catalog import (
    AXES, FULL_LIMITS, PROFILE, PRICE_SPEC, PaidQuery, catalog, catalog_identity)
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from shared_capture_copy_catalog_v1.copy_native import BINARY_PIN

SCALE = 10_000_000_000
SCHEMA = "hepta.copy-compute-choice-value.v1"
POLICIES = ("fixed_direct_copy4", "prefix_bounds_then_one_native")
PROFILE_WORDS = ("3ff0000000000000", "3f947ae147ae147b",
                 "3f747ae147ae147b", "3fb999999999999a",
                 "4010000000000000", "3fa0000000000000")
MAX_VALUE_BYTES = 65536
MAX_PROOF_BYTES = 16384
FIXED_SETUP_TICKS = 1_300_000
MAX_NATIVE_WORK = 10_000_000

class Unsupported(ValueError):
    pass

def fraction_record(x):
    if type(x) is not Fraction or max(abs(x.numerator).bit_length(),x.denominator.bit_length()) > 1024:
        raise Unsupported("bounded exact Fraction proof quantity")
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def exact_profile():
    import struct
    if tuple(struct.pack(">d",x).hex() for x in PROFILE) != PROFILE_WORDS:
        raise Unsupported("unchanged actual binary64 preference and clock")
    delta,rho,lam,beta,m,rate = map(Fraction.from_float,PROFILE)
    if not (delta == 1 and 0 <= lam < rho and beta >= 0 and beta*m <= 1
            and rate <= (rho-lam)*m and rho+lam < Fraction(1,32)):
        raise Unsupported("common closed-box monotonicity domain")
    return {"delta":delta,"rho":rho,"lambda":lam,"beta":beta,"M":m,"R":rate,
            "d":1/(1+rho+lam),"C":1/(1+rho-lam)}

def full_catalog(query):
    if (type(query) is not PaidQuery or query.remaining != FULL_LIMITS
            or query.used_operations_post_admit != 3 or query.maximum_operations != 32):
        raise Unsupported("one fresh full-capacity paid query")
    profile = exact_profile()
    if (tuple(PRICE_SPEC["resource_ticks_per_unit"])!=(10,1000000,10000,10)
            or PRICE_SPEC["owner_operation_ticks"]!=100000
            or PRICE_SPEC["selector_fixed_ticks"]!=1000000 or PRICE_SPEC["native_tick_price"]!=1
            or PRICE_SPEC["selector_reservations"]!=2 or PRICE_SPEC["setup_coordinator_operations"]!=1):
        raise Unsupported("the unchanged declared tariff and real two-ticket planning accounting")
    plans = catalog(query)
    expected = [mode+"_video"+str(k) for mode in ("absent","learned","copy") for k in range(5)]
    if [p["key"] for p in plans] != expected:
        raise Unsupported("the same fifteen executable fixed-timing plans")
    for plan in plans:
        if len(plan["steps"]) != 8:
            raise Unsupported("eight generation stages; no free padding")
        for step in plan["steps"]:
            fee = step["fee_rate_ticks"]
            if type(fee) is not int or not 0 <= Fraction(fee,SCALE) <= profile["R"]:
                raise Unsupported("all fee replacement paths remain inside the declared box")
    return plans

def source_identity():
    root = Path(__file__).resolve().parent
    names = ("choice_contract.py","interval_proof.py","prefix_bounds.py","pending_context.py","choice_planner.py")
    return digest({"schema":"hepta.copy-compute-choice-source.v1","files":[
        {"path":name,"sha256":hashlib.sha256((root/name).read_bytes()).hexdigest()} for name in names]})

def objective_manifest(model_family_generation, bank_digest, storage_generation):
    for word in (model_family_generation,bank_digest,storage_generation):
        sha(word,"fixed model/bank/storage identity")
    return {"schema":"hepta.copy-compute-choice-objective.v1",
        "model_family_generation":model_family_generation,"bank_canonical_digest":bank_digest,
        "catalog_identity":catalog_identity(),"source_generation":source_identity(),
        "storage_source_generation":storage_generation,"control_candidates":list(POLICIES),
        "profile_f64_bits":list(PROFILE_WORDS),"horizon":8,"setup_outer_layers":1,
        "hard_limits":list(FULL_LIMITS),"maximum_operations":32,"retained_bytes":4194304,
        "fixed_setup_ticks":FIXED_SETUP_TICKS,"native_tick_price":1,"maximum_native_calls":1,
        "native_binary":BINARY_PIN,
        "host_proof_cost":"declared fixed selector fee 1000000 ticks; actual host work measured separately, never called zero or converted into native W",
        "new_common_four_member_route":True,
        "old_three_member_direct_route_relabelled":False,
        "terminal_failure_utility":None,"true_conditional_model_error":None,
        "control_scope":"successful fixed model; no general optimal-stopping guarantee",
        "information":"bound past cell and self-excluded train bank; no current future or new readout feedback",
        "authority":"DENY_ALL"}

def execution_generation(model_family_generation, storage_generation):
    sha(model_family_generation,"original immutable model family")
    sha(storage_generation,"new storage profile")
    return digest({"schema":"hepta.copy-compute-execution-generation.v1",
        "model_family_generation":model_family_generation,"storage_source_generation":storage_generation,
        "source_generation":source_identity(),"original_model_weights_changed":False})

def bounded_value(value):
    raw = canonical(value)
    if len(raw) > MAX_VALUE_BYTES or value.get("schema") != SCHEMA or value.get("authority") != "DENY_ALL":
        raise Unsupported("one new explicit value schema; no fabricated old native group")
    if value["full_setup_ndu_value"] is not None or value["true_conditional_model_error_bound"] is not None:
        raise Unsupported("unknown values are explicitly null")
    return raw
