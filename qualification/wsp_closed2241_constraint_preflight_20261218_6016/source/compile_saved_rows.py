"""Read-only compilation of frozen2241 policy rows; no Actor or optimizer."""
from fractions import Fraction as F
from pathlib import Path
import argparse, hashlib, io, json, math, os, resource, signal, sys, time, traceback

EDITABLE = (1, 2, 3)
GAMMA = F(100, 2**53 - 100)
OLD_D = F(1, 2**10)
EXPECTED_INPUT = "bd79d65fb68943431a7ce1cb37373b4b11e504e5e22a78eba679436e03ca041b"

def need(ok, text):
    if not ok: raise ValueError(text)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def fr(x): return F.from_float(float(x))
def enc(x):
    if isinstance(x, F): return {"numerator":str(x.numerator),"denominator":str(x.denominator),"value":float(x)}
    raise TypeError(type(x).__name__)

def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False,default=enc)+"\n").encode()

def save(root,name,obj):
    raw=canonical(obj)
    with (root/name).open("xb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
    return {"path":name,"bytes":len(raw),"sha256":sha(raw)}

def sqrt_upper(value,bits=80):
    need(value>=0,"nonnegative squared bound")
    k=math.isqrt((value.numerator << (2*bits))//value.denominator)
    result=F(k,2**bits)
    if result*result<value: result+=F(1,2**bits)
    need(result*result>=value and (result==0 or (result-F(1,2**bits))**2<value),"exact outward sqrt")
    return result

def read_pin(pin):
    raw=Path(pin["path"]).read_bytes()
    need((len(raw),sha(raw))==(pin["bytes"],pin["sha256"]),"input pin "+pin["path"])
    return raw

def execute(p,root,counts):
    import numpy as np
    from f32_codec import decode_f32
    raw=read_pin(p["inputs"]["combined2241"])
    need(sha(raw)==EXPECTED_INPUT,"sole captured input identity")
    with np.load(io.BytesIO(raw),allow_pickle=False) as z: d={k:z[k].copy() for k in z.files}
    need(set(d)=={"hidden49","BP4_q","masks","desired_actions","world_indices","local_states","global_ids","domain","reference_head","old1387_target_position"},"complete ten-role schema")
    h0,q0,masks,labels=(d[k] for k in ("hidden49","BP4_q","masks","desired_actions"))
    need(h0.shape==(2241,49) and q0.shape==(2241,6) and masks.shape==(2241,6) and labels.shape==(2241,),"frozen dimensions")
    need(h0.dtype==q0.dtype==np.float64 and masks.dtype==bool and labels.dtype==np.uint8,"exact saved types")
    need(np.isfinite(h0).all() and np.isfinite(q0).all() and np.all(np.abs(h0)<=1) and np.all(h0[:,-1]==1),"finite head domain")
    need(np.array_equal(d["domain"],np.r_[np.zeros(1387,np.uint8),np.ones(854,np.uint8)]),"old and new row partition")
    need(int(d["old1387_target_position"])==703,"old single target identity")
    head={};nets={}
    for name in ("BP4","R"):
        net={k:np.asarray(v,np.float64) for k,v in decode_f32(read_pin(p["inputs"][name])).items()}
        nets[name]=net;head[name]=np.column_stack((net["w2"],net["b2"]))
    need(head["BP4"].tobytes()==d["reference_head"].tobytes(),"all196 reference words equal actual BP4")
    need(all(nets["BP4"][k].tobytes()==nets["R"][k].tobytes() for k in ("w1","b1")),"same original trunk")
    bf=[[fr(x) for x in row] for row in head["BP4"]]
    rf=[[fr(x) for x in row] for row in head["R"]]
    bdist=sum(((b-r)**2 for b,r in zip(bf[3],rf[3])),F(0))
    qdist=sum(((b-r)**2 for br,rr in zip(bf[:3],rf[:3]) for b,r in zip(br,rr)),F(0))
    radius2=F(16)-bdist
    need(radius2>0 and bdist+qdist<=16,"historical full196 radius4 contains BP4")
    old=np.where(masks,q0,-np.inf).argmax(1).astype(np.uint8)
    changed=np.flatnonzero(old!=labels).astype(int).tolist()
    need(len(changed)==20 and sum(i<1387 for i in changed)==1 and changed[0]==703,"one old plus nineteen frozen new target changes")
    counts["saved_score_first_argmax_rows"]=2241
    identities=[];target_rows=[];box_fail=[];ball_fail=[];fixed=[]
    largest2=F(0);largest_row=None;min_power=0;strict_count=0;changed_comparisons=0
    for word in h0.view(np.uint64).reshape(-1).tolist():
        if word&0x7fffffffffffffff:
            e=(word>>52)&2047;min_power=min(min_power,-1074 if e==0 else e-1075)
    need(min_power>=-873,"finite F32 head grid excludes F64 subnormal arithmetic")
    for i,row in enumerate(h0):
        h=[fr(v) for v in row];ah=[abs(v) for v in h]
        h1=sum(ah,F(0));h2=sum((v*v for v in h),F(0))
        old_abs={a:sum((v*abs(b) for v,b in zip(ah,bf[a-1])),F(0)) for a in EDITABLE}
        ref_abs={a:sum((v*abs(r) for v,r in zip(ah,rf[a-1])),F(0)) for a in EDITABLE}
        w=int(labels[i]);legal=np.flatnonzero(masks[i]).astype(int).tolist();need(w in legal,"target action legal")
        changed_state=i in changed
        for u in legal:
            if u==w:continue
            strict=u<w;gap=fr(q0[i,w])-fr(q0[i,u]);m=int(w in EDITABLE)+int(u in EDITABLE)
            if not m:
                passed=gap>0 if strict else gap>=0;fixed.append([i,w,u,int(strict),passed])
                need(passed,"fixed terminal first-argmax already satisfied");continue
            k=len(identities);identities.append([i,w,u,int(strict),int(changed_state)])
            strict_count+=strict;changed_comparisons+=changed_state
            sold=old_abs.get(w,F(0))+old_abs.get(u,F(0))
            err_box=GAMMA*(2*sold+OLD_D*m*h1)
            box_max=gap+OLD_D*m*h1+err_box
            box_impossible=box_max<=0 if strict else box_max<0
            centered=gap
            for sign,a in ((1,w),(-1,u)):
                if a in EDITABLE:centered+=sign*sum((v*(r-b) for v,r,b in zip(h,rf[a-1],bf[a-1])),F(0))
            combined_radius_support=sqrt_upper(radius2*m*h2)
            snew=ref_abs.get(w,F(0))+ref_abs.get(u,F(0))+combined_radius_support
            err_ball=GAMMA*(sold+snew)
            ball_max=centered+combined_radius_support+err_ball
            ball_impossible=ball_max<=0 if strict else ball_max<0
            needed=max(F(0),-gap-err_ball);needed2=needed*needed/(m*h2)
            if needed2>largest2:largest2=needed2;largest_row=k
            detail={"comparison":k,"row":i,"domain":int(d["domain"][i]),"world_index":int(d["world_indices"][i]),
                "local_state":int(d["local_states"][i]),"winner":w,"competitor":u,"strict":strict,"saved_BP4_gap":gap,
                "old_box_actual_margin_upper_bound":box_max,"historical_R_radius_actual_margin_upper_bound":ball_max,
                "necessary_BP4_delta_squared_norm_lower_bound_under_historical_R_radius":needed2}
            if changed_state:target_rows.append(detail)
            if box_impossible:box_fail.append(detail)
            if ball_impossible:ball_fail.append(detail)
        counts["rows_compiled"]+=1
    counts.update(editable_comparisons=len(identities),fixed_comparisons=len(fixed),strict_editable_comparisons=int(strict_count),changed_state_editable_comparisons=int(changed_comparisons))
    bio=io.BytesIO();np.savez_compressed(bio,comparison_rows=np.asarray(identities,np.int32),fixed_rows=np.asarray(fixed,np.int32),changed_state_rows=np.asarray(changed,np.int32))
    raw=bio.getvalue()
    with (root/"ROW_IDENTITIES.private.npz").open("xb") as f:f.write(raw)
    row_pin={"path":"ROW_IDENTITIES.private.npz","bytes":len(raw),"sha256":sha(raw)}
    details=save(root,"EXACT_ROW_BOUNDS.json",{"target_comparisons":target_rows,"old_box_impossibility_witnesses":box_fail,
        "historical_R_radius_single_row_impossibility_witnesses":ball_fail,
        "bounds_use_actual_stored_F32_coefficients_with_normal_F64_gamma100_arithmetic":True,
        "no_cast_bound_needed_for_this_necessary_condition_on_already_stored_words":True})
    for pin in p["inputs"].values():read_pin(pin)
    return {"status":"COMPLETE_READ_ONLY_CONSTRAINT_COMPILATION","inputs_sha256":EXPECTED_INPUT,"counts":counts,"changed_rows":changed,
        "row_identities":row_pin,"exact_bounds":details,"all_fixed_terminal_tie_checks_pass":True,"minimum_nonzero_H_raw_dyadic_power":min_power,
        "BP4_full196_squared_distance_to_R":bdist+qdist,"fixed_BP4_B49_squared_distance_to_R_B49":bdist,
        "remaining_Q147_R_radius_squared":radius2,"old_BP4_Linf_box_halfwidth":OLD_D,
        "old_box_has_single_row_actual_action_impossibility_witness":bool(box_fail),"old_box_impossible_comparisons":len(box_fail),
        "historical_R_radius_single_row_impossibility_count":len(ball_fail),
        "maximum_necessary_BP4_delta_squared_norm_lower_bound":largest2,"maximum_necessary_lower_bound_comparison":largest_row,
        "shared_Q147_feasibility_or_infeasibility_proved":False,"new_weight_candidate":False,
        "scope":"Exposed289 worlds protected2241 rows. Necessary single-comparison bounds and legal row identities only. No optimizer or new policy. Absence of these obstructions is not joint linear/F32 feasibility.",
        "local_numeric_profile":{"python":sys.version,"executable":sys.executable,"numpy":np.__version__}}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--protocol",required=True);ap.add_argument("--protocol-sha256",required=True)
    a=ap.parse_args();raw=Path(a.protocol).read_bytes();need(sha(raw)==a.protocol_sha256,"frozen protocol")
    p=json.loads(raw)
    for pin in p["source_pins"].values():read_pin(pin)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    root=Path(p["output_root"]);need(os.statvfs(root.parent).f_bavail*os.statvfs(root.parent).f_frsize>=16777216,"minimum16MiB free")
    root.mkdir(exist_ok=False)
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError("frozen60 second wall cap")))
    signal.alarm(60);resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    start=time.monotonic();cpu=time.process_time()
    counts={"rows_compiled":0,"new_Actor":0,"new_head_forward":0,"new_optimizer":0,"new_backward":0,"new_value_DP":0,
        "new_Boolean_DP":0,"new_policy_selection":0,"new_checkpoint":0,"new_worlds":0,"new_entropy":0,"new_native_calls":0}
    save(root,"CLAIM.json",{"protocol_sha256":a.protocol_sha256,"automatic_retry":False,"counts":counts.copy()})
    try:result=execute(p,root,counts);code=0
    except BaseException as e:
        result={"status":"FAILED_READ_ONLY_PREFLIGHT_PRESERVED","error":repr(e),"traceback":traceback.format_exc(),"counts":counts};code=1
    result.update(protocol_sha256=a.protocol_sha256,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(root,"RESULT.json",result)
    save(root,"OUTPUT_MANIFEST.json",{"files":[{"path":x.name,"bytes":x.stat().st_size,"sha256":sha(x.read_bytes())} for x in sorted(root.iterdir()) if x.is_file()]})
    print(json.dumps({k:v for k,v in result.items() if k not in ("local_numeric_profile","traceback")},default=enc,sort_keys=True),flush=True)
    return code

if __name__=="__main__":raise SystemExit(main())
