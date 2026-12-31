"""One bounded qualification and two source-bound real integer Gram probes."""
import dataclasses
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import signal
import statistics
import sys
import time
import traceback
import types

sys.dont_write_bytecode = True
STATE = {"phase": "entry", "fixed_probe_attempts": 0, "fixed_probe_returns": 0,
         "direct_attempts": 0, "direct_returns": 0, "fresh_attempts": 0, "fresh_returns": 0}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read_pin(pin, cap):
    with Path(pin["path"]).open("rb") as stream:
        raw = stream.read(cap + 1)
    need(len(raw) <= cap and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "source pin")
    return raw


def timed(fn):
    wall, cpu = time.perf_counter(), time.process_time()
    value = fn()
    return value, {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}


def probe(module, claim, vector):
    STATE["fixed_probe_attempts"] += 1
    result = module._probe_prepared(claim, vector)
    STATE["fixed_probe_returns"] += 1
    return result


def direct(module, claim):
    STATE["direct_attempts"] += 1
    value = module._recompute_prepared(claim)
    STATE["direct_returns"] += 1
    return value


def rejected(fn, name):
    try:
        fn()
    except ValueError:
        return {"name": name, "rejected": True}
    raise AssertionError("accepted invalid " + name)


def qualification(module):
    STATE["phase"] = "synthetic_qualification"
    ident = "0" * 64
    n, z, true = (1, 1), ((1, 1), (1, -1)), (2, 0, 2)
    original = module.prepare(n, z, true, ident)
    enumerated, enumeration = 0, []
    for alphabet in (2, 4):
        vectors = tuple(itertools.product(range(alphabet), repeat=2))
        need(all(probe(module, original, v)["arithmetic_pass"] for v in vectors), "true Gram failure")
        enumerated += len(vectors)
        maximum = 0
        rows = []
        for e in itertools.product((-1, 0, 1), repeat=3):
            if e == (0, 0, 0):
                continue
            claim = module.prepare(n, z, tuple(a+b for a,b in zip(true,e)), ident)
            count = sum(probe(module, claim, v)["arithmetic_pass"] for v in vectors)
            enumerated += len(vectors)
            need(count <= alphabet, "small-domain probability bound")
            maximum = max(maximum, count)
            rows.append({"symmetric_error_upper": e, "passing_vectors": count})
        need(maximum == alphabet, "tight example missing")
        enumeration.append({"alphabet": alphabet, "all_vectors": len(vectors),
                            "nonzero_errors": len(rows), "maximum_passing_vectors": maximum,
                            "bound_attained": True, "cases": rows})
    need(enumerated == 540, "fixed enumeration count")

    after = module.prepare(n, z, (6, -2, 3), ident)
    need(probe(module, after, (1, 2))["arithmetic_pass"], "post-challenge construction")
    need(after.upper != original.upper, "construction must be a wrong Gram")
    mutable_n, mutable_z, mutable_g = [1, 1], [[1, 1], [1, -1]], [2, 0, 2]
    copied = module.prepare(mutable_n, mutable_z, mutable_g, ident)
    mutable_n[0] = 999; mutable_z[0][0] = 999; mutable_g[0] = 999
    need(copied.weights == n and copied.rows == z and copied.upper == true, "input alias")
    try:
        copied.weights = (0, 0)
    except dataclasses.FrozenInstanceError:
        frozen = True
    else:
        raise AssertionError("mutable prepared object")
    need(probe(module, copied, (0, 0))["arithmetic_pass"], "zero challenge is allowed")

    invalid = [
        ("empty", (), (), ()), ("33rows", (0,)*33, ((0,),)*33, (0,)),
        ("zero_columns", (0,), ((),), ()),
        ("34columns", (0,), ((0,)*34,), (0,)*595),
        ("ragged", (0,0), ((0,), (0,0)), (0,)),
        ("mismatched_rows", (0,0), ((0,),), (0,)),
        ("negative_weight", (-1,), ((0,),), (0,)),
        ("weight_bound", (1<<52,), ((0,),), (0,)),
        ("bool_weight", (True,), ((0,),), (0,)),
        ("source_upper", (0,), ((1<<62,),), (0,)),
        ("source_lower", (0,), ((-(1<<62),),), (0,)),
        ("float_source", (0,), ((0.0,),), (0,)),
        ("bool_source", (0,), ((False,),), (0,)),
        ("Gram_bound", (0,), ((0,),), (1<<181,)),
        ("bool_Gram", (0,), ((0,),), (True,)),
        ("negative_diagonal", (0,), ((0,),), (-1,)),
        ("wrong_upper_length", n, z, (2,0)),
    ]
    rejections = [rejected(lambda a=a,b=b,c=c: module.prepare(a,b,c,ident), name)
                  for name,a,b,c in invalid]
    rejections.append(rejected(lambda: module.prepare(n,z,true,"wrong"), "identity"))
    for name,v in [("negative_challenge",(-1,0)),("large_challenge",(1<<128,0)),
                   ("bool_challenge",(True,0)),("short_challenge",(0,)),
                   ("list_challenge",[0,0])]:
        rejections.append(rejected(lambda v=v: probe(module,original,v), name))
    max_n, max_z = (1<<52)-1, (1<<62)-1
    k, m = 33, 32
    expected = m * max_n * max_z * max_z
    largest = module.prepare((max_n,)*m, ((max_z,)*k,)*m, (expected,)*561, ident)
    maximum_report = probe(module, largest, ((1<<128)-1,)*k)
    need(maximum_report["arithmetic_pass"], "maximum domain")
    need(maximum_report["largest_final_rhs_bits"] == 315, "315-bit boundary not exercised")
    return {"enumeration": enumeration, "enumerated_vector_checks": enumerated,
            "post_challenge_wrong_psd_claim_passes_fixed_vector": True,
            "immutable_input_copy": True, "frozen_instance": frozen,
            "expected_rejections": rejections, "maximum_domain": maximum_report,
            "probability_estimated_from_sampling": False}


def decode_payload(raw):
    obj = json.loads(raw)
    need(obj["schema"] == "pft.limb-gram-private-lifted-payload.v1", "payload schema")
    need(set(obj["parents"]) == {"configured_parent","latest_retained"}, "parent roster")
    answer = {}
    for parent, item in obj["parents"].items():
        n = tuple(int(x) for x in item["integer_weights"])
        z = tuple(tuple(int(x) for x in row) for row in item["signed_augmented_rows"])
        need(len(n) == len(z) == 28 and all(len(row)==33 for row in z), "original shape")
        need(item["exponents"]["common_gram_exponent"] == 181 and
             item["exponents"]["common_source_exponent"] == 61 and
             item["exponents"]["common_weight_exponent"] == 59, "original exponents")
        upper = []
        expect = [(j,l) for j in range(33) for l in range(j,33)]
        need(len(item["upper_triangle"]) == len(expect), "upper roster")
        for (j,l), entry in zip(expect,item["upper_triangle"]):
            jj,ll,sgn,words = entry
            need((jj,ll)==(j,l) and type(sgn) is int and sgn in (-1,0,1), "upper order/sign")
            need(len(words)==6 and all(type(a) is int and 0<=a<(1<<31) for a in words), "limbs")
            mag = sum(a << (31*i) for i,a in enumerate(words))
            need((sgn==0)==(mag==0), "canonical zero")
            upper.append(sgn*mag)
        answer[parent] = (n,z,tuple(upper),sha(canonical(item)),item["original_source_pins"])
    return answer


def run(protocol_path):
    protocol_raw = Path(protocol_path).read_bytes()
    need(len(protocol_raw)<=16384, "protocol cap")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "pft.random-gram-probe.protocol.v1", "protocol schema")
    here = Path(__file__).resolve().parent
    need(sha(Path(__file__).read_bytes())==protocol["checker_sha256"], "checker pin")
    raw_kernel = read_pin(protocol["kernel"], 16384)
    module = types.ModuleType("frozen_random_gram")
    sys.modules[module.__name__] = module
    exec(compile(raw_kernel, protocol["kernel"]["path"], "exec"), module.__dict__)
    need(sys.version.split()[0]==protocol["python_version"], "Python version")
    need((module.MAX_ROWS,module.MAX_COLUMNS,module.SOURCE_BITS,module.WEIGHT_BITS,
          module.GRAM_BITS,module.CHALLENGE_BITS)==(32,33,62,52,181,128), "profile identity")
    result = {"schema":"pft.random-gram-probe.result.v1","passed":False,
              "kernel_sha256":sha(raw_kernel),"checker_sha256":protocol["checker_sha256"],
              "protocol_sha256":sha(protocol_raw),"qualification":qualification(module),
              "parents":{},"new_model_loads":0,"new_model_forwards":0,"new_encoder_forwards":0,
              "native_hia_calls":0,"physical_distributed_workers":0,
              "old_typed_admission_replaced":False,"new_q224_execution":False}
    STATE["phase"]="frozen_payload_read"
    ((payload_raw, input_rows),source_cost) = timed(lambda: (
        (lambda raw:(raw,decode_payload(raw)))(read_pin(protocol["payload"],262144))))
    result["source_admission_cost"] = source_cost
    result["payload_sha256"] = sha(payload_raw)
    result["source_scope"]="Pinned previous qualified lifted payload; no repeated V3 admission"
    for parent,(n,z,upper,ident,pins) in input_rows.items():
        STATE["phase"]="fresh:"+parent
        STATE["fresh_attempts"]+=1
        ((claim,vector,fresh),fresh_cost)=timed(lambda:module.fresh_check(n,z,upper,ident))
        STATE["fresh_returns"]+=1
        need(fresh["arithmetic_pass"],"real fresh equality")
        need(claim.upper==upper,"claim contents changed")
        trials=[]
        for index in range(3):
            STATE["phase"]="fixed_benchmark:"+parent+":"+str(index)
            if index%2==0:
                pr,pc=timed(lambda:probe(module,claim,vector))
                (exact,dc),dt=timed(lambda:direct(module,claim))
            else:
                (exact,dc),dt=timed(lambda:direct(module,claim))
                pr,pc=timed(lambda:probe(module,claim,vector))
            need(pr["arithmetic_pass"] and exact==upper,"fair baseline equality")
            need(dc["completed_integer_multiplications"]==16632 and
                 pr["completed_integer_multiplications"]==2965,"operation counts")
            trials.append({"index":index,"first":"probe" if index%2==0 else "direct",
                           "probe_cost":pc,"direct_cost":dt,
                           "probe_arithmetic":pr,"direct_arithmetic":dc})
        STATE["phase"]="fixed_tamper_checks:"+parent
        pairs=[(j,l) for j in range(33) for l in range(j,33)]
        bad=[]
        for pair in ((0,0),(0,1),(0,32),(16,17),(31,32),(32,32)):
            altered=list(upper);altered[pairs.index(pair)]+=1
            false_claim=module.prepare(n,z,altered,ident)
            report=probe(module,false_claim,tuple(range(1,34)))
            need(not report["arithmetic_pass"],"single-entry error not found")
            bad.append({"pair":pair,"rejected":True})
        pm=statistics.median(t["probe_cost"]["cpu_seconds"] for t in trials)
        dm=statistics.median(t["direct_cost"]["cpu_seconds"] for t in trials)
        result["parents"][parent]={"source_identity":ident,"original_source_pins":pins,
            "rows":28,"augmented_columns":33,"fresh":fresh,"fresh_total_cost":fresh_cost,
            "fixed_vector_benchmark_trials":trials,"tamper_checks":bad,
            "median_probe_cpu_seconds":pm,"median_direct_cpu_seconds":dm,
            "direct_over_probe_cpu_ratio":dm/pm if pm>0 else None,
            "ratio_scope":"Three in-process fixed-vector arithmetic samples; excludes admission, wire, network and native.",
            "original_stat_entries_rechecked_per_direct_call":561}
    need("torch" not in sys.modules and "numpy" not in sys.modules,"unexpected numeric framework")
    result["passed"]=True
    STATE["phase"]="complete"
    return result


def main():
    need(len(sys.argv)==3,"checker protocol output")
    resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("wall60")))
    signal.alarm(60)
    w,c=time.perf_counter(),time.process_time()
    code=0
    try:
        result=run(sys.argv[1])
    except BaseException as error:
        code=1
        result={"schema":"pft.random-gram-probe.failure.v1","passed":False,
                "error_type":type(error).__name__,"error":str(error)[:1024],
                "traceback":traceback.format_exc()[-8192:]}
    result["observed_counts"]=dict(STATE)
    result["total_cost"]={"wall_seconds":time.perf_counter()-w,"cpu_seconds":time.process_time()-c,
                         "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    result["actual_limits"]={key:list(resource.getrlimit(getattr(resource,key)))
                            for key in ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE","RLIMIT_CORE")}
    result["affinity"]=sorted(os.sched_getaffinity(0))
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    try:
        need(len(raw)<1024**2,"result size")
        with Path(sys.argv[2]).open("xb") as output:
            output.write(raw)
    except BaseException as error:
        code=1
        os.write(2,canonical({"result_write_failed":str(error),"state":STATE})[:4096])
    signal.alarm(0)
    print(json.dumps({"passed":result["passed"],"observed_counts":STATE,"total_cost":result["total_cost"]}))
    return code


if __name__=="__main__":
    raise SystemExit(main())
