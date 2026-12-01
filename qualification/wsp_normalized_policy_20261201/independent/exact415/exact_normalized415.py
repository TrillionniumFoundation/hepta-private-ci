#!/usr/bin/env python3
"""Independent exact normalized-law evaluation of two fixed archived policies.
No neural forward, optimizer, state generation, or policy selection.
Fractions and common-denominator integer vectors implement the mathematical law.
"""
import os,sys,time,json,math,io,gzip,zipfile,hashlib,signal,resource,traceback
from pathlib import Path
from fractions import Fraction as Q
from functools import lru_cache

ROOT=Path(__file__).parent
START_WALL=time.monotonic()
MAX_BITS=262144
class BudgetExceeded(RuntimeError): pass
def check_budget():
    if time.process_time()>=118 or time.monotonic()-START_WALL>=585:
        raise BudgetExceeded("predeclared CPU/wall reserve reached")
def on_limit(signum,frame):
    raise BudgetExceeded("native resource signal "+str(signum))
signal.signal(signal.SIGXCPU,on_limit)
signal.signal(signal.SIGALRM,on_limit)
signal.alarm(590)
resource.setrlimit(resource.RLIMIT_CPU,(119,120))
resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
import numpy as np

def sha(b): return hashlib.sha256(b).hexdigest()
def js(x): return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def put(name,b):
    p=ROOT/name
    with p.open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    return {"bytes":len(b),"sha256":sha(b)}
def f64(x):
    v=float(x)
    assert math.isfinite(v)
    return Q.from_float(v)
def ratio(x):
    return {"n":hex(x.numerator),"d":hex(x.denominator)}
def vector(v):
    n,d=v
    assert d>0 and sum(n)==d and all(x>=0 for x in n)
    return {"n":[hex(x) for x in n],"d":hex(d)}
def reduce_vector(n,d):
    assert d>0 and sum(n)==d and all(x>=0 for x in n)
    assert d.bit_length()<=MAX_BITS
    g=math.gcd(d,*n)
    if g>1:n=[x//g for x in n];d//=g
    assert sum(n)==d
    return tuple(n),d
def normalize_row(row):
    q=[f64(x) for x in row]
    assert q and all(x>=0 for x in q) and sum(q)>0
    d=math.lcm(*(x.denominator for x in q))
    n=[x.numerator*(d//x.denominator) for x in q]
    total=sum(n)
    common=math.gcd(total,*n)
    nums=tuple(x//common for x in n);den=total//common
    assert sum(nums)==den
    return nums,den,sum(q)
def common_matrix(rows):
    normalized=[normalize_row(r) for r in rows]
    width=len(normalized[0][0])
    assert all(len(v[0])==width for v in normalized)
    d=math.lcm(*(x[1] for x in normalized))
    assert d.bit_length()<=MAX_BITS
    m=tuple(tuple(x*(d//rd) for x in nums) for nums,rd,_ in normalized)
    assert all(sum(row)==d for row in m)
    return m,d,normalized
def matvec(v,m,d):
    check_budget()
    n,vd=v
    assert len(n)==len(m) and all(sum(row)==d for row in m)
    out=[sum(n[i]*m[i][j] for i in range(len(n))) for j in range(len(m[0]))]
    return reduce_vector(out,vd*d)
def emit_condition(v,em,y):
    n,d=v; e,ed=em
    w=[n[i]*e[i][y] for i in range(len(n))]
    total=sum(w)
    assert total>0
    # Both common old denominator and emission denominator cancel on conditioning.
    return reduce_vector(w,total)
def predictive(v,em):
    n,d=v; e,ed=em
    z=tuple(sum(n[i]*e[i][y] for i in range(len(n))) for y in (0,1))
    assert sum(z)==d*ed and all(x>=0 for x in z)
    return tuple(Q(x,d*ed) for x in z)
def noise_decoder(c,r,positive):
    cn,cd,_=common_matrix(c)
    rr=f64(r); noise=((rr,1-rr),(1-rr,rr))
    pair=[[sum(noise[k][i]*Q(cn[i][j],cd) for i in (0,1)) for j in (0,1)] for k in (0,1)]
    assert all(sum(row)==1 for row in pair)
    ed=math.lcm(*(x.denominator for row in pair for x in row))
    vals=tuple(tuple(pair[int(p)][j].numerator*(ed//pair[int(p)][j].denominator) for j in (0,1)) for p in positive)
    assert all(sum(row)==ed for row in vals)
    return vals,ed
def toy_controls():
    # Unequal non-unit row sums and non-symmetric decoder catch orientation/normalization errors.
    rows=((.25,.5),(.5,.125));m,d,_=common_matrix(rows)
    out=matvec(((1,3),4),m,d)
    expected=(Q(1,4)*Q(1,3)+Q(3,4)*Q(4,5),Q(1,4)*Q(2,3)+Q(3,4)*Q(1,5))
    assert tuple(Q(x,out[1]) for x in out[0])==expected
    e=noise_decoder(((.25,.5),(.5,.125)),.75,(False,True))
    cq=((Q(1,3),Q(2,3)),(Q(4,5),Q(1,5)))
    ref=((Q(3,4)*cq[0][0]+Q(1,4)*cq[1][0],Q(3,4)*cq[0][1]+Q(1,4)*cq[1][1]),
         (Q(1,4)*cq[0][0]+Q(3,4)*cq[1][0],Q(1,4)*cq[0][1]+Q(3,4)*cq[1][1]))
    assert tuple(tuple(Q(x,e[1]) for x in row) for row in e[0])==ref
    p=predictive(((1,3),4),e);assert sum(p)==1
    v=emit_condition(((1,3),4),e,1)
    assert Q(v[0][0],v[1])==(Q(1,4)*ref[0][1])/p[1]
    fail=f64(.16);assert fail+(1-fail)*p[0]+(1-fail)*p[1]==1
    return {"orientation":"PASS","separate_row_normalization":"PASS","noise_then_decoder":"PASS","conditioning":"PASS","exact_failure_complement":"PASS"}

def run():
    pb=globals()["_PROTOCOL_CAPTURED"]; protocol=json.loads(pb)
    result={"schema":"hepta.normalized415.exact-reference.v1","status":"RUNNING","source_sha256":protocol["source_sha256"],"protocol_sha256":sha(pb),"final_holdout":False,"neural_forwards":0,"optimizer_steps":0,"new_states":0}
    controls=toy_controls()
    ip=protocol["inputs"]
    ab=Path(ip["archive_path"]).read_bytes()
    assert len(ab)==ip["archive_bytes"] and sha(ab)==ip["archive_sha256"]
    z=zipfile.ZipFile(io.BytesIO(ab))
    originals={}
    for key in ("model","graph","arrays"):
        pin=ip[key];b=z.read(pin["member"])
        if "member_sha256" in pin:assert sha(b)==pin["member_sha256"]
        raw=gzip.decompress(b) if key!="arrays" else b
        assert sha(raw)==pin["sha256"]
        originals[key]=raw
        put("INPUT_"+key+(".json.gz" if key!="arrays" else ".npz"),b)
    del z,ab
    model=json.loads(originals["model"]);graph=json.loads(originals["graph"])
    with np.load(io.BytesIO(originals["arrays"]),allow_pickle=False) as ar:
        arrays={k:ar[k].copy() for k in ("KEEP_scores","KEEP_actions","KEEP_values","GD128_FULL_scores","GD128_FULL_actions","GD128_FULL_values")}
    states=graph["states"];pub=graph["public"];N=len(states);coords=model["coordinates"]
    assert N==415 and len(coords)==33 and coords==[-1+i/16 for i in range(1,32)]+[-1.,1.]
    assert graph["initial"]==0 and pub["deadline"]==pub["target_tick"]==6
    assert len(graph["edges"])==len(graph["masks"])==len(graph["keys"])==N
    assert sorted(graph["order"])==list(range(N))
    rank={i:k for k,i in enumerate(graph["order"])}
    histories=[]
    for i,s in enumerate(states):
        assert not s["terminal"] and s["submitted"] is None and 0<=s["tick"]<=6
        assert json.loads(graph["keys"][i])==s
        h=tuple((int(o["source_tick"]),int(o["observation_tick"]),int(o["observation"]),float(o["reliability"]).hex()) for o in s["history"])
        assert len(h)<=3 and all(0<=a<b<=s["tick"] and y in (0,1) and r==float(pub["reliability"][b-1]).hex() for a,b,y,r in h)
        assert all(h[j][1]<h[j+1][1] for j in range(len(h)-1))
        histories.append(h)
        before=s["tick"]<6
        read=before and s["budget"]>0 and not s["broken"] and s["pending"] is None and s["tick"]+pub["read_delay"][s["tick"]]<=6
        assert graph["masks"][i]==[True,before,read,before and s["broken"],True,True]
    actions={}
    for name in ("KEEP","GD128_FULL"):
        sc=arrays[name+"_scores"];ac=arrays[name+"_actions"]
        assert sc.shape==(N,6) and str(sc.dtype)=="float64" and ac.shape==(N,) and str(ac.dtype)=="int64"
        assert np.isfinite(sc).all()
        derived=[]
        for i,row in enumerate(sc):
            chosen=0
            for a in range(1,6):
                if graph["masks"][i][a] and row[a]>row[chosen]:chosen=a
            assert chosen==int(ac[i])
            derived.append(chosen)
        actions[name]=derived
    # Normalize all stored rows, including schedule-unused tables; only schedule-fixed tables advance mass.
    matrices={};normout=[]
    for tab in model["core"]["tables"]:
        key=(int(tab["drive"]),float(tab["dt"]).hex())
        assert key not in matrices and len(tab["matrix"])==33 and all(len(row)==33 for row in tab["matrix"])
        m,d,nr=common_matrix(tab["matrix"]);matrices[key]=(m,d)
        normout.append({"drive":key[0],"dt_hex":key[1],"common_denominator_hex":hex(d),"rows":[{"n":[hex(x) for x in n],"d":hex(rd),"stored_row_sum":ratio(s)} for n,rd,s in nr]})
    crows=[normalize_row(row) for row in model["confusion"]]
    assert len(crows)==2 and all(len(x[0])==2 for x in crows)
    transitions=[matrices[(int(pub["drive"][t]),float(pub["duration"][t]).hex())] for t in range(6)]
    emissions=[noise_decoder(model["confusion"],pub["reliability"][t],[x>0 for x in coords]) for t in range(6)]
    prior=[0]*33;prior_positions=[]
    for sign in (-1,1):
        target=sign*f64(pub["prior_distance"])
        dist=[abs(f64(coords[i])-target) for i in range(31)]
        best=min(dist);positions=[i for i,x in enumerate(dist) if x==best]
        assert len(positions)==1 and best==0
        pos=positions[0];prior[pos]+=1;prior_positions.append(pos)
    prior=reduce_vector(prior,2)
    put("NORMALIZED_LAW.json",js({"transition_tables":normout,"decoder_rows":[{"n":[hex(x) for x in n],"d":hex(d),"stored_row_sum":ratio(s)} for n,d,s in crows],"emissions":[{"n":[[hex(x) for x in row] for row in e],"d":hex(d)} for e,d in emissions],"prior":vector(prior),"prior_positions":prior_positions,"failure":ratio(f64(pub["failure_probability"])),"failure_complement":ratio(1-f64(pub["failure_probability"])),"ratio_encoding":"signed 0x hex integers; exact n/d; vectors use common d"}))
    @lru_cache(maxsize=None)
    def mass(t,h):
        check_budget()
        assert 0<=t<=6 and (not h or h[-1][1]<=t)
        if t==0:
            assert not h
            return prior
        obs=h[-1] if h and h[-1][1]==t else None
        prev=h[:-1] if obs else h
        v=matvec(mass(t-1,prev),*transitions[t-1])
        if obs:v=emit_condition(v,emissions[t-1],obs[2])
        assert sum(v[0])==v[1]
        return v
    P=[None]*N;current_ids=[];mass_ids={};mass_records=[]
    def get_mass_id(t,h):
        key=(t,h)
        if key not in mass_ids:
            v=mass(t,h);mid=len(mass_records);mass_ids[key]=mid
            mass_records.append({"id":mid,"tick":t,"history":[list(x) for x in h],"mass":vector(v)})
        return mass_ids[key]
    belief_file=(ROOT/"BELIEFS_EXACT.jsonl").open("xb")
    try:
        for i,s in enumerate(states):
            check_budget();h=histories[i]
            mid=get_mass_id(s["tick"],h);eid=get_mass_id(6,h)
            n,d=mass(6,h);P[i]=Q(sum(x for x,c in zip(n,coords) if c>0),d)
            assert 0<=P[i]<=1
            current_ids.append(mid)
            belief_file.write(js({"state":i,"history":[list(x) for x in h],"current_mass_id":mid,"deadline_mass_id":eid,"P_endpoint_positive":ratio(P[i]),"P_display":float(P[i]),"raw_stored_P_display":graph["posterior"][i]}))
            if i%16==0:belief_file.flush();os.fsync(belief_file.fileno())
        belief_file.flush();os.fsync(belief_file.fileno())
    finally:belief_file.close()
    put("MASS_VECTORS_EXACT.json",js({"vectors":mass_records,"all_sums_equal_denominator":True}))
    failure=f64(pub["failure_probability"]);assert 0<=failure<=1
    edges=[[[] for _ in range(3)] for _ in range(N)];edge_records=[];branch_count=0
    edgefile=(ROOT/"EDGES_EXACT.jsonl").open("xb")
    try:
        for i,s in enumerate(states):
            check_budget()
            for slot,old_edges in enumerate(graph["edges"][i]):
                action=slot+1
                assert bool(old_edges)==bool(graph["masks"][i][action])
                if not old_edges:continue
                pending=({"source_tick":s["tick"],"due_tick":s["tick"]+pub["read_delay"][s["tick"]]} if action==2 else s["pending"])
                due=pending is not None and pending["due_tick"]==s["tick"]+1
                probs=predictive(mass(s["tick"]+1,histories[i]),emissions[s["tick"]]) if due else None
                expected=(["failure"] if failure>0 else [])+([0,1] if failure<1 else []) if due else ["deterministic"]
                got=[]
                for ei,(rawp,j,fee) in enumerate(old_edges):
                    assert isinstance(j,int) and 0<=j<N and rank[j]>rank[i] and states[j]["tick"]==s["tick"]+1
                    assert rawp>0 and math.isfinite(float(rawp))
                    nxt=states[j]
                    if not due:
                        assert histories[j]==histories[i]
                        tag="deterministic";p=Q(1)
                    elif len(histories[j])==len(histories[i]):
                        assert histories[j]==histories[i] and nxt["broken"] and nxt["pending"] is None
                        tag="failure";p=failure
                    else:
                        assert len(histories[j])==len(histories[i])+1 and histories[j][:-1]==histories[i]
                        source_tick,obs_tick,y,r=histories[j][-1]
                        assert source_tick==pending["source_tick"] and obs_tick==s["tick"]+1 and r==float(pub["reliability"][s["tick"]]).hex()
                        assert not nxt["broken"] and nxt["pending"] is None
                        tag=y;p=(1-failure)*probs[y]
                    assert tag not in got and p>0;got.append(tag)
                    feeq=f64(fee)
                    # Preserve the represented fee word. No unrounding, fee recomputation, or charge removal.
                    edges[i][slot].append((p,j,feeq))
                    edgefile.write(js({"state":i,"action":action,"edge_index":ei,"target":j,"branch":tag,"normalized_mass":ratio(p),"mass_display":float(p),"original_stored_mass":ratio(f64(rawp)),"original_fee":ratio(feeq),"original_fee_hex":float(fee).hex()}))
                    branch_count+=1
                assert set(got)==set(expected) and sum(p for p,_,_ in edges[i][slot])==1
            if i%16==0:edgefile.flush();os.fsync(edgefile.fileno())
        edgefile.flush();os.fsync(edgefile.fileno())
    finally:edgefile.close()
    vals={name:[None]*N for name in actions};delta=[None]*N
    value_file=(ROOT/"VALUES_EXACT.jsonl").open("xb")
    def qvalue(i,a,continuation):
        if a==0:return Q(0)
        if a==4:return 1-2*P[i]
        if a==5:return 2*P[i]-1
        assert 1<=a<=3 and edges[i][a-1]
        assert all(continuation[j] is not None for _,j,_ in edges[i][a-1])
        # The original represented fee is inside each corresponding branch.
        return sum((p*(continuation[j]-fee) for p,j,fee in edges[i][a-1]),Q(0))
    try:
        for pos,i in enumerate(reversed(graph["order"])):
            check_budget()
            for name in actions:
                a=actions[name][i]
                vals[name][i]=qvalue(i,a,vals[name])
                assert vals[name][i].denominator.bit_length()<=MAX_BITS
            delta[i]=vals["GD128_FULL"][i]-vals["KEEP"][i]
            # Algebraically independent coupled-difference check for the same fixed transitions/fees.
            b=actions["KEEP"][i];c=actions["GD128_FULL"][i]
            if b==c:
                coupled=sum((p*delta[j] for p,j,_ in edges[i][c-1]),Q(0)) if 1<=c<=3 else Q(0)
            else:
                advantage=qvalue(i,c,vals["KEEP"])-vals["KEEP"][i]
                coupled=advantage+(sum((p*delta[j] for p,j,_ in edges[i][c-1]),Q(0)) if 1<=c<=3 else Q(0))
            assert delta[i]==coupled
            value_file.write(js({"state":i,"KEEP_action":b,"GD128_FULL_action":c,"KEEP_V":ratio(vals["KEEP"][i]),"GD128_FULL_V":ratio(vals["GD128_FULL"][i]),"Delta":ratio(delta[i]),"KEEP_display":float(vals["KEEP"][i]),"GD128_FULL_display":float(vals["GD128_FULL"][i]),"Delta_display":float(delta[i]),"raw_KEEP_display":float(arrays["KEEP_values"][i]),"raw_GD128_FULL_display":float(arrays["GD128_FULL_values"][i]),"coupled_recurrence_equal":True}))
            if pos%16==0:value_file.flush();os.fsync(value_file.fileno())
        value_file.flush();os.fsync(value_file.fileno())
    finally:value_file.close()
    # Store one small exact per-state table plus raw action/scalar bindings for external interval containment.
    indices=list(range(N));mins=min(indices,key=lambda i:delta[i]);maxs=max(indices,key=lambda i:delta[i])
    result.update({"status":"COMPLETE","states":N,"edges":branch_count,"current_and_deadline_mass_vectors":len(mass_records),"cached_mass_vectors":mass.cache_info().currsize,"controls":controls,"score_to_actual_action_all_equal":True,"all_transition_rows_and_decoder_rows_exact_sum_one":True,"all_nonempty_action_edge_masses_exact_sum_one":True,"all_coupled_recurrences_equal":True,"action_changes":sum(a!=b for a,b in zip(actions["KEEP"],actions["GD128_FULL"])),"delta_negative_states":[i for i in indices if delta[i]<0],"delta_zero_states":[i for i in indices if delta[i]==0],"delta_positive_count":sum(x>0 for x in delta),"root":{"KEEP":ratio(vals["KEEP"][0]),"GD128_FULL":ratio(vals["GD128_FULL"][0]),"Delta":ratio(delta[0]),"KEEP_display":float(vals["KEEP"][0]),"GD128_FULL_display":float(vals["GD128_FULL"][0]),"Delta_display":float(delta[0])},"minimum_delta":{"state":mins,"value":ratio(delta[mins]),"display":float(delta[mins])},"maximum_delta":{"state":maxs,"value":ratio(delta[maxs]),"display":float(delta[maxs])},"max_abs_stored_float_posterior_difference_display":max(float(abs(P[i]-f64(graph["posterior"][i]))) for i in indices),"max_abs_stored_float_KEEP_value_difference_display":max(float(abs(vals["KEEP"][i]-f64(arrays["KEEP_values"][i]))) for i in indices),"max_abs_stored_float_GD128_FULL_value_difference_display":max(float(abs(vals["GD128_FULL"][i]-f64(arrays["GD128_FULL_values"][i]))) for i in indices),"law_change_not_fresh_holdout":True,"common_law":"original KEEP table and decoder words, exactly separately row normalized","source_law_source_commit":protocol["source_law_source_commit"],"no_generalization_or_real_market_claim":True,"wall_seconds":time.monotonic()-START_WALL,"process_cpu_seconds":time.process_time(),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"versions":{"python":sys.version,"numpy":np.__version__}})
    put("SUMMARY.json",js(result))
    manifest={}
    for name in ["INPUT_model.json.gz","INPUT_graph.json.gz","INPUT_arrays.npz","NORMALIZED_LAW.json","BELIEFS_EXACT.jsonl","MASS_VECTORS_EXACT.json","EDGES_EXACT.jsonl","VALUES_EXACT.jsonl","SUMMARY.json","exact_normalized415.py","PROTOCOL.json","SOURCE_SEAL.json","source_law_lib.rs","run_once.py","RUN_INTENT.json"]:
        b=(ROOT/name).read_bytes();manifest[name]={"bytes":len(b),"sha256":sha(b)}
    put("OUTPUT_MANIFEST.json",js({"members":manifest,"status":"COMPLETE","root":str(ROOT)}))
    print(json.dumps({"status":"COMPLETE","states":N,"edges":branch_count,"negative_states":result["delta_negative_states"],"zero_count":len(result["delta_zero_states"]),"positive_count":result["delta_positive_count"],"root_KEEP":result["root"]["KEEP_display"],"root_GD128_FULL":result["root"]["GD128_FULL_display"],"root_delta":result["root"]["Delta_display"],"minimum_delta_state":mins,"minimum_delta":float(delta[mins]),"posterior_stored_float_maxdiff":result["max_abs_stored_float_posterior_difference_display"],"wall_seconds":result["wall_seconds"],"cpu_seconds":result["process_cpu_seconds"],"summary_sha256":sha((ROOT/"SUMMARY.json").read_bytes())},sort_keys=True),flush=True)

if __name__=="__main__":
    try:run()
    except BaseException as e:
        out={"status":"PARTIAL_OR_FAILED","error_type":type(e).__name__,"error":str(e),"wall_seconds":time.monotonic()-START_WALL,"process_cpu_seconds":time.process_time(),"no_automatic_rerun":True,"final_holdout":False}
        try:put("FAILED_OR_PARTIAL.json",js(out))
        except BaseException:pass
        print(json.dumps(out,sort_keys=True),flush=True)
        traceback.print_exc()
        raise
