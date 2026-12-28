#!/usr/bin/env python3
"""Bounded independent T8 saved-result verifier. Never imports study code."""
import argparse
import ast
import copy
from collections import Counter
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import statistics
import struct
import sys
import tarfile
import time

sys.dont_write_bytecode = True
CORE_SHA = "6364cc51fe5c4614947cd69b2853919cc0c3db9cb1f79566f216ee145b69c8b7"
PROTOCOL_SHA = "fad3db99d3256a61810450fac320c6f0ee062a12d8e5c262d66c65e203ae2229"
SEEDS = tuple(range(278001, 278025))
BASE = "monotone_backtracking"
GUARD = "armijo_a_guarded_backtracking"
FIXED = "fixed_monotone_gate"
ARMS = (BASE, GUARD, FIXED)
DOMAIN = "constructed_interior_families"
S = 1 << 32
B = 3865470566
STEP = 134217728
FLOOR = F(1, 10**12)
FACTOR = F(9, 16)
GUARD_STOP = "armijo_a_global_remainder_below_floor"
LIMITS = {"cpu_seconds":180,"wall_seconds":300,"internal_cpu_seconds":165,
          "internal_wall_seconds":280,"address_space_bytes":1073741824,
          "file_bytes":33554432,"compressed_artifact_bytes":67108864,
          "decoded_artifact_bytes":134217728,"archive_members":96,
          "individual_artifact_member_bytes":33554432,"native_calls":6912,
          "candidate_rows":3456,"guard_rows":1152,"world_proofs":72,
          "curvature_layers":720,"unique_model_world_evaluations":11000,
          "assessment_score_references":3072}
START_CPU = time.process_time()
START_WALL = time.monotonic()
COUNTS = Counter()
ANOMALIES = []
CONTEXT = "initialization"
CORE = None


class ReviewFailure(Exception):
    pass


def require(condition, message):
    COUNTS["independent_assertions"] += 1
    if not condition:
        raise ReviewFailure(CONTEXT + ": " + message)


def set_local_context(text):
    global CONTEXT
    CONTEXT = text
    if CORE is not None:
        CORE.set_context(text)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ReviewFailure("Duplicate JSON key: " + key)
            result[key] = value
        return result
    def bad_constant(value):
        raise ReviewFailure("Nonfinite JSON constant: " + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=bad_constant)


def json_lines(data):
    require(not data or data.endswith(b"\n"), "Append-only JSONL must end with newline")
    return [read_json(row) for row in data.splitlines() if row]


def int_value(value, label, low=-(1 << 63), high=(1 << 63)-1):
    require(type(value) is int and low <= value <= high, label + " must be a bounded integer, not bool")
    COUNTS["strict_integer_fields"] += 1
    return value


def bool_value(value, label):
    require(type(value) is bool, label + " must be bool")
    return value


def finite_float(value, label):
    require(type(value) is float and math.isfinite(value), label + " must be actual finite binary64")
    return value


def clock_value(value, label):
    finite_float(value, label)
    require(value >= 0, label + " must be nonnegative")
    return value


def exact_tree(actual, expected, label="value"):
    if type(expected) is dict:
        require(type(actual) is dict and set(actual) == set(expected), label + " fields")
        for key in expected:
            exact_tree(actual[key], expected[key], label + "/" + key)
    elif type(expected) in (list, tuple):
        require(type(actual) in (list, tuple) and len(actual) == len(expected), label + " length")
        for index, (left, right) in enumerate(zip(actual, expected)):
            exact_tree(left, right, label + "/" + str(index))
    elif type(expected) is float:
        require(type(actual) is float and struct.pack(">d", actual) == struct.pack(">d", expected),
                label + " binary64 bits")
    elif type(expected) is int:
        require(type(actual) is int and actual == expected, label + " strict integer")
    elif type(expected) is bool:
        require(type(actual) is bool and actual is expected, label + " boolean")
    else:
        require(type(actual) is type(expected) and actual == expected, label + " literal")


def budget():
    require(time.process_time()-START_CPU <= LIMITS["internal_cpu_seconds"], "CPU budget exhausted")
    require(time.monotonic()-START_WALL <= LIMITS["internal_wall_seconds"], "Wall budget exhausted")


def install_limits(preflight=False):
    def limit(signum, frame):
        raise ReviewFailure("Independent review signal budget: " + str(signum))
    signal.signal(signal.SIGALRM, limit)
    signal.signal(signal.SIGXCPU, limit)
    cpu, wall = (30,60) if preflight else (180,300)
    signal.alarm(wall-3)
    current_soft,current_hard = resource.getrlimit(resource.RLIMIT_CPU)
    hard = cpu if current_hard == resource.RLIM_INFINITY else min(cpu,current_hard)
    soft = hard-3
    if current_soft != resource.RLIM_INFINITY:
        soft = min(soft,current_soft)
    resource.setrlimit(resource.RLIMIT_CPU,(soft,hard))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    for constant,key in ((resource.RLIMIT_AS,"address_space_bytes"),(resource.RLIMIT_FSIZE,"file_bytes")):
        old_soft,old_hard = resource.getrlimit(constant)
        hard = LIMITS[key] if old_hard == resource.RLIM_INFINITY else min(old_hard,LIMITS[key])
        resource.setrlimit(constant,(hard,hard))


def load_core(path):
    global CORE, COUNTS, ANOMALIES
    data = path.read_bytes()
    require(sha(data) == CORE_SHA, "Exact published independent mathematical core required")
    spec = importlib.util.spec_from_file_location("independent_t7_review_core", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    CORE = module
    module.SEEDS = SEEDS
    module.ARMS = ARMS
    module.START_CPU = START_CPU
    module.START_WALL = START_WALL
    module.LIMITS["internal_cpu_stop_seconds"] = LIMITS["internal_cpu_seconds"]
    module.LIMITS["internal_wall_stop_seconds"] = LIMITS["internal_wall_seconds"]
    old_counts = COUNTS
    COUNTS = module.COUNTS
    COUNTS.update(old_counts)
    ANOMALIES = module.ANOMALIES
    module.exact_float_fields_equal = exact_tree
    for name in ("check","set_context","jread","lines","Model","verify_saved_bound","diagnostic",
                 "finite_vector","same_float","add","divide","acceptance64","diff","sub","mul",
                 "rat","encoded","sign","enclosed","sub64","floats_equal","DIAGNOSTIC_TOLERANCE","ZERO","TAU"):
        globals()[name] = getattr(module,name)
    globals()["exact_float_fields_equal"] = exact_tree


def fraction_string(text, label):
    require(type(text) is str and len(text) <= 8192 and re.fullmatch(r"-?\d+(?:/[1-9]\d*)?",text),
            label + " canonical rational text")
    value = F(text)
    require(str(value) == text, label + " reduced canonical rational")
    return value


def decimal_fraction(text, label):
    require(type(text) is str and len(text) <= 1024, label + " bounded decimal text")
    value = Decimal(text)
    require(value.is_finite() and abs(value.as_tuple().exponent) <= 1000, label + " finite bounded decimal")
    return F(value)


def pair(value, label):
    require(type(value) is list and len(value) == 2, label + " interval pair")
    result = tuple(decimal_fraction(x,label) for x in value)
    require(result[0] <= result[1], label + " ordered interval")
    return result


def fi_add(a,b):
    return (a[0]+b[0],a[1]+b[1])


def fi_neg(a):
    return (-a[1],-a[0])


def fi_mul(a,b):
    values = [x*y for x in a for y in b]
    return (min(values),max(values))


def fi_square(a):
    low = F(0) if a[0] <= 0 <= a[1] else min(a[0]*a[0],a[1]*a[1])
    return (low,max(a[0]*a[0],a[1]*a[1]))


def fp(x):
    return (F(x),F(x))


def contain(saved, exact, label):
    require(saved[0] <= exact[0] <= exact[1] <= saved[1], label + " exact local containment")
    COUNTS["fraction_local_enclosures"] += 1


def decimal_round(value, up=False, precision=80):
    value = F(value)
    if not value:
        return F(0)
    magnitude = abs(value)
    exponent = len(str(magnitude.numerator))-len(str(magnitude.denominator))
    power = F(10**exponent) if exponent >= 0 else F(1,10**(-exponent))
    if magnitude < power:
        exponent -= 1
    elif magnitude >= 10*power:
        exponent += 1
    place = exponent-precision+1
    unit = F(10**place) if place >= 0 else F(1,10**(-place))
    scaled = value/unit
    integer = -((-scaled.numerator)//scaled.denominator) if up else scaled.numerator//scaled.denominator
    return integer*unit


def directed_mean(values):
    total = F(0)
    for value in values:
        total = decimal_round(total+value)
    return decimal_round(total/len(values))


def scalar_coefficients(world):
    reward = world["reward"]; terminal = world["terminal"]
    require(reward[0] == reward[1], "Tied construction has identical reward rows")
    exact_tree(world["transition"],[[[0.75,0.25],[0.25,0.75]],[[0.75,0.25],[0.25,0.75]]],"Tied transition")
    exact_tree(world["initial"],[0.5,0.5],"Tied initial distribution")
    rm,rp = (F.from_float(finite_float(x,"reward")) for x in reward[0])
    tm,tp = (F.from_float(finite_float(x,"terminal")) for x in terminal)
    return {"c0":(rm+rp)/2,"c1":(rp-rm)/2,"z0":(tm+tp)/2,"z1":(tp-tm)/4,
            "beta":F.from_float(finite_float(world["beta"],"beta")),
            "gamma":F.from_float(finite_float(world["gamma"],"gamma"))}


def coefficient_key(coeff):
    return sha(json.dumps({key:str(value) for key,value in coeff.items()},sort_keys=True,separators=(",",":")).encode())


def verify_world_proof(record, coeff):
    require(set(record["coefficients_exact"]) == set(coeff), "All exact scalar coefficients")
    for name,value in coeff.items():
        require(fraction_string(record["coefficients_exact"][name],name) == value, "Actual binary64-derived coefficient "+name)
    require(int_value(record["horizon"],"proof horizon") == 10, "Horizon ten")
    box = pair(record["box"],"full Q32 box")
    expected_box = (-F(B,S),F(B,S))
    require(box == (decimal_round(expected_box[0]),decimal_round(expected_box[1],True)), "Exact outward full Q32 box")
    trace = record["trace"]
    require(type(trace) is list and len(trace) == 11, "All eleven curvature states")
    c0,c1,z0,z1,beta,gamma = (coeff[k] for k in ("c0","c1","z0","z1","beta","gamma"))
    ys=[];ds=[];hs=[];ks=[]
    for depth,row in enumerate(trace):
        int_value(row["depth"],"curvature depth",0,10)
        require(row["depth"] == depth,"Contiguous curvature depth")
        require(set(row) == ({"depth","value","first","second"} if depth == 0 else
                            {"depth","value","first","second","kappa_from_previous"}), "Curvature trace fields")
        ys.append(pair(row["value"],"y"));ds.append(pair(row["first"],"d"));hs.append(pair(row["second"],"h"))
        if depth == 0:
            contain(ys[0],fi_add(fp(z0),fi_mul(fp(z1),box)),"y0")
            contain(ds[0],fp(z1),"d0");contain(hs[0],fp(0),"h0")
            continue
        k=pair(row["kappa_from_previous"],"kappa");ks.append(k)
        contain(k,fi_add(fp(beta),fi_mul(fp(2*gamma),ys[depth-1])),"kappa")
        expected_y=fi_add(fi_add(fi_add(fp(c0),fi_mul(fp(c1),box)),fi_mul(fp(beta),ys[depth-1])),
                          fi_mul(fp(gamma),fi_square(ys[depth-1])))
        expected_d=fi_add(fp(c1),fi_mul(k,ds[depth-1]))
        expected_h=fi_add(fi_mul(fp(2*gamma),fi_square(ds[depth-1])),fi_mul(k,hs[depth-1]))
        contain(ys[depth],expected_y,"next y");contain(ds[depth],expected_d,"next d");contain(hs[depth],expected_h,"next h")
        COUNTS["curvature_layers"] += 1
        require(COUNTS["curvature_layers"] <= LIMITS["curvature_layers"],"Curvature-layer cap")
    require(pair(record["final_second_derivative"],"final h") == hs[-1],"Final H is saved terminal trace")
    ad = max(F(0),-hs[-1][1])
    require(decimal_fraction(record["mu_ad_lower"],"AD mu") == ad,"AD upper-H lower curvature")
    product_saved=decimal_fraction(record["mu_product_lower"],"product mu")
    product_possible=gamma<0 and all(k[0]>0 for k in ks)
    operations=12+15*10
    if product_possible:
        operations += 7
        exact_product=(-2*gamma)*z1*z1
        if exact_product>0:
            operations += 2*(10-1)
            for k in ks[1:]:
                exact_product *= k[0]
            product_interval=pair(record["mu_product_interval"],"mu product interval")
            contain(product_interval,fp(exact_product),"Positive kappa product")
            require(product_saved == max(F(0),product_interval[0]) and 0<=product_saved<=exact_product,
                    "Positive product is a valid downward lower bound")
        else:
            require(product_saved == 0,"Zero initial product supplies no positive lower bound")
    else:
        require(record["mu_product_interval"] is None and product_saved == 0,"Unproved product disabled")
    mu=max(ad,product_saved)
    require(decimal_fraction(record["mu_lower"],"world mu") == mu,"World maximum of two proved lower bounds")
    require(bool_value(record["proved"],"world proved") is (mu>0),"World proof flag")
    COUNTS["world_proofs"]+=1
    require(COUNTS["world_proofs"]<=LIMITS["world_proofs"],"World-proof cap")
    return mu,operations


def expected_guard_decision(mu_text, gradient):
    require(type(gradient) is list and len(gradient) == 2,"G endpoints")
    lo,hi=(F.from_float(finite_float(x,"G")) for x in gradient)
    require(lo<=hi,"Ordered G")
    result={"stop":False,"reason":"curvature_not_proved","gradient":gradient,
            "gradient_exact":[str(lo),str(hi)],"mu_lower":None}
    if mu_text is None:
        return result
    mu=decimal_fraction(mu_text,"family mu")
    require(mu>0,"Guard requires a positive lower curvature")
    magnitude=max(abs(lo),abs(hi))
    remainder=FACTOR*magnitude*magnitude/(2*mu)
    stop=remainder<FLOOR
    result.update({"stop":stop,"reason":"strict_remainder_below_floor" if stop else "remainder_not_strictly_below_floor",
                   "mu_lower":mu_text,"mu_exact":str(mu),"magnitude_exact":str(magnitude),"factor_exact":"9/16",
                   "remainder_upper_exact":str(remainder),"floor_exact":str(FLOOR),"comparison":"<"})
    return result


NUMERIC_SOURCE_PINS = {
 "t8/PROTOCOL.json":PROTOCOL_SHA,
 "t8/rules.py":"76d380410a7dffc14f0c925a458b09d5cc388513af382c2887491f706cef37b9",
 "t8/run_online_guard.py":"b1455c843bc96438f5b3b95a81ec3128337941b4020b7cf3c20c269f49698ace",
 "t8/guard_session.py":"33735fbcd9806eaf0e4f6902273ca1073c71943e14f3d4a30d9d561b4c724467",
 "t8/guard_curvature.py":"f49e641a2dd986a6d749f40dc35a4025ef5a846f7dd09a2272faebc6d5e2e11b",
 "t7/rules.py":"87adfff158db5366b2e2fc959339b749ae9d3d9beb82fff3ed47b0bdea5d3325",
 "t4/source/native_reference/program.elf":"89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099"}
BARRIER_FILES = {"TRAINING_INPUTS.json","FIT_RESULTS.json","FIT_RESULTS.jsonl","FIT_COSTS.jsonl",
 "FIT_COSTS_FINAL.json","NATIVE_RECEIPT.json","CANDIDATE_CURVES.jsonl","NATIVE_CALLS.jsonl",
 "CURVATURE_PROOFS.jsonl","GUARD_CHECKS.jsonl","TRAINING_PATH_COMPARISON.json"}
NUMERICAL_CANDIDATE_FIELDS = (
 "candidate_index","step_q32","next_step_q32","parameters_q32","candidate_parameters_q32",
 "next_parameters_q32","raw_gradient","normalization_scale","normalized_direction","reference_gradient",
 "gradient_dot_reference","reference_dot_actual_candidate","native_wrapper_input","native_delta_q32",
 "training_before","training_candidate","observed_candidate_change","accepted","decision_reason",
 "accepted_state_change","current_interval","candidate_interval","acceptance")


def function_node(text,name):
    nodes=[node for node in ast.parse(text).body if isinstance(node,ast.FunctionDef) and node.name==name]
    require(len(nodes)==1,"Unique function "+name)
    return nodes[0]


def ast_dump(node):
    return ast.dump(node,include_attributes=False)


def verify_numerical_ast(study_root):
    set_local_context("independent static guard versus frozen original fit")
    original_text=(study_root/"t7/rules.py").read_text()
    new_text=(study_root/"t8/rules.py").read_text()
    original=function_node(original_text,"fit")
    candidate=copy.deepcopy(function_node(new_text,"guarded_fit"))
    require([a.arg for a in candidate.args.args]==[a.arg for a in original.args.args]+["guard_state","proof_budget"],
            "Only disclosed extra guard arguments")
    candidate.name="fit";candidate.args.args=candidate.args.args[:-2]
    setup=branch=labels=metadata=0
    body=[]
    for node in candidate.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id=="guard":
            expected=ast.parse("guard = GuardSession(seed, data, protocol, guard_state, proof_budget)").body[0]
            require(ast_dump(node)==ast_dump(expected),"Disclosed guard setup")
            setup+=1
            continue
        if isinstance(node,ast.For):
            expected=ast.parse('guard_decision = guard.check(index, raw, current_bound, step)\nif guard_decision["stop"]:\n    stop_reason = "armijo_a_global_remainder_below_floor"\n    break').body
            require([ast_dump(x) for x in node.body[:2]]==[ast_dump(x) for x in expected],"Guard precedes original diagnostics")
            node.body=node.body[2:];branch+=1
        body.append(node)
    candidate.body=body
    for node in ast.walk(candidate):
        if not isinstance(node,ast.Dict):
            continue
        keys=[];values=[]
        for key,value in zip(node.keys,node.values):
            if isinstance(key,ast.Constant) and key.value in ("guard","algorithm_rule"):
                expected=ast.parse("guard.summary()" if key.value=="guard" else "arm",mode="eval").body
                require(ast_dump(value)==ast_dump(expected),"Disclosed result metadata only")
                metadata+=1
                continue
            if isinstance(key,ast.Constant) and key.value=="arm":
                require(isinstance(value,ast.Name) and value.id=="GUARDED_ARM","Explicit report-arm label")
                value=ast.Name(id="arm",ctx=ast.Load());labels+=1
            keys.append(key);values.append(value)
        node.keys,node.values=keys,values
    require((setup,branch,labels,metadata)==(1,1,2,2),"Exact disclosed insertion counts")
    require(ast_dump(candidate)==ast_dump(original),"Original numerical AST wholly preserved")
    expected_dispatch='''def run_fit(domain, seed, arm, data, protocol, native, curves, guard_state, proof_budget):
    if arm in ("monotone_backtracking", "fixed_monotone_gate"):
        return frozen_rules.fit(domain, seed, arm, data, protocol, native, curves)
    if arm == GUARDED_ARM:
        return guarded_fit(domain, seed, "monotone_backtracking", data, protocol, native, curves, guard_state, proof_budget)
    raise ValueError("Unexpected predeclared T8 arm")
'''
    require(ast_dump(function_node(new_text,"run_fit"))==ast_dump(function_node(expected_dispatch,"run_fit")),
            "Baseline/fixed direct original dispatch and guarded algorithm arm")
    aliases={node.targets[0].id:node.value for node in ast.parse(new_text).body
             if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name)}
    for name in ("diagnostics","score","S","acceptance_bounds","training_bounds","subtract","summarize"):
        require(ast_dump(aliases[name])==ast_dump(ast.parse("frozen_rules."+name,mode="eval").body),"Frozen numerical alias "+name)
    main=function_node((study_root/"t8/run_online_guard.py").read_text(),"main")
    world_calls=sorted(node.lineno for node in ast.walk(main) if isinstance(node,ast.Call)
                       and isinstance(node.func,ast.Name) and node.func.id=="worlds")
    barriers=[node.lineno for node in ast.walk(main) if isinstance(node,ast.Call)
              and isinstance(node.func,ast.Name) and node.func.id=="save"
              and any(isinstance(child,ast.Constant) and child.value=="PREASSESSMENT_BARRIER.json"
                      for arg in node.args for child in ast.walk(arg))]
    require(len(world_calls)==2 and len(barriers)==1 and world_calls[0]<barriers[0]<world_calls[1],
            "Frozen main creates assessment only after the persisted barrier")
    return {"numerical_ast_equal_after_exact_disclosed_insertions":True,
            "guard_before_diagnostics":True,"baseline_fixed_direct_original_dispatch":True,
            "report_and_algorithm_arms_separated":True,"assessment_generation_after_barrier_in_source":True,
            "removed_setup":setup,"removed_entry_branch":branch,"changed_labels":labels,"removed_metadata":metadata}


def verify_known_sources(study_root,inputs):
    for name,expected in NUMERIC_SOURCE_PINS.items():
        path=study_root/name
        require(path.is_file() and not path.is_symlink(),"Regular known source "+name)
        data=path.read_bytes()
        require(sha(data)==expected,"Recovered original numerical source identity "+name)
        inputs[str(path.resolve())]=expected
    return read_json((study_root/"t8/PROTOCOL.json").read_bytes())


def safe_archive(data):
    require(len(data)<=LIMITS["compressed_artifact_bytes"],"Compressed archive cap")
    files={};decoded=0
    with tarfile.open(fileobj=io.BytesIO(data),mode="r|gz") as archive:
        for member in archive:
            require(len(files)<LIMITS["archive_members"],"Archive member count cap")
            name=PurePosixPath(member.name)
            require(member.isfile() and not name.is_absolute() and ".." not in name.parts
                    and "." not in name.parts and member.name==str(name),"Regular canonical relative archive member")
            require(member.name not in files,"Unique archive member")
            require(0<=member.size<=LIMITS["individual_artifact_member_bytes"],"Member byte cap")
            decoded+=member.size
            require(decoded<=LIMITS["decoded_artifact_bytes"],"Decoded archive cap")
            content=archive.extractfile(member).read(member.size+1)
            require(len(content)==member.size,"Exact archive member length")
            files[member.name]=content
    require("OUTPUT_MANIFEST.json" in files,"Complete output manifest required")
    manifest=read_json(files["OUTPUT_MANIFEST.json"])
    require(set(manifest)==set(files)-{"OUTPUT_MANIFEST.json"},"Output manifest covers all members")
    for name,data in files.items():
        if name!="OUTPUT_MANIFEST.json":
            exact_tree(manifest[name],{"bytes":len(data),"sha256":sha(data)},"Output member "+name)
    for name,data in files.items():
        if name.endswith(".json"):
            read_json(data)
        elif name.endswith(".jsonl"):
            json_lines(data)
    return files


def bound_input(path,descriptor,inputs,cap=67108864):
    require(path.is_file() and not path.is_symlink(),"Regular pinned input "+str(path))
    size=path.stat().st_size
    require(type(descriptor.get("bytes")) is int and size==descriptor["bytes"] and size<=cap,"Pinned input byte length")
    data=path.read_bytes()
    require(type(descriptor.get("sha256")) is str and sha(data)==descriptor["sha256"],"Pinned input SHA256")
    inputs[str(path.resolve())]=sha(data)
    return data


def verify_attempt(args,study_root,protocol,inputs):
    set_local_context("source lock and one saved attempt binding")
    binding_data=args.binding.read_bytes()
    require(re.fullmatch(r"[0-9a-f]{64}",args.binding_sha256 or "") and sha(binding_data)==args.binding_sha256,
            "Externally supplied exact binding SHA256")
    inputs[str(args.binding.resolve())]=sha(binding_data)
    binding=read_json(binding_data)
    require(binding["schema"]=="hepta.cell.T8.independent-review.attempt-binding.v1","Binding schema")
    require(type(binding["attempt_id"]) is str and bool(binding["attempt_id"]),"Unique attempt identity")
    require(re.fullmatch(r"[0-9a-f]{40}",binding["freeze_commit"]),"Full published freeze commit")
    require(binding["execution_mode"] in ("owned-cloud","local-bounded"),"Declared execution mode")
    require(binding["scientific_attempts"]==1 and type(binding["scientific_attempts"]) is int,"One scientific attempt")
    lock_path=study_root/"t8/SOURCE_LOCK.json"
    lock_data=bound_input(lock_path,binding["study_source_lock"],inputs,1048576)
    lock=read_json(lock_data)
    require(type(lock["files"]) is dict and 1<=len(lock["files"])<=64,"Bounded complete study source lock")
    canonical={};total=0
    for relative,digest in lock["files"].items():
        path=(study_root/"t8"/relative).resolve()
        require(path.is_relative_to(study_root.resolve()) and path.is_file() and not path.is_symlink(),"Source path confined to frozen study tree")
        raw=path.read_bytes();total+=len(raw)
        require(len(raw)<=4194304 and total<=8388608 and sha(raw)==digest,"Locked source identity "+relative)
        inputs[str(path)]=digest
        canonical[path.relative_to(study_root.resolve()).as_posix()]=raw
    require(all(name in canonical for name in NUMERIC_SOURCE_PINS),"Source lock covers all numerical dependencies")
    canonical["t8/SOURCE_LOCK.json"]=lock_data
    artifact=bound_input(args.artifact,binding["artifact"],inputs)
    files=safe_archive(artifact)
    require(files["t8/SOURCE_LOCK.json"]==lock_data and files["t8/PROTOCOL.json"]==(study_root/"t8/PROTOCOL.json").read_bytes(),
            "Actual archive source lock and protocol match frozen originals")
    if "PAYLOAD_MANIFEST.json" in files:
        payload=read_json(files["PAYLOAD_MANIFEST.json"])
        require(set(payload["files"])==set(canonical),"Payload covers exactly locked source set")
        require(payload["T8_source_lock_sha256"]==sha(lock_data),"Payload study source lock")
        for name,data in canonical.items():
            exact_tree(payload["files"][name],{"bytes":len(data),"sha256":sha(data)},"Payload source "+name)
    execution_name="CLOUD_EXECUTION.json" if binding["execution_mode"]=="owned-cloud" else "EXECUTION.json"
    execution=read_json(files[execution_name])
    require(execution["source_lock_sha256"]==sha(lock_data),"Executed source lock")
    exact_tree(execution["limits"],protocol["limits"],"Actual execution limits")
    require(execution["successful_child"] is True and execution["timeout"] is False and type(execution["exit_code"]) is int
            and execution["exit_code"]==0 and execution["result_exists"] is True,"Complete successful child evidence")
    if binding["execution_mode"]=="owned-cloud":
        require(execution["child_started"] is True and execution["source_verification_completed"] is True
                and execution["changed_payload_files"]==[],"Complete cloud source verification")
        require(execution["payload_manifest_sha256"]==sha(files["PAYLOAD_MANIFEST.json"]),"Executed payload manifest")
    else:
        require(execution["changed_sources_after_execution"]==[] and execution["protocol_modified_after_start"] is False,
                "Local source unchanged after execution")
        require(execution["freeze_commit_supplied_by_root"]==binding["freeze_commit"],"Local execution froze declared commit")
    overrides={}
    for item in args.input:
        key,separator,value=item.partition("=")
        require(separator and key not in overrides,"Unique KEY=PATH override")
        overrides[key]=Path(value)
    records={}
    require(set(overrides)<=set(binding.get("records",{})),"Overrides use only frozen record keys")
    for key,descriptor in binding.get("records",{}).items():
        require(type(key) is str and re.fullmatch(r"[a-zA-Z0-9_-]+",key),"Record key")
        path=overrides.get(key,Path(descriptor["path"]))
        records[key]=read_json(bound_input(path,descriptor,inputs,4194304))
    required={"RESULT.json","TRAINING_INPUTS.json","ASSESSMENT_INPUTS.json","FIT_RESULTS.json","FIT_RESULTS.jsonl",
              "FIT_COSTS.jsonl","FIT_COSTS_FINAL.json","PREASSESSMENT_BARRIER.json","NATIVE_RECEIPT.json",
              "NATIVE_CALLS.jsonl","CANDIDATE_CURVES.jsonl","CURVATURE_PROOFS.jsonl","GUARD_CHECKS.jsonl",
              "TRAINING_PATH_COMPARISON.json","CHILD_ENVIRONMENT.json","INTERVAL_CHECKS.json"}
    require(all("results/"+name in files for name in required),"Complete all-outcome T8 result files")
    return binding,files,execution,records


def prevalidate_saved_types(files):
    set_local_context("strict saved types before independent numerical reconstruction")
    fits=read_json(files["results/FIT_RESULTS.json"]);curves=json_lines(files["results/CANDIDATE_CURVES.jsonl"])
    count_fields=("seed","candidate_proposals","accepted_proposals","rejected_proposals","unused_candidate_budget","native_calls",
      "final_step_q32","zero_actual_updates","candidate_objective_decreases","accepted_objective_decreases","certified_accepted_steps",
      "gradient_wrong_directions","adverse_first_order_candidates","repeated_accepted_states","accepted_two_cycles",
      "native_sequence_start","native_sequence_end")
    float_fields=("initial_training_ndu","final_training_ndu","observed_training_gain",
                  "training_cpu_seconds_including_all_diagnostics","training_wall_seconds_including_all_diagnostics")
    def qvector(row,name):
        require(type(row[name]) is list and len(row[name])==2,name+" vector length")
        for value in row[name]:
            int_value(value,name)
    def bound(row,name):
        require(set(row[name])=={"utility","tied_derivative"},name+" bound fields")
        for endpoints in row[name].values():
            require(type(endpoints) is list and len(endpoints)==2,name+" endpoints")
            for value in endpoints:finite_float(value,name)
    require(type(fits) is list and len(fits)==72,"All 72 fit summaries")
    for row in fits:
        for name in count_fields:int_value(row[name],name,0)
        for name in float_fields:finite_float(row[name],name)
        bool_value(row["native_range_empty"],"native_range_empty")
        qvector(row,"parameters_q32")
        require(type(row["logical_counts"]) is dict,"Logical count fields")
        for name,value in row["logical_counts"].items():int_value(value,name,0)
        bound(row,"initial_interval");bound(row,"final_interval")
        if row["arm"]==GUARD:
            summary=row["guard"]
            for name in ("checks","distinct_state_checks","cache_hits","true_stops","unique_world_propagations","interval_operations"):
                int_value(summary[name],name,0)
            bool_value(summary["enabled"],"guard enabled")
            bool_value(summary["first_helper_import_in_this_fit"],"first guard import")
        else:
            require("guard" not in row,"Only guarded arm has guard metadata")
    require(len(curves)<=LIMITS["candidate_rows"],"Candidate rows cap")
    for row in curves:
        for name in ("seed","candidate_index","step_q32","next_step_q32","native_sequence_start","native_sequence_end"):
            int_value(row[name],name,0)
        for name in ("parameters_q32","candidate_parameters_q32","next_parameters_q32","native_delta_q32"):qvector(row,name)
        for name in ("normalization_scale","gradient_dot_reference","reference_dot_actual_candidate",
                     "training_before","training_candidate","observed_candidate_change","accepted_state_change"):
            finite_float(row[name],name)
        bool_value(row["accepted"],"candidate accepted")
        bool_value(row["acceptance"]["certified_acceptance"],"certified gate")
        bound(row,"current_interval");bound(row,"candidate_interval")
    events=json_lines(files["results/NATIVE_CALLS.jsonl"])
    require(len(events)<=2*LIMITS["native_calls"],"Native events cap")
    for row in events:
        int_value(row["sequence"],"native sequence",1)
        int_value(row["monotonic_ns"],"native monotonic clock",0)
        require(row["phase"] in ("intent","returned"),"Known native event")
        int_value(row["expected" if row["phase"]=="intent" else "value"],"native expected/value")
        if row["phase"]=="intent":
            require(type(row["arguments"]) is list and len(row["arguments"])==6,"Six native arguments")
            for value in row["arguments"]:int_value(value,"native argument")
            finite_float(row["input_gradient"],"native input gradient")
    receipt=read_json(files["results/NATIVE_RECEIPT.json"])
    for name in ("calls","mismatches"):int_value(receipt[name],"native receipt "+name,0)
    for name in ("intent_sequences","validated_return_sequences","bytes"):
        int_value(receipt["journal"][name],"journal "+name,0)
    training=read_json(files["results/TRAINING_INPUTS.json"]);assessment=read_json(files["results/ASSESSMENT_INPUTS.json"])
    require(training["same_catalog_fresh_draws"] is True and training["unconditional_generation"] is True,"Unconditional same-catalog fresh draws")
    for mapping in (training["worlds"],assessment):
        for worlds in mapping.values():
            for world in worlds:
                int_value(world["construction"]["world_index"],"world_index",0,31)
                int_value(world["construction"]["jitter_numerator"],"jitter",-1,1)
    return {"fits":len(fits),"candidate_rows":len(curves),"native_events":len(events)}

def verify_fits(protocol,files,model,native,calls):
    set_context('fit append-only records, barrier, and complete curve ordering')
    fits=jread(files['results/FIT_RESULTS.json'])
    append_records=lines(files['results/FIT_RESULTS.jsonl'])
    check(fits==append_records and len(fits)==72,'All 72 completed-fit records preserved identically in JSONL and final JSON')
    expected_order=[]
    for index,seed in enumerate(SEEDS):
        offset=index%3
        expected_order.extend((seed,arm) for arm in ARMS[offset:]+ARMS[:offset])
    check([(row['seed'],row['arm']) for row in fits]==expected_order,'Declared rotated execution order without missing fits')
    barrier=jread(files['results/PREASSESSMENT_BARRIER.json'])
    expected_names={'FIT_RESULTS.json','FIT_RESULTS.jsonl','NATIVE_RECEIPT.json','TRAINING_INPUTS.json',
                    'CANDIDATE_CURVES.jsonl','NATIVE_CALLS.jsonl','FIT_COSTS.jsonl','FIT_COSTS_FINAL.json',
                    'CURVATURE_PROOFS.jsonl','GUARD_CHECKS.jsonl','TRAINING_PATH_COMPARISON.json'}
    exact_tree(barrier['exact_seed_arm_coverage'],[[seed,arm] for seed,arm in sorted(expected_order)],'Barrier exact coverage')
    require(barrier['all_fit_paths_retained_regardless_of_outcome'] is True,'Barrier retains every outcome')
    check(barrier['completed_fits']==barrier['expected_fits']==72 and barrier['assessment_generated'] is False,
          'Saved preassessment barrier records every completed fit')
    check(set(barrier['files'])==expected_names,'Preassessment barrier file set')
    for name in expected_names:check(barrier['files'][name]==sha(files['results/'+name]),'Preassessment identity '+name)
    curves=lines(files['results/CANDIDATE_CURVES.jsonl'])
    check(len(curves)<=3456,'Complete curves within 72*48 candidate cap')
    position=0;next_sequence=1;by_key={};curve_groups={};reports=[];independent_candidate_trace=[]
    for fit in fits:
        seed,arm=fit['seed'],fit['arm'];set_context(f'fit {seed} {arm}')
        algorithm_arm=BASE if arm==GUARD else arm
        require(fit['algorithm_rule']==algorithm_arm,'Report arm remains separate from algorithm arm')
        fit_sequence_start=next_sequence
        check(fit['domain']==DOMAIN,'Declared training domain')
        n=fit['candidate_proposals'];check(type(n) is int and 0<=n<=48,'Candidate budget per fit')
        history=curves[position:position+n];position+=n
        check(len(history)==n and all((row['seed'],row['arm'],row['domain'])==(seed,arm,DOMAIN) for row in history),
              'Candidate journal belongs to the next complete fit')
        raw=[0,0];step=STEP;accepted_history=[(0,0)];seen={(0,0)};derived=Counter()
        exact_gain_signs=Counter();computed_zero_report=None
        current=model.mean('training',seed,raw)
        initial_fresh=current;current_bound=fit['initial_interval'];current_float=fit['initial_training_ndu']
        verify_saved_bound(current_bound,current,'Initial saved interval')
        diagnostic(current_float,current[0],'Initial training objective')
        terminal=None
        for index,row in enumerate(history,1):
            set_context(f'candidate {seed} {arm} {index}')
            check(terminal is None,'No candidate after a deterministic stopping condition')
            check(row['candidate_index']==index,'Contiguous within-fit candidate index')
            check(row['step_q32']==step and 1<=step<=STEP,'Declared current step')
            check(row['parameters_q32']==raw,'Candidate starts from the retained accepted state')
            exact_float_fields_equal(row['current_interval'],current_bound,'Current bound remains attached to retained state')
            verify_saved_bound(row['current_interval'],current,'Current training interval')
            gradient=row['raw_gradient'];reference=row['reference_gradient'];direction=row['normalized_direction']
            finite_vector(gradient,2,'Finite shared raw gradient');finite_vector(reference,2,'Finite reference gradient')
            finite_vector(direction,2,'Finite normalized direction')
            check(gradient[0]==gradient[1],'Exactly shared gradient coordinates')
            scale=max(map(abs,gradient));check(scale>0,'Recorded proposal has a nonzero computed gradient')
            same_float(row['normalization_scale'],scale,'Normalization follows averaging')
            expected_direction=[x/scale for x in gradient]
            exact_float_fields_equal(direction,expected_direction,'Max-absolute normalized shared gradient')
            check(direction[0]==direction[1] and abs(direction[0])==1.0,'Shared normalization produces equal unit coordinates')
            tied_gradient=add(current[1],current[2]);shared=divide(tied_gradient,2)
            for j in range(2):
                diagnostic(gradient[j],shared,'Shared gradient compared with independent tied sensitivity')
                diagnostic(reference[j],current[j+1],'Reference partial sensitivity')
            wrapper=[-x for x in direction]
            exact_float_fields_equal(row['native_wrapper_input'],wrapper,'Native wrapper gradient sign')
            check(row['native_sequence_start']==next_sequence and row['native_sequence_end']==next_sequence+1,
                  'Exactly two consecutive native scalar calls assigned to candidate')
            deltas=[]
            for j in range(2):
                call=calls[next_sequence+j]
                expected_arguments=[round(wrapper[j]*S),-S,step,S,-STEP,STEP]
                check(call['arguments']==expected_arguments,'Native arguments match the candidate, coordinate and step')
                same_float(call['input_gradient'],wrapper[j],'Journal gradient matches candidate wrapper')
                deltas.append(call['value'])
            next_sequence+=2
            check(row['native_delta_q32']==deltas and max(map(abs,deltas))==step,'Returned tied update magnitude')
            proposed=[max(-B,min(B,raw[j]+deltas[j])) for j in range(2)]
            check(row['candidate_parameters_q32']==proposed and proposed[0]==proposed[1],'Exact Q32 projection')
            candidate=model.mean('training',seed,proposed)
            verify_saved_bound(row['candidate_interval'],candidate,'Candidate training interval')
            diagnostic(row['training_before'],current[0],'Logged training-before objective')
            diagnostic(row['training_candidate'],candidate[0],'Logged candidate objective')
            check(abs(row['training_before']-current_float)<=1e-12,'Retained-state score agrees with current diagnostics',fatal=False)
            observed=row['training_candidate']-row['training_before']
            same_float(row['observed_candidate_change'],observed,'Observed candidate difference uses saved float objectives')
            directional_dot=sum(direction[j]*reference[j] for j in range(2))
            actual_dot=sum(reference[j]*(proposed[j]-raw[j])/S for j in range(2))
            same_float(row['gradient_dot_reference'],directional_dot,'Reference dot normalized direction')
            same_float(row['reference_dot_actual_candidate'],actual_dot,'Reference dot actual projected update')
            computed=acceptance64(current_bound,row['candidate_interval'],raw,proposed)
            exact_float_fields_equal(row['acceptance'],computed,'Identical outward binary64 gate arithmetic')
            zero_actual=proposed==raw
            take=not zero_actual and (arm=='fixed_unconditional' or computed['certified_acceptance'])
            reason=('zero_actual_update_stop' if zero_actual else 'fixed_nonzero_proposal_accepted'
                    if arm=='fixed_unconditional' else 'certified_armijo_plus_floor'
                    if take else 'armijo_or_floor_not_certified')
            check(row['accepted'] is take and row['decision_reason']==reason,'Arm decision matches its frozen gate')
            next_step=max(1,step//2) if algorithm_arm=='monotone_backtracking' and not take and not zero_actual else step
            check(row['next_step_q32']==next_step,'Rejection halves adaptive step permanently; acceptance does not reset it')
            expected_next=proposed if take else raw
            check(row['next_parameters_q32']==expected_next,'Accepted or retained next Q32 state')
            same_float(row['accepted_state_change'],observed if take else 0.0,'Rejected proposal does not change accepted score')
            true_gain=diff(candidate[0],current[0],zero_actual)
            true_direction=mul(tied_gradient,rat(F(proposed[0]-raw[0],S)))
            true_threshold=F(1,4)*max(F(0),F(true_direction[1]))+TAU
            rigorous_gate=F(true_direction[0])>0 and F(true_gain[0])>=true_threshold
            if computed['certified_acceptance']:
                check(rigorous_gate,'Every saved passing gate independently satisfies positive derivative and exact Armijo plus floor',fatal=False)
                COUNTS['independent_passing_gate_checks']+=1
            if take and arm!='fixed_unconditional':
                check(rigorous_gate,'Every gated accepted move independently satisfies the exact acceptance inequalities',fatal=False)
                COUNTS['independent_gated_accepted_checks']+=1
            gain_sign=sign(true_gain);exact_gain_signs[gain_sign]+=1
            derived['gradient_wrong_directions']+=directional_dot<0
            derived['adverse_first_order_candidates']+=actual_dot<0
            derived['candidate_objective_decreases']+=observed<-1e-12
            derived['zero_actual_updates']+=zero_actual
            if take:
                derived['accepted_proposals']+=1
                derived['accepted_objective_decreases']+=observed<-1e-12
                derived['certified_accepted_steps']+=computed['certified_acceptance']
                derived['repeated_accepted_states']+=tuple(proposed) in seen
                if len(accepted_history)>=2:
                    derived['accepted_two_cycles']+=tuple(proposed)==accepted_history[-2] and tuple(proposed)!=accepted_history[-1]
                seen.add(tuple(proposed));accepted_history.append(tuple(proposed))
                raw=proposed;current=candidate;current_float=row['training_candidate'];current_bound=row['candidate_interval']
            else:derived['rejected_proposals']+=1
            if zero_actual:terminal='zero_actual_update'
            elif not take and arm=='fixed_monotone_gate':terminal='unchanged_fixed_proposal_rejected'
            elif not take and algorithm_arm=='monotone_backtracking' and step==1:terminal='minimum_step_rejected'
            if terminal is None:step=next_step
            independent_candidate_trace.append({'seed':seed,'arm':arm,'candidate_index':index,'accepted':take,
                'independent_gain':encoded(true_gain),'independent_directional_derivative':encoded(true_direction),
                'independent_required_gain_upper_exact':str(true_threshold),
                'independent_gate_sufficient':rigorous_gate,'gain_sign':gain_sign})
            COUNTS['candidate_decisions_checked']+=1
        set_context(f'fit endpoint {seed} {arm}')
        if terminal is None:
            if n==48:terminal='candidate_budget_exhausted'
            elif arm==GUARD and fit['guard']['true_stops']==1:
                terminal=GUARD_STOP
            else:
                terminal='computed_zero_shared_gradient'
                derivative=add(current[1],current[2])
                check(F(derivative[0])-2*DIAGNOSTIC_TOLERANCE<=0<=F(derivative[1])+2*DIAGNOSTIC_TOLERANCE,
                      'Computed-zero halt is consistent with the independently bounded derivative at diagnostic tolerance',fatal=False)
                computed_zero_report={'independent_tied_derivative':encoded(derivative),
                    'exact_stationarity_proved':derivative==ZERO,
                    'limitation':'No candidate row is emitted for the final computed-zero diagnostic. Its exact float intermediate is not independently observable.'}
        check(fit['stop_reason']==terminal,'Stop classification follows complete retained candidate path')
        require(fit['native_sequence_start']==fit_sequence_start and fit['native_sequence_end']==next_sequence-1,
                'Complete fit native sequence range')
        require(fit['native_range_empty'] is (n==0),'Explicit empty fit range')
        derived.update({'candidate_proposals':n,'unused_candidate_budget':48-n,'native_calls':2*n})
        fields=['candidate_proposals','accepted_proposals','rejected_proposals','unused_candidate_budget','native_calls',
                'zero_actual_updates','candidate_objective_decreases','accepted_objective_decreases','certified_accepted_steps',
                'gradient_wrong_directions','adverse_first_order_candidates','repeated_accepted_states','accepted_two_cycles']
        for field in fields:check(fit[field]==derived[field],'Exact complete fit counter '+field)
        check(derived['accepted_proposals']+derived['rejected_proposals']==n,'Every proposed candidate charged once')
        if arm!='fixed_unconditional':
            check(derived['accepted_objective_decreases']==derived['repeated_accepted_states']==derived['accepted_two_cycles']==0,
                  'Gated accepted trajectory has no saved decrease, repetition or two-cycle')
        check(fit['parameters_q32']==raw and fit['final_step_q32']==step,'Final state and step')
        exact_float_fields_equal(fit['parameters'],[x/S for x in raw],'Final exact Q32 coordinates rendered as binary64')
        exact_float_fields_equal(fit['final_interval'],current_bound,'Final interval belongs to the last accepted state')
        verify_saved_bound(fit['final_interval'],current,'Final independently recomputed interval')
        diagnostic(fit['final_training_ndu'],current[0],'Final training objective')
        same_float(fit['final_training_ndu'],current_float,'Final deterministic score reproduces last accepted score')
        same_float(fit['observed_training_gain'],fit['final_training_ndu']-fit['initial_training_ndu'],'Reported training gain')
        exact_float_fields_equal(fit['final_training_gain_interval'],sub64(current_bound['utility'],fit['initial_interval']['utility']),
                                 'Reported outward final gain')
        enclosed(fit['final_training_gain_interval'],diff(current[0],initial_fresh[0],raw==[0,0]),'Final gain encloses independent value')
        batches=n+(terminal=='computed_zero_shared_gradient')
        logical={'gradient_world_evaluations':12*batches,'reference_world_evaluations':12*batches,
                 'candidate_world_scores':12*n,'interval_world_evaluations':12*(1+n),
                 'initial_and_final_world_scores':24,'native_scalar_calls':2*n,'horizon':10}
        check(fit['logical_counts']==logical,'All accepted, rejected, stopped and initial/final evaluation costs counted')
        for clock in ['cpu','wall']:
            value=fit['training_'+clock+'_seconds_including_all_diagnostics']
            check(type(value) is float and math.isfinite(value) and value>=0,'Finite nonnegative per-fit clock')
        reports.append({'seed':seed,'arm':arm,'counts':{field:derived[field] for field in fields},
                        'logical_counts':logical,'stop_reason':terminal,'final_parameters_q32':raw,
                        'final_step_q32':step,'independent_final_utility':encoded(current[0]),
                        'independent_final_tied_derivative':encoded(add(current[1],current[2])),
                        'independent_candidate_gain_sign_counts':dict(exact_gain_signs),
                        'computed_zero_stop_observability':computed_zero_report})
        by_key[(seed,arm)]=fit;curve_groups[(seed,arm)]=history
    check(position==len(curves),'No ignored, duplicated or trailing candidate curves')
    check(next_sequence==native['calls']+1 and set(calls)==set(range(1,next_sequence)),
          'All native calls are accounted for exactly once by candidate coordinates')
    check(sum(fit['native_calls'] for fit in fits)==native['calls'],'Actual complete fit/native call total')
    return fits,by_key,curve_groups,reports,independent_candidate_trace



def check_cost_pair(value,label):
    require(type(value) is dict and set(value)=={"cpu_seconds","wall_seconds"},label+" clocks")
    for clock in value:
        clock_value(value[clock],label+"/"+clock)


def verify_guards(files,model,fits,by_key,groups):
    set_local_context("all new coefficient curvature proofs and online guard decisions")
    training=read_json(files["results/TRAINING_INPUTS.json"])["worlds"]
    proofs=json_lines(files["results/CURVATURE_PROOFS.jsonl"])
    guards=json_lines(files["results/GUARD_CHECKS.jsonl"])
    ordered_fits=[fit for fit in fits if fit["arm"]==GUARD]
    require(len(proofs)==len(ordered_fits)==24,"One fresh curvature proof per guarded fit")
    require(len(guards)<=LIMITS["guard_rows"],"Guard-entry cap")
    proof_by_seed={};world_total=0;proof_reports=[]
    for number,(row,fit) in enumerate(zip(proofs,ordered_fits)):
        seed=fit["seed"];set_local_context("curvature proof family "+str(seed))
        exact_tree([row["seed"],row["arm"],row["algorithm_rule"]],[seed,GUARD,BASE],"Proof report/algorithm identity")
        require(row["first_helper_import_in_this_fit"] is (number==0),"First arithmetic import is inside the first guarded fit")
        int_value(row["global_world_propagations_before"],"global proof start",0,72)
        int_value(row["global_world_propagations_after"],"global proof end",0,72)
        require(row["global_world_propagations_before"]==world_total,"Proof global budget starts at retained total")
        proof=row["proof"]
        require(proof["schema"]=="hepta.cell.T8.curvature.v1","Curvature schema")
        exact_tree({key:proof[key] for key in ("precision","world_count","new_state_point_evaluations","subintervals_used")},
                   {"precision":80,"world_count":12,"new_state_point_evaluations":0,"subintervals_used":1},"Curvature scope")
        coeffs=[scalar_coefficients(world) for world in training[str(seed)]]
        keys=[coefficient_key(coeff) for coeff in coeffs]
        exact_tree(proof["ordered_world_keys"],keys,"Actual twelve saved coefficient identities")
        exact_tree(proof["multiplicities"],dict(Counter(keys)),"Actual twelve-sample multiplicity")
        require(type(proof["worlds"]) is dict and set(proof["worlds"])==set(keys) and 1<=len(set(keys))<=3,
                "All and only actual distinct training coefficient worlds")
        lower={};operations=2
        for key,coeff in dict(zip(keys,coeffs)).items():
            lower[key],nops=verify_world_proof(proof["worlds"][key],coeff);operations+=nops
        all_proved=all(value>0 for value in lower.values())
        require(bool_value(proof["all_worlds_proved"],"all-world proof") is all_proved,
                "No unproved world is treated as a zero curvature contribution")
        if all_proved:
            mu=directed_mean([lower[key] for key in keys])
            require(mu>0 and decimal_fraction(proof["mu_lower"],"mean mu")==mu,"Exact directed 12-weight mean")
        else:
            mu=None
            require(proof["mu_lower"] is None,"Unproved world disables family guard")
        require(bool_value(proof["proved"],"family proved") is (mu is not None),"Family proof status")
        require(proof["reason"]==("positive_full_box_lower_bound" if mu is not None else "curvature_not_proved"),"Family proof reason")
        exact_tree(proof["unique_world_propagations"],len(lower),"Distinct proof work")
        exact_tree(proof["directed_interval_operations"],operations,"Complete directed interval operation count")
        world_total+=len(lower)
        require(row["global_world_propagations_after"]==world_total,"Proof global budget ends at actual total")
        proof_by_seed[seed]=proof
        proof_reports.append({"seed":seed,"distinct_worlds":len(lower),"multiplicities":dict(Counter(keys)),
                              "mu_exact":str(mu) if mu is not None else None,"all_worlds_proved":all_proved,
                              "directed_interval_operations":operations})
    position=0;reports=[];total_true=0
    for fit in ordered_fits:
        seed=fit["seed"];history=groups[(seed,GUARD)];summary=fit["guard"];proof=proof_by_seed[seed]
        set_local_context("online guard entries family "+str(seed))
        n=fit["candidate_proposals"]
        terminal=fit["stop_reason"]
        expected_checks=n+(terminal in (GUARD_STOP,"computed_zero_shared_gradient"))
        require(expected_checks<=48 and summary["checks"]==expected_checks,"Exactly one guard before each loop diagnostic/proposal")
        current_rows=guards[position:position+expected_checks];position+=expected_checks
        require(len(current_rows)==expected_checks,"Complete guard entries")
        cache={};hits=stops=0;compute={"cpu_seconds":0.0,"wall_seconds":0.0};family_decisions=[]
        for index,row in enumerate(current_rows,1):
            int_value(row["seed"],"guard seed");int_value(row["before_candidate_index"],"guard index",1,48)
            int_value(row["completed_candidate_proposals"],"completed candidates",0,47)
            exact_tree([row["seed"],row["arm"],row["algorithm_rule"]],[seed,GUARD,BASE],"Guard report identity")
            require(row["before_candidate_index"]==index and row["completed_candidate_proposals"]==index-1,"Guard ordered before candidate")
            bool_value(row["cached"],"same-state cache flag");bool_value(row["decision"]["stop"],"guard stop flag")
            int_value(row["step_q32"],"guard step",1,STEP)
            require(type(row["parameters_q32"]) is list and len(row["parameters_q32"])==2,"Guard Q32 vector")
            for value in row["parameters_q32"]:int_value(value,"guard Q32",-B,B)
            if index<=n:
                expected_raw=history[index-1]["parameters_q32"];expected_step=history[index-1]["step_q32"]
                expected_bound=history[index-1]["current_interval"]
            else:
                expected_raw=fit["parameters_q32"];expected_step=fit["final_step_q32"];expected_bound=fit["final_interval"]
            exact_tree(row["parameters_q32"],expected_raw,"Guard uses retained current state")
            exact_tree(row["step_q32"],expected_step,"Guard sees unchanged current step")
            gradient=expected_bound["tied_derivative"]
            exact_tree(row["decision"]["gradient"],gradient,"Guard reads original current-bound binary64 G")
            dual=model.mean("training",seed,expected_raw)
            CORE.enclosed(gradient,CORE.add(dual[1],dual[2]),"Guard G encloses independent sum of both partials")
            key=(tuple(expected_raw),tuple(value.hex() for value in gradient))
            cached=key in cache
            require(row["cached"] is cached,"Cache only same state and exact binary64 G within fit")
            decision=expected_guard_decision(proof["mu_lower"],gradient)
            exact_tree(row["decision"],decision,"Exact independent strict guard")
            if cached:
                hits+=1;exact_tree(decision,cache[key],"Cached decision identity")
            else:
                cache[key]=decision
            stop=decision["stop"];stops+=stop
            require(not stop or (index==len(current_rows) and index==n+1 and terminal==GUARD_STOP),
                    "True guard stops before diagnostics and before any candidate/native call")
            require(index>n or not stop,"Every retained candidate passed a nonstopping guard")
            check_cost_pair(row["computation_cost_excluding_log_io"],"Guard computation")
            for clock in compute:compute[clock]+=row["computation_cost_excluding_log_io"][clock]
            family_decisions.append({"entry_index":index,"parameters_q32":expected_raw,"cached":cached,"stop":stop,
                                     "independent_tied_derivative":CORE.encoded(CORE.add(dual[1],dual[2])),
                                     "remainder_upper_exact":decision.get("remainder_upper_exact"),
                                     "mu_exact":decision.get("mu_exact")})
            COUNTS["guard_decisions_checked"]+=1
        exact_tree(summary["checks"],expected_checks,"Guard check count")
        exact_tree(summary["distinct_state_checks"],len(cache),"Guard distinct state/G count")
        exact_tree(summary["cache_hits"],hits,"Guard cache hits")
        exact_tree(summary["true_stops"],stops,"Actual strict stops")
        require(stops in (0,1) and (stops==1)==(terminal==GUARD_STOP),"Stop reason iff true guard")
        require(summary["enabled"] is proof["proved"] and summary["mu_lower"]==proof["mu_lower"]
                and summary["proof_reason"]==proof["reason"],"Fit proof metadata")
        exact_tree(summary["unique_world_propagations"],proof["unique_world_propagations"],"Fit proof-work count")
        exact_tree(summary["interval_operations"],proof["directed_interval_operations"],"Fit proof arithmetic count")
        require(summary["first_helper_import_in_this_fit"] is (fit is ordered_fits[0]),"Fit first-import attribution")
        check_cost_pair(summary["setup_cost_including_import_proof_and_durable_log"],"Guard complete setup")
        for clock in ("cpu","wall"):
            name=clock+"_seconds"
            exact_tree(summary["check_compute_"+name],compute[name],"Guard computation total")
            log_cost=clock_value(summary["check_log_"+name],"Guard durable check-log time")
            nested=summary["setup_cost_including_import_proof_and_durable_log"][name]+compute[name]+log_cost
            engine=fit["training_"+name+"_including_all_diagnostics"]
            require(nested<=engine+1e-6,"Guard setup/import/check/IO costs are nested inside fit engine cost")
        require(type(summary["cost_scope"]) is str and "inside" in summary["cost_scope"],"Nested cost scope stated")
        total_true+=stops
        reports.append({"seed":seed,"checks":expected_checks,"cache_hits":hits,"true_stops":stops,
                        "decisions":family_decisions})
    require(position==len(guards),"No ignored or trailing guard entries")
    budget_actual={"world_propagations":world_total,"guard_checks":len(guards)}
    exact_tree(read_json(files["results/PREASSESSMENT_BARRIER.json"])["proof_budget_actual"],budget_actual,"Barrier proof budgets")
    exact_tree(read_json(files["results/RESULT.json"])["proof_budget_actual"],budget_actual,"Result proof budgets")
    return {"family_proofs":proof_reports,"online_checks":reports,"proof_budget_actual":budget_actual,
            "actual_true_guard_stops":total_true,"exact_rational_local_checks":True}


def same_bits_tree(actual,expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return set(actual)==set(expected) and all(same_bits_tree(actual[k],expected[k]) for k in expected)
    if type(expected) in (tuple,list):
        return len(actual)==len(expected) and all(same_bits_tree(a,b) for a,b in zip(actual,expected))
    if type(expected) is float:
        return struct.pack(">d",actual)==struct.pack(">d",expected)
    return actual==expected


def verify_primary_comparison(files,fits,by_key,groups):
    set_local_context("all-family primary behavior equivalence, including negative outcomes")
    reported=read_json(files["results/TRAINING_PATH_COMPARISON.json"])
    rows=[];passed=stopped=avoided=0
    for seed in SEEDS:
        baseline=by_key[(seed,BASE)];guard=by_key[(seed,GUARD)]
        bh=groups[(seed,BASE)];gh=groups[(seed,GUARD)]
        bs=[[0,0]]+[row["next_parameters_q32"] for row in bh if row["accepted"]]
        gs=[[0,0]]+[row["next_parameters_q32"] for row in gh if row["accepted"]]
        prefix=len(gh)<=len(bh) and all(
            all(same_bits_tree(g[field],b[field]) for field in NUMERICAL_CANDIDATE_FIELDS)
            for g,b in zip(gh,bh))
        suffix=bh[len(gh):]
        true_stop=guard["guard"]["true_stops"]==1
        same_final=guard["parameters_q32"]==baseline["parameters_q32"]
        same_accepted=gs==bs
        suffix_accepted=sum(row["accepted"] for row in suffix)
        suffix_endpoint=all(row['parameters_q32']==guard['parameters_q32'] and
                            row['next_parameters_q32']==guard['parameters_q32'] for row in suffix)
        primary=same_final and same_accepted and prefix and (not true_stop or (suffix_accepted==0 and suffix_endpoint))
        difference=baseline["native_calls"]-guard["native_calls"]
        row={"seed":seed,"same_final_q32":same_final,"same_accepted_state_sequence":same_accepted,
             "guard_candidates_identical_baseline_prefix":prefix,"true_guard_stop":true_stop,
             "baseline_suffix_accepted":suffix_accepted,"baseline_suffix_same_guard_endpoint":suffix_endpoint,
             "baseline_native_calls":baseline["native_calls"],"guard_native_calls":guard["native_calls"],
             "actual_native_calls_avoided":difference,"baseline_candidate_proposals":len(bh),
             "guard_candidate_proposals":len(gh),"baseline_stop_reason":baseline["stop_reason"],
             "guard_stop_reason":guard["stop_reason"],"guard_parameters_q32":guard["parameters_q32"],
             "baseline_parameters_q32":baseline["parameters_q32"],"all_primary_behavior_checks_pass":primary}
        rows.append(row);passed+=primary;stopped+=true_stop;avoided+=difference
    expected={"families":rows,"primary_behavior_passed_families":passed,"true_guard_stop_families":stopped,
              "all_families_retained":True,"actual_native_calls_avoided":avoided,
              "comparison_fields":list(NUMERICAL_CANDIDATE_FIELDS)}
    exact_tree(reported,expected,"Complete path comparison")
    return expected


def verify_cost_records(files,fits,execution,records,binding):
    set_local_context("durable per-fit costs, non-double-counted nested work and lifecycle scope")
    append=json_lines(files["results/FIT_COSTS.jsonl"])
    final=read_json(files["results/FIT_COSTS_FINAL.json"])
    require(type(final) is list and len(final)==len(append)==len(fits)==72,"Every fit and durable cost record retained")
    by_key={}
    for fit,row,saved in zip(fits,final,append):
        exact_tree({key:value for key,value in row.items() if key not in
                    ("cost_record_io","complete_fit_through_cost_record_fsync")},saved,"Original cost journal row preserved")
        for key in ("seed","arm","algorithm_rule","native_sequence_start","native_sequence_end","native_calls"):
            exact_tree(row[key],fit[key],"Cost fit identity "+key)
        for name in ("through_fit_summary_fsync","cost_record_io","complete_fit_through_cost_record_fsync"):
            check_cost_pair(row[name],"Durable fit "+name)
        for clock in ("cpu","wall"):
            key=clock+"_seconds"
            engine=fit["training_"+key+"_including_all_diagnostics"]
            exact_tree(row["engine_"+key],engine,"Original engine clock preserved")
            through=row["through_fit_summary_fsync"][key]
            cost_io=row["cost_record_io"][key]
            complete=row["complete_fit_through_cost_record_fsync"][key]
            require(through+1e-9>=engine,"Outer fit scope includes engine and guard import/proof/logging")
            require(complete+1e-9>=through+cost_io,"Complete fit scope includes separate cost-record fsync")
        require(type(row["scope"]) is str and row["scope"],"Explicit cost record scope")
        by_key[(row["seed"],row["arm"])]=row
    result=read_json(files["results/RESULT.json"])
    common=result["common_costs"]
    expected_common={"environment_and_binary64_checks","training_generation_and_persistence","native_initialization",
      "final_fit_cost_and_receipt_files","guard_final_close_attributed_to_guard",
      "postfit_path_comparison_and_persistence","preassessment_barrier","assessment_generation_and_persistence",
      "assessment_scoring_and_summary_construction_before_save"}
    require(set(common)==expected_common,"Complete named common-cost phases")
    for name,cost in common.items():check_cost_pair(cost,"Common "+name)
    check_cost_pair(result["child_cost_before_result_persistence"],"Internal child through summary construction")
    summed={}
    for clock in ("cpu_seconds","wall_seconds"):
        fits_total=sum(row["complete_fit_through_cost_record_fsync"][clock] for row in final)
        common_total=sum(cost[clock] for cost in common.values())
        internal=result["child_cost_before_result_persistence"][clock]
        require(fits_total+common_total<=internal+1e-6,"Nonoverlapping fit and common phases fit inside internal child clock")
        external_key="child_cpu_seconds" if clock=="cpu_seconds" else "child_launch_wait_wall_seconds"
        external=clock_value(execution[external_key],"Supervisor "+external_key)
        require(internal<=external+0.01,"Supervisor includes startup, import, result persistence and child exit")
        limit=240 if clock=="cpu_seconds" else 300
        require(external<=limit+5,"Successful scientific attempt within original resource budget")
        summed[clock]={"complete_fits":fits_total,"common_phases_including_guard_close":common_total,
                      "sum_without_double_counting":fits_total+common_total,
                      "child_before_result_persistence":internal,"supervisor_full_child":external}
    environment=read_json(files["results/CHILD_ENVIRONMENT.json"])
    require(environment["arithmetic_helper_preimported"] is False,"Guard arithmetic was not preimported outside fit timing")
    require(execution["finished_unix"]>=execution["started_unix"],"Execution wall observation ordered")
    coverage_gaps=[]
    full={"execution_mode":binding["execution_mode"],"recorded_clocks_not_remeasured":True,
          "nested_guard_costs_not_added_to_fit_totals":True,"per_clock":summed}
    finalization=records.get("finalization")
    if finalization is not None and binding["execution_mode"]=="local-bounded":
        require(finalization["schema"]=="hepta.cell.T8.local-artifact-finalization.v1",
                "Separate local artifact-finalization schema")
        require("outer_execution" in records and "outer_execution" in binding.get("records",{}),
                "Local finalization requires separately pinned outer execution")
        outer=records["outer_execution"]
        require(outer["schema"]=="hepta.cell.T8.primary-supervisor.v1","Known local outer supervisor schema")
        exact_tree(finalization["execution_sha256"],sha(files["EXECUTION.json"]),"Original inner execution bytes")
        exact_tree(finalization["outer_execution_sha256"],binding["records"]["outer_execution"]["sha256"],
                   "Original outer execution bytes")
        for key,value in (("attempt_id",binding["attempt_id"]),("freeze_commit",binding["freeze_commit"]),
                          ("source_lock_sha256",binding["study_source_lock"]["sha256"]),
                          ("execution_mode","local-bounded"),("scientific_attempts",1),("timeout_seconds",360),
                          ("retry",False),("timeout",False),("exit_code",0),("inner_execution_record_exists",True),
                          ("result_exists",True),("source_lock_unchanged",True)):
            exact_tree(outer[key],value,"Local outer identity/status "+key)
        require(type(outer["argv"]) is list and len(outer["argv"])==6 and outer["argv"][1]=="-B"
                and Path(outer["argv"][2]).name=="run_bounded.py"
                and outer["argv"][4:]==["--freeze-commit",binding["freeze_commit"]],
                "Outer invokes the frozen bounded launcher")
        int_value(outer["max_child_RSS_kib"],"Outer maximum child RSS",0)
        for key in ("children_user_system_cpu_seconds","supervisor_cpu_seconds","wall_seconds"):
            clock_value(outer[key],"Local outer "+key)
        launcher_cpu=clock_value(execution["launcher_cpu_until_report_seconds"],"Local launcher CPU prefix")
        require(outer["children_user_system_cpu_seconds"]+0.01>=execution["child_cpu_seconds"]+launcher_cpu,
                "Outer children CPU contains child and launcher prefix")
        require(outer["wall_seconds"]+0.01>=execution["wall_seconds"],"Outer includes launcher report/log close")
        exact_tree(finalization["artifact_bytes"],binding["artifact"]["bytes"],"Finalization artifact size")
        exact_tree(finalization["artifact_sha256"],binding["artifact"]["sha256"],"Finalization artifact identity")
        for key in ("packaging_cpu_seconds","packaging_wall_seconds","post_execution_to_packaging_start_wall_seconds"):
            clock_value(finalization[key],"Separate packaging "+key)
        began=finite_float(finalization["packaging_started_unix"],"Packaging start Unix")
        finished=finite_float(finalization["packaging_finished_unix"],"Packaging finish Unix")
        inner_finished=finite_float(execution["finished_unix"],"Inner execution finish Unix")
        require(finished>=began>=inner_finished,"Independent packaging follows execution")
        exact_tree(finalization["post_execution_to_packaging_start_wall_seconds"],began-inner_finished,
                   "Actual execution-to-packaging-start gap")
        require(type(finalization["scope"]) is str and bool(finalization["scope"]),"Independent packaging scope")
        require(type(outer["cost_scope"]) is str and bool(outer["cost_scope"]),"Outer measured-prefix scope")
        total_cpu=(outer["children_user_system_cpu_seconds"]+outer["supervisor_cpu_seconds"]
                   +finalization["packaging_cpu_seconds"])
        full["separate_local_packaging"]={
            "total_measured_cpu_prefix_seconds":total_cpu,
            "cpu_formula":"outer.children_user_system_cpu_seconds + outer.supervisor_cpu_seconds + packaging_cpu_seconds",
            "inner_child_cpu_already_inside_outer_children":True,
            "outer_execution_wall_seconds":outer["wall_seconds"],
            "independent_packaging_cpu_seconds":finalization["packaging_cpu_seconds"],
            "independent_packaging_wall_seconds":finalization["packaging_wall_seconds"],
            "nonoverlapping_active_window_wall_sum_seconds":outer["wall_seconds"]+finalization["packaging_wall_seconds"],
            "post_inner_execution_to_packaging_start_wall_seconds":finalization["post_execution_to_packaging_start_wall_seconds"],
            "gap_added_to_training_or_active_window_cost":False,
            "scope":finalization["scope"],"outer_scope":outer["cost_scope"]}
        full["external_outer_record"]=outer
        coverage_gaps.append("Local total sums measured execution and independent packaging prefixes. The outer supervisor's final record write, packaging-process work outside its measured window, finalization record write, publishing and subsequent collection remain outside those prefixes. The wall gap is retained separately and is not algorithm training cost.")
    elif finalization is not None:
        for key,value in execution.items():exact_tree(finalization[key],value,"Finalization retains prepackaging execution "+key)
        exact_tree(finalization["artifact_bytes"],binding["artifact"]["bytes"],"Finalization artifact size")
        exact_tree(finalization["artifact_sha256"],binding["artifact"]["sha256"],"Finalization artifact identity")
        for key in ("artifact_packaging_and_hash_cpu_seconds","artifact_packaging_and_hash_wall_seconds",
                    "launcher_cpu_through_packaging_seconds","wall_through_packaging_seconds"):
            clock_value(finalization[key],key)
        require(finalization["wall_through_packaging_seconds"]+1e-6>=
                execution["wall_seconds"]+finalization["artifact_packaging_and_hash_wall_seconds"],"Packaging wall scope included once")
        require(finalization["launcher_cpu_through_packaging_seconds"]+1e-6>=
                execution["launcher_cpu_before_artifact_seconds"]+finalization["artifact_packaging_and_hash_cpu_seconds"],
                "Launcher packaging CPU included once")
        full["through_packaging"]={
           "total_child_plus_launcher_cpu_seconds":execution["child_cpu_seconds"]+finalization["launcher_cpu_through_packaging_seconds"],
           "wall_seconds":finalization["wall_through_packaging_seconds"],
           "artifact_packaging_cpu_seconds":finalization["artifact_packaging_and_hash_cpu_seconds"],
           "artifact_packaging_wall_seconds":finalization["artifact_packaging_and_hash_wall_seconds"],
           "scope":finalization["finalization_scope"]}
        coverage_gaps.append("Finalization write/stdout and remote artifact collection occur after the launcher's through-packaging clock.")
    else:
        coverage_gaps.append("No separately pinned full artifact-finalization record supplied; complete packaging/collection cost not verified.")
    if "outer_execution" in records and not (finalization is not None and binding["execution_mode"]=="local-bounded"):
        outer=records["outer_execution"]
        full["external_outer_record"]=outer
        coverage_gaps.append("Outer orchestration record retained; provider-specific timing semantics require separate root custody review.")
    if "provider_lifecycle" in records:
        full["saved_provider_lifecycle"]=records["provider_lifecycle"]
        coverage_gaps.append("Provider lifecycle source/submit/release semantics require a provider-specific independent custody review.")
    elif binding["execution_mode"]=="owned-cloud":
        coverage_gaps.append("No separately pinned provider lifecycle record supplied.")
    full["coverage_gaps"]=coverage_gaps
    return by_key,full


def verify_results_t8(protocol,files,execution,model,specifications,fits,by_key,groups,native,comparison,cost_by_key):
    set_local_context("all assessment scores and complete original arm summaries")
    result=read_json(files["results/RESULT.json"])
    require(result["schema"]=="hepta.cell.ndu-T8-results.v1" and result["protocol"]==protocol["id"] and result["scope"]==protocol["scope"],
            "T8 result schema and scope")
    exact_tree(result["native"],native,"Result complete native receipt")
    exact_tree(result["maximum_native_calls"],6912,"Maximum native calls")
    exact_tree(result["additional_assessment_world_scores"],24*32*4,"All assessment scores charged")
    for key,expected in {"all_fits_completed_before_assessment_generation":True,"independent_data_custody":False,
                          "true_model_known":True,"same_catalog_fresh_draws":True,
                          "posterior_savings_reported_as_measured":False,**protocol["production_claims"]}.items():
        exact_tree(result[key],expected,"Scientific scope "+key)
    exact_tree(result["primary_comparison"],comparison,"Result primary comparison")
    expected_status="completed_all_primary_behavior_checks" if comparison["primary_behavior_passed_families"]==24 else "completed_with_primary_behavior_failures"
    require(result["status"]==expected_status,"Recorded primary success/failure follows all families")
    rows=result["families"]
    exact_tree([row["seed"] for row in rows],list(SEEDS),"Every assessment family in order")
    reports=[];sign_counts={arm:Counter() for arm in ARMS}
    for row in rows:
        seed=row["seed"];set_local_context("assessment family "+str(seed))
        exact_tree(row["catalog"],specifications[seed],"Same catalog")
        exact_tree(row["primary_behavior"],comparison["families"][seed-SEEDS[0]],"Primary family result")
        require(set(row["arms"])==set(ARMS),"All assessment arms")
        initial=model.mean("assessment",seed,[0,0])[0]
        finite_float(row["initial_assessment_ndu"],"Initial assessment")
        CORE.diagnostic(row["initial_assessment_ndu"],initial,"Independent initial assessment")
        arm_reports={}
        for arm in ARMS:
            fitted=by_key[(seed,arm)];state=fitted["parameters_q32"];saved=row["arms"][arm]
            value=model.mean("assessment",seed,state)[0]
            gain=CORE.diff(value,initial,state==[0,0]);classification=CORE.sign(gain)
            sign_counts[arm][classification]+=1
            finite_float(saved["assessment_ndu"],"Assessment objective")
            finite_float(saved["assessment_gain"],"Assessment gain")
            CORE.diagnostic(saved["assessment_ndu"],value,"Independent assessment "+arm)
            exact_tree(saved["assessment_gain"],saved["assessment_ndu"]-row["initial_assessment_ndu"],"Saved assessment subtraction")
            CORE.diagnostic(saved["assessment_gain"],gain,"Independent assessment gain "+arm)
            exact_tree(saved["final_q32"],state,"Assessment endpoint")
            exact_tree(saved["actual_native_calls"],fitted["native_calls"],"Assessment native count")
            exact_tree(saved["complete_fit_cost"],cost_by_key[(seed,arm)]["complete_fit_through_cost_record_fsync"],
                       "Assessment retains actual complete-fit cost")
            if classification=="positive":require(saved["assessment_gain"]>0,"Positive assessment gain")
            elif classification=="negative":require(saved["assessment_gain"]<0,"Negative assessment gain retained")
            elif classification=="zero":require(saved["assessment_gain"]==0,"Identical-state assessment tie")
            arm_reports[arm]={"parameters_q32":state,"utility_interval":CORE.encoded(value),
                              "gain_interval":CORE.encoded(gain),"gain_sign":classification,
                              "reported_gain":saved["assessment_gain"]}
            COUNTS["assessment_score_references"]+=32
        COUNTS["assessment_score_references"]+=32
        for other,name in ((BASE,"guard_minus_baseline_assessment"),(FIXED,"guard_minus_fixed_gate_assessment")):
            expected=row["arms"][GUARD]["assessment_ndu"]-row["arms"][other]["assessment_ndu"]
            exact_tree(row[name],expected,"Assessment contrast "+other)
            if by_key[(seed,GUARD)]["parameters_q32"]==by_key[(seed,other)]["parameters_q32"]:
                exact_tree(row["arms"][GUARD]["assessment_ndu"],row["arms"][other]["assessment_ndu"],"Same endpoint deterministic assessment")
        exact_tree(row["guard_minus_baseline_cost"],
                   {clock:row["arms"][GUARD]["complete_fit_cost"][clock]-row["arms"][BASE]["complete_fit_cost"][clock]
                    for clock in ("cpu_seconds","wall_seconds")},"Paired actual fit-cost difference")
        reports.append({"seed":seed,"initial_utility_interval":CORE.encoded(initial),"arms":arm_reports,
                        "guard_minus_baseline_cost":row["guard_minus_baseline_cost"],
                        "same_endpoint_is_not_a_quality_gain":True})
    count_fields=("candidate_proposals","accepted_proposals","rejected_proposals","unused_candidate_budget","native_calls",
                  "zero_actual_updates","candidate_objective_decreases","accepted_objective_decreases","certified_accepted_steps",
                  "repeated_accepted_states","accepted_two_cycles")
    summaries={}
    require(set(result["arms"])==set(ARMS),"All arm totals")
    for arm in ARMS:
        selected=[fit for fit in fits if fit["arm"]==arm]
        expected={field:sum(fit[field] for fit in selected) for field in count_fields}
        expected["stop_reasons"]=dict(sorted(Counter(fit["stop_reason"] for fit in selected).items()))
        expected["logical_counts"]={field:sum(fit["logical_counts"][field] for fit in selected)
                                    for field in selected[0]["logical_counts"] if field!="horizon"}
        for clock in ("cpu","wall"):
            name="training_"+clock+"_seconds_including_all_diagnostics"
            expected[name]=sum(fit[name] for fit in selected)
        costs={clock:sum(cost_by_key[(seed,arm)]["complete_fit_through_cost_record_fsync"][clock] for seed in SEEDS)
               for clock in ("cpu_seconds","wall_seconds")}
        close=result["common_costs"]["guard_final_close_attributed_to_guard"] if arm==GUARD else {"cpu_seconds":0.0,"wall_seconds":0.0}
        gains=[row["arms"][arm]["assessment_gain"] for row in rows]
        expected.update({"complete_fits_cost":costs,"guard_final_close_cost":close,
                         "measured_arm_cost_including_guard_close":{clock:costs[clock]+close[clock] for clock in costs},
                         "mean_assessment_ndu":statistics.mean(row["arms"][arm]["assessment_ndu"] for row in rows),
                         "mean_assessment_gain":statistics.mean(gains),"worst_assessment_gain":min(gains),
                         "improved_families":sum(value>0 for value in gains),"worsened_families":sum(value<0 for value in gains),
                         "equal_families":sum(value==0 for value in gains)})
        exact_tree(result["arms"][arm],expected,"Complete measured arm summary "+arm)
        summaries[arm]={**expected,"independent_gain_sign_counts":dict(sign_counts[arm])}
    require(COUNTS["assessment_score_references"]==3072,"Exactly all declared assessment references")
    measured_native=summaries[BASE]["native_calls"]-summaries[GUARD]["native_calls"]
    require(measured_native==comparison["actual_native_calls_avoided"],"Native differences reconcile to full journals")
    paired_cost={clock:summaries[GUARD]["measured_arm_cost_including_guard_close"][clock]-
                       summaries[BASE]["measured_arm_cost_including_guard_close"][clock]
                 for clock in ("cpu_seconds","wall_seconds")}
    return {"families":reports,"arms":summaries,"primary_behavior_passed_families":comparison["primary_behavior_passed_families"],
            "all_primary_behavior_checks_passed":comparison["primary_behavior_passed_families"]==24,
            "actual_native_calls_avoided":measured_native,"guard_minus_baseline_measured_arm_cost":paired_cost,
            "negative_costs_or_no_savings_retained":True}


def poly_add(a,b):
    result=[F(0)]*max(len(a),len(b))
    for index,value in enumerate(a):result[index]+=value
    for index,value in enumerate(b):result[index]+=value
    return result


def poly_scale(a,k):
    return [k*value for value in a]


def poly_mul(a,b):
    result=[F(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):result[i+j]+=x*y
    return result


def poly_eval(poly,x):
    value=F(0)
    for coefficient in reversed(poly):value=value*x+coefficient
    return value


def polynomial_derivative(poly):
    return [index*value for index,value in enumerate(poly)][1:] or [F(0)]


def fixed_preflight():
    set_local_context("bounded predetermined independent algebra; zero scientific data")
    coeff={"c0":F(1,64),"c1":F(-1,32),"z0":F(1,8),"z1":F(3,16),"beta":F(5,8),"gamma":F(-1,8)}
    records=[]
    for t in (F(-1,2),F(0),F(1,4)):
        polynomial=[coeff["z0"],coeff["z1"]]
        y=coeff["z0"]+coeff["z1"]*t;d=coeff["z1"];h=F(0)
        for horizon in range(4):
            exact=[poly_eval(polynomial,t),poly_eval(polynomial_derivative(polynomial),t),
                   poly_eval(polynomial_derivative(polynomial_derivative(polynomial)),t)]
            require(exact==[y,d,h],"Scalar derivative recurrence agrees with differentiated expanded polynomial")
            for value in exact:
                rounded=(decimal_round(value),decimal_round(value,True))
                contain(rounded,fp(value),"Fixed 80-digit directed rounding")
            records.append({"coordinate":str(t),"horizon":horizon,"value_first_second_exact":[str(x) for x in exact]})
            if horizon<3:
                k=coeff["beta"]+2*coeff["gamma"]*y
                y,d,h=(coeff["c0"]+coeff["c1"]*t+coeff["beta"]*y+coeff["gamma"]*y*y,
                       coeff["c1"]+k*d,2*coeff["gamma"]*d*d+k*h)
                polynomial=poly_add([coeff["c0"],coeff["c1"]],
                    poly_add(poly_scale(polynomial,coeff["beta"]),poly_scale(poly_mul(polynomial,polynomial),coeff["gamma"])))
    strict=[]
    for sign_value in (-1.0,1.0):
        for mu,expected in (("281250000000",False),("562500000000",True),("140625000000",False)):
            decision=expected_guard_decision(mu,[sign_value,sign_value])
            require(decision["stop"] is expected,"Exact equality does not pass strict floor")
            strict.append(decision)
    require(expected_guard_decision(None,[1.0,1.0])["stop"] is False,"No positive proof falls back")
    require(fi_square((F(-2),F(3)))==(F(0),F(9)),"Square crossing zero")
    require(directed_mean([F(1),F(2),F(2)])==decimal_round(F(5,3)),"Actual repeated weights")
    require(decimal_round(F(-1,3))<=F(-1,3)<=decimal_round(F(-1,3),True),"Negative directed rounding")
    require(decimal_round(F(1,3))<=F(1,3)<=decimal_round(F(1,3),True),"Positive directed rounding")
    rejected=0
    for value in (True,False,1.0,"1",None,1<<63,-(1<<63)-1):
        try:int_value(value,"fixed invalid integer")
        except ReviewFailure:rejected+=1
    require(rejected==7,"Integer field checker rejects bool and noninteger/out-of-range inputs")
    require(CORE.integer_qmul(-1,1)==0 and CORE.integer_qmul(-(S+1),1)==-1,
            "Independent native oracle truncates toward zero")
    dual=CORE.fixed_arithmetic_checks()
    return {"status":"passed","expanded_polynomial_cases":records,"strict_floor_cases":strict,
            "independent_dual_core_fixed_checks":dual,"cross_zero_square":True,
            "actual_weight_directed_mean":True,"strict_integer_negative_cases":rejected,
            "integer_oracle_negative_truncation":True,"new_worlds":0,"new_random_draws":0,"fit_runs":0,"native_calls":0}


def verify_review_lock(args,inputs):
    plan_data=args.plan.read_bytes();plan=read_json(plan_data)
    require(plan["schema"]=="hepta.cell.T8.independent-saved-review.plan.v1","Review plan schema")
    require(plan["dependency_sha256"]==CORE_SHA and plan["study_protocol_sha256"]==PROTOCOL_SHA,"Review source pins")
    exact_tree(plan["limits"],LIMITS,"Frozen independent resource limits")
    lock_data=args.source_lock.read_bytes();lock=read_json(lock_data)
    require(lock["schema"]=="hepta.cell.T8.independent-review-source-lock.v1","Review lock schema")
    for key,path in (("checker",Path(__file__)),("plan",args.plan),("independent_core",args.core)):
        bound_input(path,lock["files"][key],inputs,1048576)
    inputs[str(args.source_lock.resolve())]=sha(lock_data)
    return plan,lock


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--source-lock",type=Path,required=True)
    parser.add_argument("--core",type=Path,required=True)
    parser.add_argument("--study-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--preflight",action="store_true")
    parser.add_argument("--binding",type=Path)
    parser.add_argument("--binding-sha256")
    parser.add_argument("--artifact",type=Path)
    parser.add_argument("--input",action="append",default=[])
    args=parser.parse_args()
    require(not args.output.exists() and not args.output.is_symlink() and args.output.parent.is_dir(),
            "New output path in an existing independent directory required")
    require(not args.output.resolve().is_relative_to(args.study_root.resolve()),"Never write into the frozen study tree")
    if not args.preflight:
        require(args.binding is not None and args.artifact is not None and args.binding_sha256 is not None,
                "Actual review requires one bound original saved attempt")
    inputs={};model=None;binding=None
    result={"schema":"hepta.cell.T8.independent-saved-review.v1","status":"incomplete",
            "mode":"fixed_preflight" if args.preflight else "saved_attempt",
            "checker_sha256":sha(Path(__file__).read_bytes()),"core_sha256":CORE_SHA,
            "read_only_scope":{"study_module_imports":0,"fit_runs":0,"native_calls":0,"new_worlds":0,
                               "new_random_draws":0,"cloud_calls":0,"archive_files_extracted":0},
            "decimal_precision":80,"limits":LIMITS,
            "scope_limitations":["Known finite model and same artificial catalog; fresh seeds are not new task families.",
                "Saved construction is checked without independent PRNG replay.",
                "Barrier hashes and frozen control flow are evidence of order, not independent data custody.",
                "Recorded clocks are reconciled, not independently remeasured.",
                "Equal endpoint assessment means behavior preservation, not improved quality."]}
    install_limits(args.preflight)
    try:
        plan,lock=verify_review_lock(args,inputs)
        result["plan_sha256"]=sha(args.plan.read_bytes());result["review_source_lock_sha256"]=sha(args.source_lock.read_bytes())
        load_core(args.core)
        require((sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.max_exp,sys.float_info.rounds)==(2,53,1024,1),
                "Binary64 nearest-rounding environment")
        protocol=verify_known_sources(args.study_root,inputs)
        exact_tree(protocol["replicate_seeds"],list(SEEDS),"Declared fresh seeds")
        exact_tree(protocol["methods"],list(ARMS),"Declared report arms")
        result["numerical_source_ast"]=verify_numerical_ast(args.study_root)
        if args.preflight:
            require(args.binding is None and args.artifact is None and not args.input,"Fixed preflight has no scientific inputs")
            result["fixed_algebra"]=fixed_preflight()
        else:
            binding,files,execution,records=verify_attempt(args,args.study_root,protocol,inputs)
            result["attempt"]={key:binding[key] for key in ("attempt_id","freeze_commit","execution_mode","scientific_attempts")}
            result["artifact"]=binding["artifact"];result["study_source_lock"]=binding["study_source_lock"]
            result["types"]=prevalidate_saved_types(files)
            model=CORE.Model()
            training=read_json(files["results/TRAINING_INPUTS.json"])
            adapted={**training,"unconditional_catalog_generation":training["unconditional_generation"]}
            construction_files={**files,"results/TRAINING_INPUTS.json":json.dumps(adapted,sort_keys=True,allow_nan=False).encode()}
            specifications,world_summary=CORE.verify_worlds(protocol,construction_files,model)
            result["saved_input_construction"]=world_summary
            result["metadata_adapter"]="Only T8 unconditional_generation is mapped to the old independent checker's unconditional_catalog_generation field; all source bytes stay unchanged."
            native,calls=CORE.verify_native(files)
            result["native"]={"actual_calls_verified":len(calls),"trace_sha256":native["trace_sha256"],
                              "journal_sha256":native["journal"]["sha256"],"strict_int_not_bool":True,"integer_mismatches":0}
            fits,by_key,groups,fit_reports,candidate_trace=verify_fits(protocol,files,model,native,calls)
            result["fits"]=fit_reports;result["candidate_independent_checks"]=candidate_trace
            result["guard_fraction_review"]=verify_guards(files,model,fits,by_key,groups)
            comparison=verify_primary_comparison(files,fits,by_key,groups)
            result["primary_comparison"]=comparison
            cost_by_key,lifecycle=verify_cost_records(files,fits,execution,records,binding)
            result["cost_and_lifecycle"]=lifecycle
            result["all_outcomes"]=verify_results_t8(protocol,files,execution,model,specifications,fits,by_key,groups,native,comparison,cost_by_key)
            result["scientific_primary_endpoint_passed"]=comparison["primary_behavior_passed_families"]==24
        set_local_context("final input identity and resource gate")
        for path,expected in inputs.items():
            require(sha(Path(path).read_bytes())==expected,"Read-only input unchanged "+path)
        budget()
        result["inputs_unchanged"]=True
        result["verification_passed"]=not ANOMALIES
        if ANOMALIES:
            result["status"]="failed"
        elif args.preflight:
            result["status"]="passed"
        elif result["cost_and_lifecycle"]["coverage_gaps"]:
            result["status"]="passed_saved_numerics_with_explicit_lifecycle_gaps"
        else:
            result["status"]="passed"
    except BaseException as exc:
        result["status"]="failed";result["verification_passed"]=False
        result["failure"]={"type":type(exc).__name__,"message":str(exc),"context":CONTEXT,
                           "core_context":CORE.CONTEXT if CORE is not None else None}
    finally:
        signal.alarm(0)
        result["inputs"]=inputs
        result["counts"]=dict(COUNTS);result["anomalies"]=ANOMALIES
        result["actual_review_cost_before_report_write"]={
            "cpu_seconds":time.process_time()-START_CPU,"wall_seconds":time.monotonic()-START_WALL,
            "unique_model_world_evaluations":len(model.world_cache) if model is not None else 0,
            "unique_dataset_states":len(model.mean_cache) if model is not None else 0,
            "separate_from_scientific_attempt":True}
        with args.output.open("x") as stream:
            json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
            stream.write("\n");stream.flush()
            import os
            os.fsync(stream.fileno())
        print(json.dumps({"status":result["status"],"output":str(args.output),"cost":result["actual_review_cost_before_report_write"],
                          "failure":result.get("failure"),"counts":dict(COUNTS)},sort_keys=True),flush=True)
    return 0 if result.get("verification_passed") else 2


if __name__=="__main__":
    raise SystemExit(main())
