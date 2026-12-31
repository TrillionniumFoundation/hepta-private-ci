"""Frozen R9 joint frequency refinement and signed-time qualification.
No scientific work is performed by import. The original transform model,
interval arithmetic and saved-input admission module are byte-pinned dependencies.
"""
import argparse
from contextlib import contextmanager
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic
from uuid import uuid4
from arithmetic import Engine, ComplexInterval, PRECISION
from model import Transform
from legacy_signed import (
    admit_input, atomic_json, require, exact_fraction, checked_pair,
    real_interval, primitive_sanity, runtime_contract,
)

HERE = Path(__file__).resolve().parent
Q, OMEGA, MAX_TIME = Fraction(1,2), Fraction(4096), Fraction(6,5)
LAMBDA = Fraction(256)
N_TIME, GATE = 128, Fraction(1,50)
STEP, RADIUS = Fraction(3,320), Fraction(3,640)
CHANNELS = ("fresh", "mixed")
SCIENCE_SECONDS = 180.0
R7_BYTES = 7788518
R7_SHA = "4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612"
R7_EXECUTION = "e1e31f18-0265-4134-aec4-204203ba2d3a"
R8_BYTES = 1365978
R8_SHA = "9bb02045eacf761508aa5c3f5320ea2946c7ec52009fc18a2e158408170a2d4f"
R8_EXECUTION = "726c6f67-5ffc-472a-bd9b-a667a6d8548b"
EXPECTED_LOW_COUNTS = (75,76,82)
DEPENDENCIES = {
    "arithmetic.py": (14487,"a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149"),
    "model.py": (17198,"43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5"),
    "legacy_signed.py": (27722,"7ddc056d353f7ddec21628ceada64b001f9c25270c031f0c29e30437e11e5f47"),
}
SOURCE_NAMES = set(DEPENDENCIES) | {"refined_qualify.py","THEORY_ZH.md","PROTOCOL_ZH.md"}
LIMITS = {
    "input_admission":1, "input_row":6, "input_node":1252,
    "configuration":3, "context":3, "refine_parent":233, "refine_leaf":466,
    "jet":466, "time_cell":384, "frequency_cell":59648, "phase":119296,
    "setup":1, "pi_term":80, "coefficient":66,
    "real_operation":40000000, "complex_operation":8000000,
    "transcendental":400000, "trig_term":20000000, "constant_conversion":2000000,
}
EXPECTED_STRUCTURAL_COUNTS = {
    "input_admission":1, "input_row":6, "input_node":1252,
    "configuration":3, "context":3, "refine_parent":233, "refine_leaf":466,
    "jet":466, "time_cell":384, "frequency_cell":59648, "phase":119296,
    "setup":1, "pi_term":80, "coefficient":66,
}

class BudgetExceeded(RuntimeError):
    pass

class Budget:
    def __init__(self):
        self.started = monotonic()
        self.attempts, self.events, self.failures = {}, [], []
        self.serial = 0

    def check_time(self):
        if monotonic()-self.started > SCIENCE_SECONDS:
            raise BudgetExceeded("fixed scientific wall-time cap")

    def _begin(self, kind):
        self.serial += 1
        r = self.attempts.setdefault(kind, {"started":0,"completed":0,"failed":0})
        r["started"] += 1
        try:
            if kind not in LIMITS or r["started"] > LIMITS[kind]:
                raise BudgetExceeded("fixed request cap: "+kind)
            if self.serial % 256 == 0:
                self.check_time()
        except BaseException as exc:
            r["failed"] += 1
            self.failures.append({"id":self.serial,"kind":kind,
                                  "phase":"admission","error":repr(exc)})
            raise
        return self.serial

    def named_operation(self, kind, fn):
        token = self._begin(kind)
        try:
            value = fn()
        except BaseException as exc:
            self.attempts[kind]["failed"] += 1
            self.failures.append({"id":token,"kind":kind,"error":repr(exc)})
            raise
        self.attempts[kind]["completed"] += 1
        return value

    def unit(self, kind):
        return self.named_operation(kind, lambda: None)

    def operation(self, fn):
        return self.named_operation("real_operation", fn)

    @contextmanager
    def request(self, kind, detail):
        event = {"kind":kind,"detail":detail,"status":"started"}
        self.events.append(event)
        started = monotonic()
        try:
            event["id"] = self._begin(kind)
            self.check_time()
            yield event
        except BaseException as exc:
            if "id" in event:
                self.attempts[kind]["failed"] += 1
                self.failures.append({"id":event["id"],"kind":kind,
                                      "phase":"request","error":repr(exc)})
            event.update(status="failed",error=repr(exc))
            raise
        else:
            self.attempts[kind]["completed"] += 1
            event["status"] = "completed"
        finally:
            event["elapsed_seconds"] = monotonic()-started

    def snapshot(self):
        return {"limits":LIMITS,"attempts":self.attempts,
                "events":self.events,"failures":self.failures,
                "elapsed_seconds":monotonic()-self.started}

def source_binding():
    path = HERE/"SOURCE_MANIFEST.json"
    raw = path.read_bytes()
    require(len(raw)<=32768,"Bounded source manifest")
    obj = json.loads(raw)
    require(obj["schema"]=="hepta.hcsn.ctmc-signed-refined-source.v1"
            and obj["request_id"]=="hcsn-ctmc-signed-refined-r9-20261231-v1",
            "Frozen R9 source manifest identity")
    require(len(obj["files"])==6 and {x["path"] for x in obj["files"]}==SOURCE_NAMES,
            "Exact six-file scientific bundle")
    rows = []
    for item in obj["files"]:
        p = HERE/item["path"]
        require(p.is_file() and not p.is_symlink() and p.stat().st_size<=1024**2,
                "Regular bounded scientific source")
        body = p.read_bytes()
        observed = {"path":item["path"],"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
        require(observed==item,"Scientific source mismatch: "+item["path"])
        if item["path"] in DEPENDENCIES:
            require((item["bytes"],item["sha256"])==DEPENDENCIES[item["path"]],
                    "Original dependency bytes changed")
        rows.append(observed)
    return {"manifest_sha256":hashlib.sha256(raw).hexdigest(),"files":rows}

def admit_prior_signed(path, record):
    record.update(status="started",path=str(path),read_attempts=1,reads_completed=0,
                  expected_bytes=R8_BYTES,expected_sha256=R8_SHA,
                  expected_execution_id=R8_EXECUTION)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size==R8_BYTES,
            "Complete fixed R8 input")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    record.update(bytes=len(raw),sha256=digest)
    require(len(raw)==R8_BYTES and digest==R8_SHA,"R8 byte identity")
    prior = json.loads(raw)
    require(prior["schema"]=="hepta.hcsn.ctmc-signed-time-bound.v1"
            and prior["execution_id"]==R8_EXECUTION and prior["status"]=="signed_bound_rejected"
            and prior["acceptance"] is False,"Original R8 terminal rejection")
    require(prior["input"]["sha256"]==R7_SHA
            and prior["input"]["execution_id"]==R7_EXECUTION
            and prior["completed_time_cells"]==384
            and prior["completed_channel_centers"]==768,
            "Original R8 complete input relation")
    require(prior["sources"]["manifest_sha256"]=="8c971018f8f5d82ed3474a019e41d593cd72ba98529d8b5770121c40a85fd08e"
            and prior["sources_unchanged_after"] is True and not prior["budget"]["failures"],
            "Original R8 science source and completion")
    require([r["name"] for r in prior["rows"]]==["mu0_coarse","mu1_coarse","mu2_coarse"]
            and all(set(r["channel_gates"])==set(CHANNELS)
                    and all(v is False for v in r["channel_gates"].values()) for r in prior["rows"]),
            "Keep original six rejected gates")
    record.update(status="completed",reads_completed=1,execution_id=prior["execution_id"],
                  source_science_seconds=prior["science_seconds"],
                  original_acceptance=False,original_status=prior["status"])
    return prior

def prepare_configuration(engine, source, leaf_ids, row, index):
    row.update(name=source["name"],mu=source["mu"],delta=source["delta"],
               source_status=source["status"],source_acceptance=source["acceptance"],
               original_leaf_ids=leaf_ids,parents=[],new_leaves=[],cells=[],
               status="preparing",accepted=False,preparation={})
    low = [i for i in leaf_ids if exact_fraction(source["nodes"][i]["right"])<=LAMBDA]
    high = [i for i in leaf_ids if exact_fraction(source["nodes"][i]["left"])>=LAMBDA]
    require(len(low)==EXPECTED_LOW_COUNTS[index] and len(low)+len(high)==len(leaf_ids),
            "Fixed internal frequency partition")
    require(exact_fraction(source["nodes"][low[-1]]["right"])==LAMBDA
            and exact_fraction(source["nodes"][high[0]]["left"])==LAMBDA,
            "Lambda is a complete original root boundary")
    row.update(low_parent_ids=low,high_parent_ids=high,
               planned_new_center_jets=2*len(low),new_whole_cell_jets=0,
               transform_context={"status":"not_started"})
    factor = engine.i(Q*MAX_TIME).exp()/engine.pi
    data = {}
    for ch in CHANNELS:
        original_s, weighted_s = Fraction(0), Fraction(0)
        k2_integral, middle_integral = engine.i(0), engine.i(0)
        for i in low:
            n = source["nodes"][i]
            a,b = exact_fraction(n["left"]),exact_fraction(n["right"])
            m2 = Fraction(n["evidence"][ch]["M2_upper"])
            term = m2*((b-a)/2)**3/3
            original_s += term
            weighted_s += (Q+b)*term
            k2_integral = k2_integral + engine.i(Q*Q+b*b)*engine.i(Fraction(checked_pair(n["local"][ch],True)[1]))
        for i in high:
            middle_integral = middle_integral + engine.i(Fraction(checked_pair(source["nodes"][i]["local"][ch],True)[1]))
        s0exact,s1exact = original_s/4,weighted_s/4
        k2 = factor*k2_integral
        quadratic = k2*(RADIUS*RADIUS/2)
        middle = factor*middle_integral
        tail = real_interval(engine,source["tail"]["high_frequency_integrals"][ch])
        escape = real_interval(engine,source["tail"]["upper_escape"])
        tail_escape = factor*tail+escape
        data[ch] = {"s0exact":s0exact,"s1exact":s1exact,
                    "S0":engine.i(s0exact),"S1":engine.i(s1exact),
                    "K2":k2,"quadratic":quadratic,"middle":middle,
                    "tail_escape":tail_escape,"maximum":Decimal(0)}
        row["preparation"][ch] = {
            "original_low_S_exact":str(original_s),
            "S0_exact":str(s0exact),"S1_exact":str(s1exact),
            "frequency_S0":data[ch]["S0"].pair(),"frequency_S1":data[ch]["S1"].pair(),
            "time_second_derivative_K2":k2.pair(),
            "time_quadratic_fee":quadratic.pair(),
            "middle_integral":middle_integral.pair(),"middle_value_fee":middle.pair(),
            "high_frequency_integral":tail.pair(),"upper_escape":escape.pair(),
            "high_tail_and_escape":tail_escape.pair(),
            "time_radius":str(RADIUS)}
    return low,data

def refine_centers(engine, source, low, row, data, checkpoint):
    context = row["transform_context"]
    context["status"] = "started"
    try:
        transform = Transform(engine,exact_fraction(source["mu"]),
                              exact_fraction(source["delta"]),context)
        context["status"] = "completed"
    except BaseException as exc:
        context.update(status="failed",error=repr(exc))
        raise
    checkpoint()
    runtime_leaves = []
    realized_s0 = {c:Fraction(0) for c in CHANNELS}
    realized_s1 = {c:Fraction(0) for c in CHANNELS}
    for ordinal,parent_id in enumerate(low):
        original = source["nodes"][parent_id]
        a,b = exact_fraction(original["left"]),exact_fraction(original["right"])
        m = (a+b)/2
        parent = {"source_node_id":parent_id,"left":str(a),"right":str(b),
                  "status":"started","child_ids":[]}
        row["parents"].append(parent)
        try:
            with engine.b.request("refine_parent",{"row":row["name"],"source_node":parent_id}):
                for left,right in ((a,m),(m,b)):
                    center,half = (left+right)/2,(right-left)/2
                    child = {"id":len(row["new_leaves"]),"source_parent_id":parent_id,
                             "left":str(left),"right":str(right),"center":str(center),
                             "half":str(half),"status":"started","point_jet":{},
                             "inherited_M2":{}}
                    row["new_leaves"].append(child)
                    parent["child_ids"].append(child["id"])
                    try:
                        with engine.b.request("refine_leaf",{"row":row["name"],
                                "child":child["id"],"source_parent":parent_id,
                                "new_center":str(center)}):
                            jets = transform.evaluate(center,center)
                            runtime = {"id":child["id"],"center":center,"half":half,"channels":{}}
                            for ch in CHANNELS:
                                z0,z1,z2 = jets[ch]
                                m2 = Fraction(original["evidence"][ch]["M2_upper"])
                                child["point_jet"][ch] = {
                                    "Z":z0.pair(),"Z_s":z1.pair(),"Z_ss":z2.pair()}
                                child["inherited_M2"][ch] = str(m2)
                                runtime["channels"][ch] = (z0,z1)
                                term = m2*half**3/3
                                realized_s0[ch] += term
                                realized_s1[ch] += (Q+b)*term
                            runtime_leaves.append(runtime)
                            child["status"] = "completed"
                    except BaseException as exc:
                        child.update(status="failed",error=repr(exc))
                        raise
                parent["status"] = "completed"
        except BaseException as exc:
            parent.update(status="failed",error=repr(exc))
            raise
        if (ordinal+1)%16==0:
            checkpoint()
    row["inherited_remainder_identity"] = {
        ch:{"realized_S0_exact":str(realized_s0[ch]),
            "realized_S1_exact":str(realized_s1[ch]),
            "quarter_identity":realized_s0[ch]==data[ch]["s0exact"],
            "weighted_quarter_identity":realized_s1[ch]==data[ch]["s1exact"]}
        for ch in CHANNELS}
    require(all(v["quarter_identity"] and v["weighted_quarter_identity"]
                for v in row["inherited_remainder_identity"].values()),
            "Exact inherited frequency remainder identity")
    require(len(runtime_leaves)==2*len(low)
            and runtime_leaves[0]["center"]-runtime_leaves[0]["half"]==0
            and runtime_leaves[-1]["center"]+runtime_leaves[-1]["half"]==LAMBDA,
            "New low-frequency leaf coverage")
    require(all(x["center"]+x["half"]==y["center"]-y["half"]
                for x,y in zip(runtime_leaves[:-1],runtime_leaves[1:])),
            "New frequency leaves have no gap or overlap")
    row["new_center_jets_completed"] = len(runtime_leaves)
    checkpoint()
    return runtime_leaves

def phase_pair(engine, angle):
    return engine.b.named_operation("phase",lambda:engine.sin_cos(engine.i(angle)))

def evaluate_time_cell(engine, leaves, data, index, record):
    t = (Fraction(index)+Fraction(1,2))*STEP
    require(t>0,"Strictly positive frozen time center")
    record.update(index=index,left=str(index*STEP),right=str((index+1)*STEP),
                  center=str(t),status="started",completed_frequency_cells=0,
                  channels={c:{"status":"not_started"} for c in CHANNELS})
    sums0,sums1 = ({c:engine.c(0) for c in CHANNELS} for _ in range(2))
    ti = engine.i(t)
    t2,t3 = ti.square(),ti.square()*ti
    for leaf in leaves:
        record["active_frequency_leaf"] = leaf["id"]
        def add_leaf():
            sin_c,cos_c = phase_pair(engine,leaf["center"]*t)
            sin_v,cos_v = phase_pair(engine,leaf["half"]*t)
            vt = engine.i(leaf["half"]*t)
            a0 = 2*sin_v/ti
            a1 = 2*(vt*cos_v-sin_v)/t2
            a2 = 2*((vt.square()-2)*sin_v+2*vt*cos_v)/t3
            phase = ComplexInterval(cos_c,sin_c)
            sc = ComplexInterval(engine.i(Q),engine.i(leaf["center"]))
            next0,next1 = {},{}
            for ch in CHANNELS:
                z0,z1 = leaf["channels"][ch]
                p0 = z0*a0+z1*a1
                p1 = sc*z0*a0+(sc*z1+z0)*a1-z1*a2
                next0[ch] = sums0[ch]+phase*p0
                next1[ch] = sums1[ch]+phase*p1
            return next0,next1
        sums0,sums1 = engine.b.named_operation("frequency_cell",add_leaf)
        record["completed_frequency_cells"] += 1
        record["summation_prefix"] = {
            c:{"value":sums0[c].pair(),"time_derivative":sums1[c].pair()}
            for c in CHANNELS}
    record.pop("active_frequency_leaf",None)
    factor = engine.i(Q*t).exp()/engine.pi
    for ch in CHANNELS:
        r = record["channels"][ch]
        r["status"] = "started"
        value,slope = factor*sums0[ch].re,factor*sums1[ch].re
        value_abs = max(value.lo.copy_negate(),value.hi)
        slope_abs = max(slope.lo.copy_negate(),slope.hi)
        value_error,slope_error = factor*data[ch]["S0"],factor*data[ch]["S1"]
        linear = engine.i(RADIUS)*(engine.i(slope_abs)+slope_error)
        total = (engine.i(value_abs)+value_error+linear+data[ch]["quadratic"]
                 +data[ch]["middle"]+data[ch]["tail_escape"])
        data[ch]["maximum"] = max(data[ch]["maximum"],total.hi)
        r.update(status="completed",signed_value_interval=value.pair(),
                 signed_time_derivative_interval=slope.pair(),
                 center_absolute_upper=str(value_abs),slope_absolute_upper=str(slope_abs),
                 frequency_value_remainder=value_error.pair(),
                 frequency_slope_remainder=slope_error.pair(),
                 time_linear_fee=linear.pair(),
                 time_quadratic_fee=data[ch]["quadratic"].pair(),
                 middle_value_fee=data[ch]["middle"].pair(),
                 high_tail_and_escape=data[ch]["tail_escape"].pair(),
                 uniform_cell_total_upper=str(total.hi),
                 cell_gate=total.hi<=engine.i(GATE).lo)
    record["status"] = "completed"

def completed_structure(budget, result):
    actual = {}
    for kind,expected in EXPECTED_STRUCTURAL_COUNTS.items():
        r = budget.attempts.get(kind,{"started":0,"completed":0,"failed":0})
        actual[kind] = dict(r)
        require(r=={"started":expected,"completed":expected,"failed":0},
                "Exact fixed count: "+kind)
    require(all(v["started"]==v["completed"] and v["failed"]==0
                and v["started"]<=LIMITS[k] for k,v in budget.attempts.items())
            and not budget.failures,"All actual primitive attempts completed within caps")
    result["structural_counts_verified"] = actual
    require(sum(len(row["new_leaves"]) for row in result["rows"])==466,
            "Exactly 466 new center requests")
    require(all(row["new_whole_cell_jets"]==0 for row in result["rows"]),
            "No unplanned whole-cell jets")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--input-sha256",required=True)
    parser.add_argument("--input-execution-id",required=True)
    parser.add_argument("--prior-signed-input",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    started = monotonic()
    result = {
        "schema":"hepta.hcsn.ctmc-signed-refined-bound.v1",
        "execution_id":str(uuid4()),"status":"started","acceptance":False,
        "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unlabelled CPU"),
        "scope":"same three coarse ideal CTMCs, original two initial laws, every t in [0,6/5]",
        "frozen_parameters":{"q":str(Q),"omega":str(OMEGA),"internal_lambda":str(LAMBDA),
            "T":str(MAX_TIME),"time_cells":N_TIME,"time_step":str(STEP),
            "gate":str(GATE),"precision":PRECISION,"frequency_bisection_depth":1},
        "planned_new_center_jets":466,"new_transform_jets":0,
        "new_transform_jet_attempts":0,"new_whole_cell_jet_requests":0,
        "new_tail_function_calls":0,"new_ode_solves":0,"new_financial_calls":0,
        "new_gaussian_reference_calls":0,"new_trajectory_simulations":0,
        "new_ctmc_grid_trajectories":0,"new_signed_time_channel_centers_planned":768,
        "new_signed_time_integral_outputs_planned":1536,
        "input":{},"prior_signed_input":{},"primitive_checks":{},"primitive_evidence":{},
        "rows":[{"name":"mu%d_coarse"%i,"status":"not_started","accepted":False} for i in range(3)],
        "runtime_adopted":False,"parameter_fields_written":0,
        "historical_original_r7r2_archive_gap_preserved":True,
        "original_r8_rejection_preserved":True,
        "postflight":[],"postflight_failures":[],
        "persistence_scope":"RAM prefixes are flushed at fixed checkpoints and on caught failure; hard termination can leave unflushed work unknown",
    }
    atomic_json(output/"RESULTS_STARTED.json",result)
    budget = None
    primary = Path(args.input).resolve()
    prior_path = Path(args.prior_signed_input).resolve()
    try:
        require(args.input_sha256==R7_SHA and args.input_execution_id==R7_EXECUTION,
                "Exact v3 input identity is fixed")
        require(primary.is_file() and primary.stat().st_size==R7_BYTES,"Complete v3 input size")
        result["sources"] = source_binding()
        result["runtime"] = runtime_contract()
        admit_prior_signed(prior_path,result["prior_signed_input"])
        result["preflight_seconds"] = monotonic()-started
        budget = Budget()
        def checkpoint():
            result["budget"] = budget.snapshot()
            result["new_transform_jets"] = budget.attempts.get("jet",{}).get("completed",0)
            result["new_transform_jet_attempts"] = budget.attempts.get("jet",{}).get("started",0)
            atomic_json(output/"PROGRESS.json",result)
        admitted = admit_input(primary,args.input_sha256,args.input_execution_id,
                               budget,result["input"])
        engine = Engine(budget)
        primitive_sanity(engine,result["primitive_checks"],result["primitive_evidence"])
        checkpoint()
        for idx,(source,leaf_ids) in enumerate(admitted):
            row = result["rows"][idx]
            try:
                with budget.request("configuration",{"row":source["name"]}):
                    low,data = prepare_configuration(engine,source,leaf_ids,row,idx)
                    checkpoint()
                    leaves = refine_centers(engine,source,low,row,data,checkpoint)
                    row["status"] = "evaluating_time"
                    checkpoint()
                    for j in range(N_TIME):
                        cell = {"index":j,"status":"started"}
                        row["cells"].append(cell)
                        try:
                            with budget.request("time_cell",{"row":source["name"],"index":j}):
                                evaluate_time_cell(engine,leaves,data,j,cell)
                        except BaseException as exc:
                            cell.update(status="failed",error=repr(exc))
                            raise
                        if (j+1)%16==0:
                            checkpoint()
                    row["maximum_total_upper"] = {c:str(data[c]["maximum"]) for c in CHANNELS}
                    row["channel_gates"] = {c:data[c]["maximum"]<=engine.i(GATE).lo for c in CHANNELS}
                    row["accepted"] = all(row["channel_gates"].values())
                    row["status"] = "completed" if row["accepted"] else "joint_bound_rejected"
            except BaseException as exc:
                row.update(status="failed",accepted=False,error=repr(exc))
                raise
            checkpoint()
        completed_structure(budget,result)
        budget.check_time()
        result["acceptance"] = all(result["primitive_checks"].values()) and all(
            row["accepted"] for row in result["rows"])
        result["status"] = "completed" if result["acceptance"] else "joint_bound_rejected"
    except BaseException as exc:
        result.update(status="failed",acceptance=False,error=repr(exc))
    finally:
        result["decision_before_postflight"] = result["status"]
        for label,path,size,sha in (("input",primary,R7_BYTES,R7_SHA),
                                    ("prior_signed_input",prior_path,R8_BYTES,R8_SHA)):
            rec = {"name":label,"status":"started","read_attempts":1,"reads_completed":0}
            result["postflight"].append(rec)
            try:
                require(path.is_file() and not path.is_symlink() and path.stat().st_size==size,
                        "Postflight input size: "+label)
                raw = path.read_bytes()
                require(len(raw)==size and hashlib.sha256(raw).hexdigest()==sha,
                        "Postflight input identity: "+label)
                rec.update(status="completed",reads_completed=1)
                result[label]["unchanged_after"] = True
            except BaseException as exc:
                rec.update(status="failed",error=repr(exc))
                result["postflight_failures"].append({"name":label,"error":repr(exc)})
        rec = {"name":"scientific_sources","status":"started"}
        result["postflight"].append(rec)
        try:
            require("sources" in result and source_binding()==result["sources"],
                    "Source changed or was not admitted")
            result["sources_unchanged_after"] = True
            rec["status"] = "completed"
        except BaseException as exc:
            rec.update(status="failed",error=repr(exc))
            result["postflight_failures"].append({"name":"scientific_sources","error":repr(exc)})
        if result["postflight_failures"]:
            result.update(status="failed",acceptance=False)
        end = monotonic()
        if budget is not None:
            result["budget"] = budget.snapshot()
            result["science_seconds"] = end-budget.started
            result["new_transform_jets"] = budget.attempts.get("jet",{}).get("completed",0)
            result["new_transform_jet_attempts"] = budget.attempts.get("jet",{}).get("started",0)
            result["new_transform_jet_failed"] = budget.attempts.get("jet",{}).get("failed",0)
            if result["science_seconds"]>SCIENCE_SECONDS:
                result.update(status="failed",acceptance=False,deadline_exceeded=True)
        result["completed_new_frequency_leaves"] = sum(
            n.get("status")=="completed" for row in result["rows"] for n in row.get("new_leaves",[]))
        result["completed_time_cells"] = sum(
            c.get("status")=="completed" for row in result["rows"] for c in row.get("cells",[]))
        result["completed_channel_centers"] = sum(
            r.get("status")=="completed" for row in result["rows"] for c in row.get("cells",[])
            for r in c.get("channels",{}).values())
        result["completed_signed_time_integral_outputs"] = sum(
            int("signed_value_interval" in r)+int("signed_time_derivative_interval" in r)
            for row in result["rows"] for c in row.get("cells",[]) for r in c.get("channels",{}).values())
        result["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["elapsed_before_result_write_seconds"] = end-started
        result["trig_full_range_returns"] = engine.trig_full_range_returns if "engine" in locals() else None
        atomic_json(output/"RESULTS.json",result)
        raw = (output/"RESULTS.json").read_bytes()
        receipt = {
            "execution_id":result["execution_id"],"scientific_acceptance":result["acceptance"],
            "status":result["status"],"results_bytes":len(raw),
            "results_sha256":hashlib.sha256(raw).hexdigest(),
            "total_entrypoint_seconds":monotonic()-started,
            "completed_time_cells":result["completed_time_cells"],
            "completed_channel_centers":result["completed_channel_centers"],
            "completed_new_frequency_leaves":result["completed_new_frequency_leaves"],
            "new_transform_jets":result["new_transform_jets"],
            "new_transform_jet_attempts":result["new_transform_jet_attempts"],
            "completed_signed_time_integral_outputs":result["completed_signed_time_integral_outputs"],
            "scope":"one fixed true-frequency-refinement and signed-time qualification; original input computation costs remain separate",
        }
        atomic_json(output/"EXECUTION_RECEIPT.json",receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if result["acceptance"] else 2

if __name__=="__main__":
    sys.exit(main())
