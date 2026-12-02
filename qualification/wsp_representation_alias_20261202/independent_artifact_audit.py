"""Artifact-only independent checker of exact alias bounds and lookup witness."""
from pathlib import Path
from fractions import Fraction
from io import BytesIO
import gzip, hashlib, json, os, resource, sys, time, zipfile
T0,W0=time.process_time(),time.perf_counter()
import numpy as np
IMPORT_CPU=time.process_time()-T0
IMPORT_WALL=time.perf_counter()-W0

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def rational_field(x):
    q=Fraction(x["exact"])
    assert float(q).hex()==float(x["float"]).hex()
    return q

def main(root):
    out=root/"independent_audit_v1"
    out.mkdir(exist_ok=False)
    source=Path(__file__).resolve()
    def budget():
        assert time.process_time()-T0<120
        assert time.perf_counter()-W0<480
    def read_json(p):
        return json.loads(p.read_text())
    executed=root/"execution_v1"
    result_raw=(executed/"RESULT.json").read_bytes()
    assert digest(result_raw)=="cb72be1b07bd2a21553287127a885cebc33f619dd9dd4555c7360736bde5a853"
    result=json.loads(result_raw)
    frozen=read_json(root/"SOURCE_FREEZE.json")
    for name,h in frozen["files"].items():
        assert digest((source.parent/name).read_bytes())==h
    file_manifest=read_json(executed/"MANIFEST.json")
    assert sorted(file_manifest)==sorted(str(p.relative_to(executed)) for p in executed.rglob("*") if p.is_file() and p.name!="MANIFEST.json")
    for name,pin in file_manifest.items():
        b=(executed/name).read_bytes()
        assert len(b)==pin["bytes"] and digest(b)==pin["sha256"]
    input_manifest=read_json(source.parent/"INPUT_MANIFEST.json")
    capsule=root/"INPUTS_ORIGINAL128.zip"
    with capsule.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==input_manifest["capsule_sha256"]
    lookup=json.loads(gzip.decompress((executed/"FINITE_LOOKUP_OPTIMALITY_WITNESS.private.json.gz").read_bytes()))
    assert lookup["all_common_actions_in_exact_optimal_intersections"] is True
    selected={}
    def assign(w,s,a):
        assert (w,s) not in selected
        assert isinstance(a,int) and 0<=a<6
        selected[w,s]=a
    for w,s,a in lookup["singleton_states"]:
        assign(w,s,a)
    for item in lookup["duplicate_groups"]:
        for w,s in item["members"]:
            assign(w,s,item["action"])
    assert len(selected)==59256
    groups={}
    records={}
    bellman_q_checks=0
    bellman_v_checks=0
    lookup_value_checks=0
    policy_DPs=0
    worlds=0
    denominators={"belief":0,"Q1":0,"Q2":0,"Q3":0}
    with zipfile.ZipFile(capsule) as z:
        for member,pin in input_manifest["members"].items():
            raw=z.read(member)
            assert len(raw)==pin["bytes"] and digest(raw)==pin["sha256"]
        for w in range(128):
            budget()
            prefix=f"repair/confirmation/world_{w:03}"
            graph=json.loads(gzip.decompress(z.read(prefix+"/graph.private.json.gz")))
            exact=json.loads(gzip.decompress((executed/"worlds"/f"world_{w:03}.OPTIMAL.private.json.gz").read_bytes()))
            with np.load(BytesIO(z.read(prefix+"/arrays.private.npz")),allow_pickle=False) as f:
                hidden=f["hidden"].copy()
            assert hidden.dtype==np.dtype("float64") and hidden.shape==(len(graph["states"]),49)
            n=len(graph["states"])
            assert len(exact["values"])==len(exact["Qstar"])==n
            V=list(map(Fraction,exact["values"]))
            Q=[[None if q is None else Fraction(q) for q in row] for row in exact["Qstar"]]
            policy_values=[None]*n
            legal_actions=[]
            for s in range(n):
                legal=tuple(a for a,v in enumerate(graph["masks"][s]) if v)
                assert 0 in legal and 4 in legal and 5 in legal and len(Q[s])==6
                legal_actions.append(legal)
                mask=sum(1<<a for a in legal)
                key=hidden[s].astype("<f8",copy=False).tobytes()+bytes([mask])
                groups.setdefault(key,[]).append((w,s))
                assert selected[w,s] in legal
                for a in range(6):
                    if a not in legal:
                        assert Q[s][a] is None
                        continue
                    if a in (0,4,5):
                        expected=Fraction(graph["terminal"][s][a])
                    else:
                        terms=graph["edges"][s][a-1]
                        assert terms
                        expected=Fraction(0)
                        for probability,child,fee in terms:
                            p=Fraction(probability); c=Fraction(fee)
                            assert p>=0 and c>=0
                            assert graph["states"][child]["tick"]==graph["states"][s]["tick"]+1
                            expected+=p*(V[child]-c)
                    assert Q[s][a]==expected,(w,s,a)
                    bellman_q_checks+=1
                assert V[s]==max(Q[s][a] for a in legal)
                assert Q[s][selected[w,s]]==V[s]
                bellman_v_checks+=1
                posterior=Fraction(graph["posterior"][s])
                assert 0<=posterior<=1
                records[w,s]=(V[s],Q[s],posterior,mask)
                denominators["belief"]+=1
                for a in (1,2,3):
                    if a in legal:denominators["Q"+str(a)]+=1
            for s in sorted(range(n),key=lambda s:-graph["states"][s]["tick"]):
                a=selected[w,s]
                if a in (0,4,5):
                    policy_values[s]=Fraction(graph["terminal"][s][a])
                else:
                    value=Fraction(0)
                    for p,child,c in graph["edges"][s][a-1]:
                        assert policy_values[child] is not None
                        value+=Fraction(p)*(policy_values[child]-Fraction(c))
                    policy_values[s]=value
                assert policy_values[s]==V[s]
                lookup_value_checks+=1
            policy_DPs+=1;worlds+=1
    assert len(groups)==52226
    assert sum(len(v)>1 for v in groups.values())==6449
    assert max(map(len,groups.values()))==4
    duplicate_by_hash={}
    for key,members in groups.items():
        actions={selected[x] for x in members}
        assert len(actions)==1
        if len(members)>1:
            duplicate_by_hash[digest(key)]=(key,members)
    cert_path=executed/"DUPLICATE_GROUP_CERTIFICATES.private.jsonl.gz"
    with gzip.open(cert_path,"rt") as f:
        certs=[json.loads(line) for line in f]
    assert len(certs)==6449
    assert len({x["hidden_and_mask_sha256"] for x in certs})==6449
    sse={name:Fraction(0) for name in denominators}
    half_ranges={name:Fraction(0) for name in denominators}
    nonzero={name:0 for name in denominators}
    conflicts=0;max_gap=Fraction(0)
    for item in certs:
        budget()
        key,members=duplicate_by_hash[item["hidden_and_mask_sha256"]]
        assert item["members"]==[list(x) for x in members]
        mask=key[-1]
        assert item["mask"]==mask
        legal=[a for a in range(6) if mask&(1<<a)]
        intersection=mask
        gaps={}
        for a in legal:
            gaps[a]=max(records[x][0]-records[x][1][a] for x in members)
            assert rational_field(item["worst_gap_by_action"][str(a)])==gaps[a]
        for x in members:
            v,q,p,m=records[x]
            assert m==mask
            intersection &= sum(1<<a for a in legal if q[a]==v)
        gap=min(gaps.values())
        assert rational_field(item["group_minimax_action_gap"])==gap
        assert item["optimal_action_intersection_mask"]==intersection
        assert item["least_index_minimax_action"]==min(a for a in legal if gaps[a]==gap)
        assert bool(intersection)==(gap==0)
        conflicts+=int(gap>0);max_gap=max(max_gap,gap)
        targets={"belief":[records[x][2] for x in members]}
        for a in (1,2,3):
            if a in legal:targets["Q"+str(a)]=[records[x][1][a] for x in members]
        assert set(item["prediction_bounds"])==set(targets)
        for name,ys in targets.items():
            # Pairwise identity is independent of the production moment formula.
            n=len(ys)
            minimum_sse=sum((ys[i]-ys[j])**2 for i in range(n) for j in range(i+1,n))/n
            half=(max(ys)-min(ys))/2
            record=item["prediction_bounds"][name]
            assert record["n"]==n
            assert rational_field(record["sse_min"])==minimum_sse
            assert rational_field(record["range"])==2*half
            assert rational_field(record["minimax_absolute_error"])==half
            assert rational_field(record["mean"])==sum(ys,Fraction(0))/n
            sse[name]+=minimum_sse
            half_ranges[name]=max(half_ranges[name],half)
            nonzero[name]+=int(half>0)
    assert conflicts==0 and max_gap==0
    for name in denominators:
        x=result["prediction_bounds"][name]
        assert x["eligible_states"]==denominators[name]
        assert rational_field(x["exact_uniform_state_MSE_lower"])==sse[name]/denominators[name]
        assert rational_field(x["exact_worst_state_absolute_error_lower"])==half_ranges[name]
        assert x["duplicate_groups_with_nonzero_target_range"]==nonzero[name]
    assert bellman_q_checks==222609
    assert bellman_v_checks==lookup_value_checks==59256
    assert worlds==policy_DPs==128
    budget()
    report={
        "schema":"hepta.representation-alias.independent-artifact-audit.v1",
        "status":"PASS",
        "result_sha256":digest(result_raw),
        "audit_source_sha256":digest(source.read_bytes()),
        "all_science_manifest_members_verified":len(file_manifest),
        "all_input_capsule_members_verified":len(input_manifest["members"]),
        "exact_optimal_Bellman_Q_equations":bellman_q_checks,
        "exact_optimal_Bellman_V_equations":bellman_v_checks,
        "finite_lookup_policy_DPs":policy_DPs,
        "finite_lookup_values_equal_exact_optimal":lookup_value_checks,
        "all59256_lookup_actions_are_optimal_and_constant_on_exact_groups":True,
        "duplicate_group_records_independently_checked":len(certs),
        "prediction_SSE_checked_via_pairwise_difference_identity":True,
        "conflict_groups":conflicts,
        "new_optimality_searches":0,
        "new_neural_forwards":0,"new_edited_checkpoints":0,
        "optimizer_calls":0,"fresh512_accessed":False,"final1024_accessed":False,
        "cost":{"CPU_seconds":time.process_time()-T0,"wall_seconds":time.perf_counter()-W0,
                "numpy_import_CPU_seconds":IMPORT_CPU,"numpy_import_wall_seconds":IMPORT_WALL,
                "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        "limits":"Artifact validation on disclosed raw-law cohort; finite lookup is not a linear neural head or future-data result."
    }
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with (out/"RESULT.json").open("xb") as f:f.write(raw)
    print(json.dumps({"status":"PASS","report_sha256":digest(raw),"report":report},indent=2))

if __name__=="__main__":
    main(Path(sys.argv[1]))
