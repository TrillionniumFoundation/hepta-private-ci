"""Exact alias-information audit; no neural model or optimizer is invoked."""
from fractions import Fraction as F
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import gzip
import hashlib
import json
import math
import os
import resource
import struct
import sys
import time
import traceback
import zipfile

START_CPU, START_WALL = time.process_time(), time.perf_counter()
import numpy as np
IMPORT_CPU, IMPORT_WALL = time.process_time()-START_CPU, time.perf_counter()-START_WALL
CREATED=False
LEDGER={"new_model_forwards":0,"optimizer_calls":0,"new_edited_checkpoints":0,
        "optimal_reverse_DPs":0,"optimal_recursive_DPs":0,"states":0,
        "legal_Q_equalities":0,"optimal_value_equalities":0,"graphs_read":0,"arrays_read":0}
TAU=F(1,2**20)

def sha(x):
    return hashlib.sha256(x).hexdigest()

def write_json(p,x):
    raw=(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with p.open("xb") as f:
        f.write(raw)
    return sha(raw)

def fj(x):
    return {"exact":str(x),"float":float(x)}

def finite_fraction(x):
    assert isinstance(x,(int,float)) and math.isfinite(x)
    return F(x)

def make_stats():
    return {"n":0,"sum":F(0),"sum2":F(0),"min":None,"max":None}

def add_stat(x,y):
    x["n"]+=1;x["sum"]+=y;x["sum2"]+=y*y
    x["min"]=y if x["min"] is None else min(x["min"],y)
    x["max"]=y if x["max"] is None else max(x["max"],y)

def stat_result(x):
    assert x["n"]>0
    sse=x["sum2"]-x["sum"]**2/x["n"]
    assert sse>=0
    return {"n":x["n"],"range":fj(x["max"]-x["min"]),
            "minimax_absolute_error":fj((x["max"]-x["min"])/2),
            "sse_min":fj(sse),"mean":fj(x["sum"]/x["n"])}

def main(root):
    global CREATED
    root=root.resolve()
    source=Path(__file__).resolve().parent
    out=root/"execution_v1";out.mkdir(exist_ok=False);CREATED=True
    def budget():
        assert time.process_time()-START_CPU<=120,"CPU budget"
        assert time.perf_counter()-START_WALL<=480,"wall budget"
        import shutil
        assert shutil.disk_usage(root).free>=1073741824,"disk reserve"
    def note(phase,x):
        LEDGER["phase"]=phase
        item={"phase":phase,"cpu_seconds":time.process_time()-START_CPU,
              "wall_seconds":time.perf_counter()-START_WALL,"detail":x}
        with (out/"PROGRESS.jsonl").open("a") as f:f.write(json.dumps(item,allow_nan=False)+"\n")
        print(json.dumps(item,allow_nan=False),flush=True)
    freeze=json.loads((root/"SOURCE_FREEZE.json").read_text())
    for n,pin in freeze["files"].items():assert sha((source/n).read_bytes())==pin,n
    protocol=json.loads((source/"PROTOCOL.json").read_text())
    manifest_raw=(source/"INPUT_MANIFEST.json").read_bytes()
    assert sha(manifest_raw)==protocol["input_manifest_sha256"]
    manifest=json.loads(manifest_raw)
    capsule=root/"INPUTS_ORIGINAL128.zip"
    assert capsule.stat().st_size==protocol["input_capsule_bytes"]
    with capsule.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==protocol["input_capsule_sha256"]
    assert np.__version__==protocol["execution"]["numpy"]
    env={k:os.environ.get(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")}
    assert all(v=="1" for v in env.values())
    stage_cpu,stage_wall=time.process_time(),time.perf_counter()
    groups={}
    state_groups=[]
    worlds=[]
    total_states=0
    with zipfile.ZipFile(capsule) as z:
        assert sorted(z.namelist())==sorted(manifest["members"])
        def member(name):
            raw=z.read(name);pin=manifest["members"][name]
            assert len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],name
            return raw
        observations=[json.loads(line) for line in member("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
        assert len(observations)==128
        def graph_read(i):
            LEDGER["graphs_read"]+=1
            raw=gzip.decompress(member(f"repair/confirmation/world_{i:03}/graph.private.json.gz"))
            assert sha(raw)==observations[i]["graph_sha256"]
            return json.loads(raw)
        for wi,observation in enumerate(observations):
            budget()
            graph=graph_read(wi)
            n=len(graph["states"])
            masks=np.asarray([sum(1<<a for a,b in enumerate(row) if b) for row in graph["masks"]],dtype=np.uint8)
            assert len(masks)==n and np.all((masks&49)==49)
            raw=member(f"repair/confirmation/world_{wi:03}/arrays.private.npz")
            LEDGER["arrays_read"]+=1
            with np.load(BytesIO(raw),allow_pickle=False) as a:h=a["hidden"].copy()
            assert h.shape==(n,49) and h.dtype==np.dtype("float64") and np.isfinite(h).all()
            assert np.all(np.abs(h)<=1) and np.all(h[:,-1]==1)
            state_groups.append(np.full(n,-1,dtype=np.int32))
            for si in range(n):
                key=h[si].astype("<f8",copy=False).tobytes()+bytes([int(masks[si])])
                groups.setdefault(key,[]).append((wi,si))
            worlds.append({"world":wi,"domain":observation["domain"],"states":n,
                           "parsed_graph_canonical_sha256":sha(json.dumps(graph,sort_keys=True,separators=(",",":")).encode())})
            total_states+=n
        assert total_states==59256
        assert sum(w["domain"]=="IID" for w in worlds)==64 and sum(w["domain"]=="OOD" for w in worlds)==64
        duplicate=[]
        for key,members in groups.items():
            if len(members)>1:
                mask=key[-1]
                gi=len(duplicate)
                a=[j for j in range(6) if mask&(1<<j)]
                duplicate.append({"key_sha256":sha(key),"mask":mask,"members":members,"n":len(members),
                                  "optimal_intersection":mask,"worst_gap":{j:F(0) for j in a},
                                  "belief":make_stats(),"q":{j:make_stats() for j in (1,2,3) if mask&(1<<j)}})
                for wi,si in members:state_groups[wi][si]=gi
        grouping={"groups":len(groups),"duplicate_groups":len(duplicate),
                  "largest_group":max(map(len,groups.values())),
                  "duplicate_member_states":sum(g["n"] for g in duplicate),
                  "singleton_groups":sum(len(m)==1 for m in groups.values()),
                  "states":total_states,"key":"all49 exact F64 words and legal mask; signed zero preserved"}
        for k,v in protocol["expected_grouping"].items():assert grouping[k]==v,(k,grouping[k],v)
        grouping_cost={"cpu_seconds":time.process_time()-stage_cpu,"wall_seconds":time.perf_counter()-stage_wall}
        note("grouping_complete",grouping)
        # Store only hashes/action witnesses for singletons, never a learned checkpoint.
        singleton_witnesses=[]
        del groups
        stage_cpu,stage_wall=time.process_time(),time.perf_counter()
        denominators={"belief":0,"Q1":0,"Q2":0,"Q3":0}
        max_float_Q_error=F(0)
        max_raw_mass_error=F(0)
        rawout=out/"worlds";rawout.mkdir()
        for wi,world in enumerate(worlds):
            budget()
            graph=graph_read(wi)
            n=world["states"]
            assert len(graph["terminal"])==len(graph["posterior"])==len(graph["edges"])==n
            legal=[tuple(a for a,b in enumerate(row) if b) for row in graph["masks"]]
            tick=[int(s["tick"]) for s in graph["states"]]
            terminals=[[finite_fraction(v) for v in row] for row in graph["terminal"]]
            edges=[]
            for si,rows in enumerate(graph["edges"]):
                prepared=[]
                for ai,row in enumerate(rows,1):
                    ps=[]
                    for mass,child,fee in row:
                        p=finite_fraction(mass);c=finite_fraction(fee)
                        assert p>=0 and c>=0 and 0<=child<n and tick[child]==tick[si]+1
                        ps.append((p,int(child),c))
                    if ai in legal[si]:
                        assert ps
                        max_raw_mass_error=max(max_raw_mass_error,abs(sum((p for p,_,_ in ps),F(0))-1))
                    prepared.append(ps)
                assert len(prepared)==3
                edges.append(prepared)
            order=sorted(range(n),key=lambda i:(-tick[i],i))
            values=[None]*n;qrows=[None]*n
            for j,si in enumerate(order):
                if j%128==0:budget()
                q=[None]*6
                for a in legal[si]:
                    if a in (0,4,5):q[a]=terminals[si][a]
                    else:
                        v=F(0)
                        for p,ch,c in edges[si][a-1]:
                            assert values[ch] is not None
                            v+=p*(values[ch]-c)
                        q[a]=v
                values[si]=max(q[a] for a in legal[si]);qrows[si]=q
            LEDGER["optimal_reverse_DPs"]+=1
            @lru_cache(None)
            def rec(si):
                candidates=[None]*6
                for a in legal[si]:
                    if a in (0,4,5):
                        candidates[a]=terminals[si][a]
                    else:
                        terms=[p*(rec(ch)[0]-c) for p,ch,c in edges[si][a-1]]
                        candidates[a]=sum(terms,F(0))
                return max(candidates[a] for a in legal[si]),tuple(candidates)
            for si in range(n):
                vv,qq=rec(si)
                assert vv==values[si] and qq==tuple(qrows[si])
            LEDGER["optimal_recursive_DPs"]+=1
            LEDGER["optimal_value_equalities"]+=n
            LEDGER["legal_Q_equalities"]+=sum(map(len,legal))
            LEDGER["states"]+=n
            exact={"world":wi,"domain":world["domain"],"values":[str(v) for v in values],
                   "Qstar":[[str(q) if q is not None else None for q in row] for row in qrows]}
            with (rawout/f"world_{wi:03}.OPTIMAL.private.json.gz").open("xb") as f:
                f.write(gzip.compress(json.dumps(exact,separators=(",",":")).encode(),mtime=0))
            for si in range(n):
                p=finite_fraction(graph["posterior"][si]);assert 0<=p<=1
                denominators["belief"]+=1
                for a in (1,2,3):
                    if a in legal[si]:denominators["Q"+str(a)]+=1
                opt=sum(1<<a for a in legal[si] if qrows[si][a]==values[si])
                assert opt
                for a in legal[si]:
                    max_float_Q_error=max(max_float_Q_error,abs(qrows[si][a]-finite_fraction(graph["qstar"][si][a])))
                gi=int(state_groups[wi][si])
                if gi<0:
                    singleton_witnesses.append((wi,si,min(a for a in legal[si] if opt&(1<<a))))
                    continue
                group=duplicate[gi]
                group["optimal_intersection"]&=opt
                for a in group["worst_gap"]:
                    gap=values[si]-qrows[si][a]
                    assert gap>=0
                    group["worst_gap"][a]=max(group["worst_gap"][a],gap)
                add_stat(group["belief"],p)
                for a,s in group["q"].items():add_stat(s,qrows[si][a])
            rec.cache_clear()
            if wi%16==15:note("optimal_DP_progress",{"worlds_completed":wi+1,"states":LEDGER["states"]})
        optimum_cost={"cpu_seconds":time.process_time()-stage_cpu,"wall_seconds":time.perf_counter()-stage_wall}
    budget()
    stage_cpu,stage_wall=time.process_time(),time.perf_counter()
    sum_sse={k:F(0) for k in denominators}
    max_prediction_error={k:F(0) for k in denominators}
    positive_prediction_groups={k:0 for k in denominators}
    max_regret=F(0);positive_groups=0;above_tau=0
    conflict_states=0
    top=[]
    lookup_duplicate=[]
    with (out/"DUPLICATE_GROUP_CERTIFICATES.private.jsonl.gz").open("xb") as destination, gzip.GzipFile(fileobj=destination,mode="wb",mtime=0,filename="") as stream:
        for gi,g in enumerate(duplicate):
            assert g["belief"]["n"]==g["n"]
            regret=min(g["worst_gap"].values())
            assert (regret==0)==bool(g["optimal_intersection"])
            positive_groups+=int(regret>0);above_tau+=int(regret>TAU)
            if regret>0:conflict_states+=g["n"]
            max_regret=max(max_regret,regret)
            least_best=min(a for a,v in g["worst_gap"].items() if v==regret)
            stats={"belief":stat_result(g["belief"])}
            for a,s in g["q"].items():
                assert s["n"]==g["n"]
                stats["Q"+str(a)]=stat_result(s)
            for name,record in stats.items():
                sse=F(record["sse_min"]["exact"]);epsilon=F(record["minimax_absolute_error"]["exact"])
                sum_sse[name]+=sse;max_prediction_error[name]=max(max_prediction_error[name],epsilon)
                positive_prediction_groups[name]+=int(epsilon>0)
            item={"group":gi,"hidden_and_mask_sha256":g["key_sha256"],"mask":g["mask"],
                  "members":g["members"],"optimal_action_intersection_mask":g["optimal_intersection"],
                  "group_minimax_action_gap":fj(regret),"least_index_minimax_action":least_best,
                  "worst_gap_by_action":{str(a):fj(v) for a,v in g["worst_gap"].items()},
                  "prediction_bounds":stats}
            stream.write((json.dumps(item,separators=(",",":"),allow_nan=False)+"\n").encode())
            if regret>0:top.append((regret,g["key_sha256"],gi,g["members"]))
            if g["optimal_intersection"]:
                a=min(a for a in range(6) if g["optimal_intersection"]&(1<<a))
                lookup_duplicate.append({"group_sha256":g["key_sha256"],"members":g["members"],"action":a})
    # The full lookup witness is emitted only when it satisfies every exact optimal-action intersection.
    lookup_complete=positive_groups==0
    if lookup_complete:
        record={"scope":"Finite disclosed-state optimality certificate, not an edited checkpoint",
                "all_common_actions_in_exact_optimal_intersections":True,
                "singleton_states":singleton_witnesses,"duplicate_groups":lookup_duplicate}
        with (out/"FINITE_LOOKUP_OPTIMALITY_WITNESS.private.json.gz").open("xb") as f:
            f.write(gzip.compress(json.dumps(record,separators=(",",":")).encode(),mtime=0))
    top.sort(key=lambda x:(-x[0],x[1]))
    witnesses=[{"group":gi,"hidden_and_mask_sha256":key,"members":members,"bound":fj(v)} for v,key,gi,members in top[:10]]
    assert all(n>0 for n in denominators.values())
    prediction={k:{"eligible_states":denominators[k],"exact_uniform_state_MSE_lower":fj(sum_sse[k]/denominators[k]),
                   "exact_worst_state_absolute_error_lower":fj(max_prediction_error[k]),
                   "duplicate_groups_with_nonzero_target_range":positive_prediction_groups[k]}
                for k in denominators}
    bound_cost={"cpu_seconds":time.process_time()-stage_cpu,"wall_seconds":time.perf_counter()-stage_wall}
    with capsule.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==protocol["input_capsule_sha256"]
    assert LEDGER["states"]==59256 and LEDGER["optimal_reverse_DPs"]==LEDGER["optimal_recursive_DPs"]==128
    assert sum(state_groups[i].size for i in range(128))==59256
    assert sum(p.stat().st_size for p in out.rglob("*") if p.is_file())<=protocol["execution"]["artifact_cap_bytes"]
    budget()
    LEDGER["phase"]="complete"
    result={"schema":"hepta.fixed-representation-optimality-audit.result.v1","status":"COMPLETE",
            "source_commit":freeze["commit"],"grouping":grouping,"counts":LEDGER.copy(),
            "alias_optimality":{"conflict_groups":positive_groups,"conflict_member_states":conflict_states,
                               "groups_above_tau":above_tau,"worst_state_full_policy_regret_lower":fj(max_regret),
                               "finite_lookup_all_state_optimality_witness":lookup_complete,
                               "top_obstructions":witnesses,"root_expected_regret_bound_claimed":False},
            "prediction_bounds":prediction,"raw_law_max_row_mass_error":fj(max_raw_mass_error),
            "captured_float_Qstar_max_error_from_exact_raw":fj(max_float_Q_error),
            "cost":{"numpy_import_cpu_seconds":IMPORT_CPU,"numpy_import_wall_seconds":IMPORT_WALL,
                    "grouping":grouping_cost,"optimal_DPs":optimum_cost,"bound_aggregation":bound_cost,
                    "process_CPU_seconds":time.process_time()-START_CPU,
                    "process_wall_seconds":time.perf_counter()-START_WALL,
                    "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    "scope":"Immediately before NumPy import through result preparation; earlier interpreter/stdlib startup excluded."},
            "runtime":{"numpy":np.__version__,"python":sys.version,"threads":env},
            "input_capsule_sha256":protocol["input_capsule_sha256"],"input_capsule_unchanged":True,
            "scope":"Archived raw-law fixed H49/mask stateless decoder family, not an unconditional current-native profile result",
            "fresh512_accessed":False,"final1024_accessed":False,"new_edited_checkpoints":0,
            "new_neural_forwards":0,"new_optimizer_calls":0,"new_worlds":0,"production_eligible":False}
    rh=write_json(out/"RESULT.json",result)
    note("complete",{"result_sha256":rh,"alias_optimality":result["alias_optimality"],"prediction_bounds":prediction})
    mf={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
        for p in sorted(out.rglob("*")) if p.is_file()}
    manifest_hash=write_json(out/"MANIFEST.json",mf)
    print(json.dumps({"result_sha256":rh,"manifest_sha256":manifest_hash,"status":"COMPLETE"}),flush=True)

if __name__=="__main__":
    try:
        main(Path(sys.argv[1]))
    except BaseException as e:
        if CREATED:
            write_json(Path(sys.argv[1])/"execution_v1/FAILURE.json",
                       {"status":"FAILED_PREFIX_PRESERVED","error":repr(e),"traceback":traceback.format_exc(),
                        "ledger":LEDGER,"CPU_seconds":time.process_time()-START_CPU,
                        "wall_seconds":time.perf_counter()-START_WALL})
        raise
