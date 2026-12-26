"""Frozen finite-fixture qualification of the discounted tail adapter."""
import argparse
import dataclasses
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE))
import discounted_tail as tested
import qualification_cases as cases
from research.cell_system_audit_20261223.finite_future_v1.finite_future import COST

DISCOUNTS = (F(0), F(1, 2), F(9, 10), F(99, 100))
COSTS = (F(0), COST, F(1))
MASSES = (F(1), F(1, 17), F(1, 1 << 60))
EXPANSIONS = (0, 1, 2, 4, 13)
SOURCES = ("discounted_tail.py", "qualification_cases.py", "qualify.py",
           "PROTOCOL.json", "THEORY_ZH.md", "REFERENCE_PINS.json")


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def encode(value):
    if type(value) is F:
        return str(value)
    if dataclasses.is_dataclass(value):
        return encode(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def hashes(root, names):
    return {n: {"bytes": (root/n).stat().st_size,
                "sha256": hashlib.sha256((root/n).read_bytes()).hexdigest()} for n in names}


def inspect(result, truth, params, counts):
    mass, gamma, epsilon = params["root_mass"], params["discount"], params["epsilon"]
    require(result.semantic_context == tuple(params[k] for k in
            ("model","belief","memory","payload","future_steps","discount","cost","root_mass")),
            "complete mathematical context")
    stats, finite = dict(result.counters), dict(result.finite.counters)
    require(stats["total_work_units"] == stats["adapter_work_units"] + stats["finite_work_units"],
            "one combined work ledger")
    require(stats["finite_work_units"] == finite["work_units"], "finite work accounted")
    require(stats["total_work_units"] <= params["max_work"] and stats["post_used_units"] <= 20,
            "shared budget and completion reserve")
    require(stats["post_reserved_units"] == 40, "fixed completion reservation")
    require(finite["allocated_nodes"] <= params["max_nodes"], "node budget")
    require(len(result.finite.expanded_order) == finite["expansions"] <= params["max_expansions"],
            "expansion budget and order")
    require(result.positive_mass == bool(mass), "formal measure status")
    if not mass:
        require(result.status == "formal_zero" and result.action == 0
                and result.candidate == 0 and result.candidate_gap_upper == 0
                and result.tail_lower == result.tail_upper == 0
                and result.lower == result.upper == (F(0),)*3
                and result.normalized_regret_upper is None
                and result.repeated_regret_upper is None, "formal zero is not an owner action")
        return
    counts["positive_cases"] += 1
    cost, horizon = params["cost"], params["future_steps"]
    factor = mass * gamma ** (horizon+1) / (1-gamma)
    require(result.tail_lower == factor*2*cost/5
            and result.tail_upper == factor*(F(4,5)+cost), "exact common tail interval")
    for lo, actual, hi in zip(result.lower, truth["costs"], result.upper, strict=True):
        require(lo <= mass * actual <= hi, "independent infinite value containment")
        counts["cost_containments"] += 1
    candidate = min(range(3), key=result.upper.__getitem__)
    gap = result.upper[candidate] - min(result.lower)
    exact = all(result.upper[candidate] < result.lower[b] if b < candidate
                else result.upper[candidate] <= result.lower[b]
                for b in range(3) if b != candidate)
    actual_regret = truth["costs"][candidate] - min(truth["costs"])
    require(result.candidate == candidate and result.candidate_gap_upper == gap, "candidate/gap")
    require(0 <= actual_regret <= result.normalized_regret_upper, "actual candidate regret")
    if exact:
        require(result.status == "exact_action" and result.action == truth["action"]
                and result.action == candidate and result.normalized_regret_upper == 0,
                "strict fixed-order tie identity")
    elif epsilon and gap <= epsilon * mass:
        require(result.status == "epsilon_action" and result.action == candidate
                and result.normalized_regret_upper <= epsilon, "approximate action certificate")
    else:
        require(result.status == "unresolved" and result.action is None, "no uncertified action")
    if not exact:
        require(result.normalized_regret_upper == gap / mass, "normalized raw mass gap")
    require(result.repeated_regret_upper == result.normalized_regret_upper / (1-gamma),
            "conditional recurring diagnostic")

def qualify(record, counts, progress):
    fixtures, oracles, full = cases.fixtures(), {}, {}
    for fi, gi, ci in product(range(4), range(4), range(3)):
        progress["active"] = {"kind": "oracle", "fixture": fi, "discount": gi, "cost": ci}
        truth = cases.oracle(fixtures[fi], DISCOUNTS[gi], COSTS[ci])
        require(truth["states"] == (2, 3, 2, 4)[fi]
                and truth["stationary_policies"] == 3 ** truth["states"], "bounded oracle domain")
        oracles[fi, gi, ci] = truth
        record({"kind": "oracle", "fixture": fi, "discount": DISCOUNTS[gi],
                "cost": COSTS[ci], "result": truth})
        counts["oracle_cases"] += 1
        counts["stationary_policies"] += truth["stationary_policies"]

    def call(kind, fi, gi, ci, horizon, mass, expansions, epsilon=F(0),
             nodes=100000, work=1000000):
        params = cases.inputs(fixtures[fi])
        params.update(future_steps=horizon, discount=DISCOUNTS[gi], cost=COSTS[ci],
                      root_mass=mass, epsilon=epsilon, max_expansions=expansions,
                      max_nodes=nodes, max_work=work)
        progress["active"] = {"kind": kind, "fixture": fi, "params": params}
        start = time.perf_counter_ns()
        result = tested.plan(**params)
        elapsed = time.perf_counter_ns() - start
        inspect(result, oracles[fi, gi, ci], params, counts)
        record({"kind": kind, "fixture": fi, "params": params,
                "result": result, "plan_wall_ns": elapsed})
        counts["legal_cases"] += 1
        counts[kind + "_cases"] += 1
        return result

    for fi, gi, ci, horizon in product(range(4), range(4), range(3), range(3)):
        unit = {}
        for mi, mass in enumerate(MASSES):
            previous = None
            for expansions in EXPANSIONS:
                value = call("prefix", fi, gi, ci, horizon, mass, expansions)
                if previous is not None:
                    require(all(a <= b for a,b in zip(previous.lower,value.lower,strict=True))
                            and all(a >= b for a,b in zip(previous.upper,value.upper,strict=True)),
                            "budget prefix interval refinement")
                    order = value.finite.expanded_order
                    require(order[:len(previous.finite.expanded_order)] == previous.finite.expanded_order,
                            "expansion prefix")
                    counts["prefix_comparisons"] += 1
                if mi == 0:
                    unit[expansions] = value
                else:
                    base = unit[expansions]
                    require(value.lower == tuple(mass*x for x in base.lower)
                            and value.upper == tuple(mass*x for x in base.upper)
                            and value.candidate_gap_upper == mass*base.candidate_gap_upper,
                            "raw-mass interval homogeneity")
                    require((value.status,value.action,value.candidate,value.normalized_regret_upper,
                             value.repeated_regret_upper,value.finite.expanded_order) ==
                            (base.status,base.action,base.candidate,base.normalized_regret_upper,
                             base.repeated_regret_upper,base.finite.expanded_order),
                            "same positive-mass decision and expansion path")
                    counts["mass_comparisons"] += 1
                if expansions == 13:
                    require(value.finite.lower == value.finite.upper, "finite tree fully expanded")
                    full[fi,gi,ci,mi,horizon] = value
                previous = value
    for fi, gi, ci, mi in product(range(4), range(4), range(3), range(3)):
        for horizon in (1,2):
            before, after = full[fi,gi,ci,mi,horizon-1], full[fi,gi,ci,mi,horizon]
            require(all(a <= b for a,b in zip(before.lower,after.lower,strict=True))
                    and all(a >= b for a,b in zip(before.upper,after.upper,strict=True)),
                    "fully expanded horizon nesting")
            counts["horizon_comparisons"] += 1
    for fi, gi, ci, horizon, mass in product(range(4), range(4), range(3), range(3), MASSES):
        call("epsilon", fi, gi, ci, horizon, mass, 13, F(1))
    for gi, ci, horizon in product(range(4), range(3), range(3)):
        call("zero", 0, gi, ci, horizon, F(0), 13)
    for mass, nodes in product(MASSES, (1,2,4,12)):
        value = call("storage", 3, 1, 2, 2, mass, 13, nodes=nodes)
        require(value.finite.stop_reason == "storage_limit", "declared storage exhaustion")
    value = call("boundary", 0, 1, 1, 2, F(1), 0, work=64)
    stats = dict(value.counters)
    require(stats["finite_work_units"] == 9 and stats["total_work_units"] == 44,
            "reserved shared-work boundary")

    for gi, ci, length in product(range(4), range(3), (1,2,4,8)):
        gamma, cost = DISCOUNTS[gi], COSTS[ci]
        optimal = oracles[0,gi,ci]["costs"][0]
        require(optimal == 2*cost/(5*(1-gamma)), "aligned oracle optimum")
        weight, accumulated, residual_sum = F(1), F(0), F(0)
        actual, stages = (0,0,True), []
        for step in range(length):
            after, calls = cases.literal_next(actual, 1, 0)
            require(after == actual and calls == 4, "literal recurring WRITE")
            stage = F(calls,5)*cost
            residual = stage + gamma*optimal - optimal
            require(residual == 2*cost/5, "one-action Bellman residual")
            stages.append((step,weight,stage,residual))
            accumulated += weight*stage
            residual_sum += weight*residual
            weight *= gamma
            actual = after
        require(accumulated + weight*optimal - optimal == residual_sum, "finite telescope")
        repeated = 2*cost/(5*(1-gamma))
        require(residual_sum <= repeated, "finite versus recurring error")
        record({"kind":"telescope","discount":gamma,"cost":cost,"length":length,
                "optimal":optimal,"stages":stages,"accumulated":accumulated,
                "residual_sum":residual_sum,"terminal_discount":weight,
                "recurring_regret":repeated})
        counts["telescope_cases"] += 1
    rejection_specs = (
        ("gamma_one",{"discount":F(1)},"ValueError"),
        ("gamma_one_zero_cost",{"discount":F(1),"cost":F(0)},"ValueError"),
        ("gamma_one_zero_mass",{"discount":F(1),"root_mass":F(0)},"ValueError"),
        ("gamma_float",{"discount":0.5},"ValueError"),
        ("gamma_negative",{"discount":F(-1,2)},"ValueError"),
        ("horizon_boolean",{"future_steps":True},"ValueError"),
        ("horizon_above_two",{"future_steps":3},"ValueError"),
        ("epsilon_float",{"epsilon":0.1},"ValueError"),
        ("epsilon_above_one",{"epsilon":F(2)},"ValueError"),
        ("negative_mass",{"root_mass":F(-1)},"ValueError"),
        ("work_zero",{"max_work":0},"ValueError"),
        ("work_boolean",{"max_work":True},"ValueError"),
        ("work_one",{"max_work":1},"BudgetExceeded"),
        ("work_fifty_reserve",{"max_work":50},"BudgetExceeded"),
        ("derived_power_bits",{"discount":F(1,1<<4095)},"BudgetExceeded"),
    )
    for name, changes, expected in rejection_specs:
        params=cases.inputs(fixtures[0])
        params.update(future_steps=2,discount=F(1,2),cost=COST,root_mass=F(1),
                      epsilon=F(0),max_expansions=13,max_nodes=100000,max_work=1000000)
        params.update(changes)
        progress["active"]={"kind":"rejection","name":name,"params":params}
        try:
            tested.plan(**params)
        except Exception as error:
            require(type(error).__name__ == expected, "exact rejection class: "+name)
            record({"kind":"rejection","name":name,"params":params,
                    "type":type(error).__name__,"message":str(error)})
        else:
            raise AssertionError("invalid request returned a plan: "+name)
        counts["rejection_cases"] += 1
    progress["active"]=None

def run(output):
    output.mkdir(parents=True,exist_ok=False)
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    result={"schema":"hepta.discounted-tail.qualification.v1","status":"FAIL",
            "started_utc":datetime.now(timezone.utc).isoformat(),
            "python":sys.version,"platform":platform.platform(),
            "D_E_reads":0,"new_training":0,"native_calls":0,"owner_calls":0}
    (output/"START.json").write_text(json.dumps(result,indent=2)+"\n")
    progress,counts={},{}
    before=references=None
    try:
        protocol_bytes=(HERE/"PROTOCOL.json").read_bytes()
        protocol=json.loads(protocol_bytes)
        manifest_bytes=(HERE/"SOURCE_MANIFEST_V1.json").read_bytes()
        manifest=json.loads(manifest_bytes)
        pins=json.loads((HERE/"REFERENCE_PINS.json").read_text())
        before=hashes(HERE,SOURCES)
        references=hashes(AUDIT,pins["files"])
        require(set(manifest["source_files"])==set(SOURCES),"exact source set")
        require(before==manifest["source_files"],"frozen scientific source")
        require(references==manifest["reference_files"]==pins["files"],"frozen old references")
        require(protocol["discounts"]==list(map(str,DISCOUNTS))
                and protocol["costs"]==list(map(str,COSTS))
                and protocol["masses"]==list(map(str,MASSES))
                and protocol["expansion_budgets"]==list(EXPANSIONS),"frozen grid constants")
        counts={key:0 for key in protocol["expected_completed_counts"]}
        (output/"PROTOCOL_AT_START.json").write_bytes(protocol_bytes)
        (output/"SOURCE_MANIFEST_AT_START.json").write_bytes(manifest_bytes)
        (output/"SOURCE_AT_START.json").write_text(json.dumps(before,indent=2)+"\n")
        (output/"REFERENCES_AT_START.json").write_text(json.dumps(references,indent=2)+"\n")
        result["source_manifest_sha256"]=hashlib.sha256(manifest_bytes).hexdigest()
        result["protocol_sha256"]=hashlib.sha256(protocol_bytes).hexdigest()
        with gzip.GzipFile(filename=str(output/"CASE_RECORDS.jsonl.gz"),mode="wb",mtime=0) as log:
            def record(value):
                log.write((json.dumps(encode(value),sort_keys=True,separators=(",",":"))+"\n").encode())
                counts["record_rows"]+=1
            qualify(record,counts,progress)
        require(counts==protocol["expected_completed_counts"],"frozen completed counts")
        result["status"]="PASS"
    except BaseException as error:
        result["status"]="FAIL"
        result["failure"]={"type":type(error).__name__,"message":str(error),
                           "traceback":traceback.format_exc(),"progress":encode(progress)}
    finally:
        try:
            after=hashes(HERE,SOURCES)
            reference_after=hashes(AUDIT,() if references is None else references)
            (output/"SOURCE_AT_END.json").write_text(json.dumps(after,indent=2)+"\n")
            (output/"REFERENCES_AT_END.json").write_text(json.dumps(reference_after,indent=2)+"\n")
            result["sources_unchanged"]=before is not None and before==after
            result["references_unchanged"]=references is not None and references==reference_after
            result["manifest_unchanged"]=(hashlib.sha256((HERE/"SOURCE_MANIFEST_V1.json").read_bytes()).hexdigest()
                                          ==result.get("source_manifest_sha256"))
            if not all(result[k] for k in ("sources_unchanged","references_unchanged","manifest_unchanged")):
                result["status"]="FAIL"
                result["identity_failure"]="source/reference/manifest unavailable or changed"
        except BaseException as error:
            result["status"]="FAIL"
            result["identity_failure"]=repr(error)
        result["completed_counts"]=counts
        result["wall_ns"]=time.perf_counter_ns()-wall
        result["cpu_ns"]=time.process_time_ns()-cpu
        result["finished_utc"]=datetime.now(timezone.utc).isoformat()
        result["artifacts"]={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
                             for p in sorted(output.iterdir()) if p.is_file()}
        (output/"RESULT.json").write_text(json.dumps(encode(result),indent=2)+"\n")
    print(json.dumps({"status":result["status"],"completed_counts":counts}))
    return result["status"]=="PASS"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    raise SystemExit(0 if run(parser.parse_args().output) else 1)





