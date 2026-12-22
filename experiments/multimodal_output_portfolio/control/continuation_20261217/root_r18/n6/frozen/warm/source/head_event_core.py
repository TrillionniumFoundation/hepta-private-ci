"""One shared video-head row: finite integer event proposals and exact acceptance guards.
The LP is only a proposal. Scientific acceptance requires actual F32, canonical codec,
all unchanged early payloads, all original96 gates, and a strictly larger actual Q32 leaf.
"""
from fractions import Fraction as F
import hashlib, json, math, struct

SEED = "e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
VIDEO_LENGTH = 12288
VIDEO_DENOMINATOR = VIDEO_LENGTH*255*255
EARLY = (3,58,67)
VIDEO_IDS = tuple(sorted(EARLY + tuple(11+9*b+t for b in range(8) for t in (0,1))))
RHO = F(84,1024)
PIXEL_GUARD = 1/64
MIN_BIAS_WINDOW = 2**-18
def need(ok, message):
    if not ok: raise ValueError(message)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def pair(x): return [str(x.numerator),str(x.denominator)]
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def pixel_range(k,target,strict=False):
    need(type(k) is int and type(target) is int and 0<=k<=255 and 0<=target<=255,"integer RGB byte")
    radius=abs(k-target)-int(strict)
    need(radius>=0,"strict event must have nonzero current error")
    return max(0,target-radius),min(255,target+radius)
def preactivation_bounds(low,high):
    """Conservative interior proposal bins, not an IEEE/tanh correctness certificate."""
    need(0<=low<=high<=255,"contiguous allowed integer pixel interval")
    left=max(0.0,low-0.5+PIXEL_GUARD)
    right=min(255.0,high+0.5-PIXEL_GUARD)
    return (None if left==0 else math.atanh(2*left/255-1),
            None if right==255 else math.atanh(2*right/255-1))
def observation_identity(observations):
    need(len(observations)==152,"8 contexts by19 actual video heads")
    for i,row in enumerate(observations):
        context,ordinal=divmod(i,19)
        need(row["context"]==context and row["payload_id"]==VIDEO_IDS[ordinal],"fixed context/payload order")
        need(row["early"]==(row["payload_id"] in EARLY),"early payload class")
        need(len(row["features"])==17 and row["features"][-1]==1.0
             and all(math.isfinite(v) and abs(v)<=1 for v in row["features"]),"actual bounded private features")
        need(len(row["decoded"])==len(row["target"])==VIDEO_LENGTH,"whole video pixels")
        need(all(type(v) is int and 0<=v<=255 for v in row["decoded"]),"decoded byte values")
        need(all(type(v) is int and 0<=v<=255 for v in row["target"]),"target byte values")
        if not row["early"]:
            need(type(row["leaf_count"]) is int and row["leaf_count"]>0,"positive original terminal leaf")
    return True

def choose_event(observations, pre_chart, bias, check=lambda:None):
    """Finite analytic bias-window scan over12288 rows; no LP, head, or lambda scan.
    Priority is original leaf count times guaranteed integer SSE reduction, then
    wider verified proposal window, smaller bias displacement, pixel and call order.
    """
    observation_identity(observations)
    need(len(pre_chart)==152 and all(len(r)==VIDEO_LENGTH for r in pre_chart)
         and len(bias)==VIDEO_LENGTH,"complete fixed F64 proposal chart")
    best=None
    windows=events=0
    for pixel in range(VIDEO_LENGTH):
        check()
        lower=max(-float(RHO),-4-float(bias[pixel]))
        upper=min(float(RHO),4-float(bias[pixel]))
        for n,row in enumerate(observations):
            k,t=row["decoded"][pixel],row["target"][pixel]
            a=float(pre_chart[n][pixel]);need(math.isfinite(a),"finite proposal chart")
            allowed=(k,k) if row["early"] else pixel_range(k,t)
            lo,hi=preactivation_bounds(*allowed)
            if lo is not None: lower=max(lower,lo-a)
            if hi is not None: upper=min(upper,hi-a)
            if lower>=upper: break
        if lower>=upper: continue
        windows+=1
        for n,row in enumerate(observations):
            if row["early"]: continue
            k,t=row["decoded"][pixel],row["target"][pixel]
            distance=abs(k-t)
            if distance<2: continue
            # This strict shrink gives >=3 integer squared-error units, so a
            # changed terminal joint reward exceeds one Q32 unit before rounding.
            lo,hi=preactivation_bounds(*pixel_range(k,t,True))
            a=float(pre_chart[n][pixel])
            left=max(lower,lo-a) if lo is not None else lower
            right=min(upper,hi-a) if hi is not None else upper
            if right-left<MIN_BIAS_WINDOW: continue
            events+=1
            middle=(left+right)/2
            score=row["leaf_count"]*(2*distance-1)
            rank=(-score,-(right-left),abs(middle),pixel,n)
            if best is None or rank<best[0]:
                best=(rank,dict(pixel=pixel,observation_index=n,context=row["context"],
                    payload_id=row["payload_id"],old_integer=k,target_integer=t,
                    original_leaf_count=row["leaf_count"],
                    guaranteed_integer_SSE_drop=2*distance-1,
                    bias_window=[left,right],bias_witness=middle,
                    proposal_priority=score))
    return (None if best is None else best[1]),dict(
        rows_scanned=VIDEO_LENGTH,scalar_observations=152,
        nonempty_bias_windows=windows,strict_event_windows=events,
        additional_model_calls=0,LP_calls=0,adaptive_lambda_trials=0,
        ranking="count_times_guaranteed_SSE_drop_then_window_then_bias_then_indices")

def build_lp(observations, seed_row, event):
    need(len(seed_row)==17 and all(math.isfinite(x) and abs(x)<=4 for x in seed_row),"17 original row words")
    need(event is not None and 0<=event["pixel"]<VIDEO_LENGTH,"one chosen integer event")
    A,b=[],[]
    def row(coeff, bound):
        need(len(coeff)==34 and all(math.isfinite(v) for v in coeff)
             and math.isfinite(bound),"finite proposal LP row")
        A.append(coeff);b.append(bound)
    for n,obs in enumerate(observations):
        pixel=event["pixel"];k,t=obs["decoded"][pixel],obs["target"][pixel]
        allowed=(k,k) if obs["early"] else pixel_range(k,t,n==event["observation_index"])
        lo,hi=preactivation_bounds(*allowed)
        features=obs["features"]
        base=math.fsum(a*v for a,v in zip(seed_row,features))
        if hi is not None: row(list(features)+[0.0]*17,hi-base)
        if lo is not None: row([-v for v in features]+[0.0]*17,base-lo)
    for i in range(17):
        plus=[0.0]*34;plus[i]=1;plus[17+i]=-1;row(plus,0.0)
        minus=[0.0]*34;minus[i]=-1;minus[17+i]=-1;row(minus,0.0)
    row([0.0]*17+[1.0]*17,float(RHO))
    return dict(schema="video-head-one-row-event-LP.v1",decision_variables=17,absolute_value_auxiliaries=17,
        A_ub=A,b_ub=b,objective=[0.0]*17+[1.0]*17,
        bounds=[[-4-x,4-x] for x in seed_row]+[[0.0,float(RHO)] for _ in range(17)],
        event=event,seed_row=list(seed_row),pixel_guard=PIXEL_GUARD,l1_cap=pair(RHO),
        method="highs-ds",LP_calls=1,continuous_LP_is_only_proposal=True,
        all_actual_F32_codec_original96_gates_required=True)

def row_slots(layout,pixel):
    blocks={x["name"]:x for x in layout["layout"]}
    w,b=blocks["head3_w"],blocks["head3_b"]
    need(w["shape"]==[VIDEO_LENGTH,16] and b["shape"]==[VIDEO_LENGTH]
         and w["offset"]==2472908 and b["offset"]==3259340
         and w["bytes"]==786432 and b["bytes"]==49152
         and type(pixel) is int and 0<=pixel<VIDEO_LENGTH,"original shared video head byte layout")
    # The original model stores byte offsets; convert once to F32 word indices.
    return [w["offset"]//4+16*pixel+i for i in range(16)]+[b["offset"]//4+pixel]

def write_one_row(seed_raw,origin_raw,layout,pixel,delta):
    need(type(seed_raw) is bytes and len(seed_raw)==3308492 and sha(seed_raw)==SEED,"whole original thetaF")
    need(type(origin_raw) is bytes and len(origin_raw)==len(seed_raw) and sha(origin_raw)==ORIGIN,"whole original theta0")
    need(len(delta)==17 and all(math.isfinite(x) for x in delta),"finite original LP17 direction")
    slots=row_slots(layout,pixel);out=bytearray(seed_raw);actual_l1=F(0);changed=[]
    for slot,step in zip(slots,delta):
        before=seed_raw[4*slot:4*slot+4];x=struct.unpack("<f",before)[0]
        if step==0: after=before
        else:
            proposal=float(x)+float(step)
            need(math.isfinite(proposal) and abs(proposal)<=4,"finite unprojected parameter proposal")
            after=struct.pack("<f",proposal)
        y=struct.unpack("<f",after)[0]
        need(math.isfinite(y) and abs(y)<=4,"actual rounded parameter box")
        actual_l1+=abs(F.from_float(y)-F.from_float(x))
        out[4*slot:4*slot+4]=after
        if after!=before: changed.append(slot)
    need(changed and len(changed)<=17 and actual_l1<=RHO,"nonzero actual F32 row inside original conservative L1 budget")
    result=bytes(out)
    intervals=sorted((4*i,4*i+4) for i in slots);at=0
    for a,b in intervals:
        need(result[at:a]==seed_raw[at:a],"every non-row parameter byte unchanged");at=b
    need(result[at:]==seed_raw[at:],"remaining parameter bytes unchanged")
    # Full exact original radius, independent of triangle proposal reasoning.
    total=0
    for (a,),(b,) in zip(struct.iter_unpack("<f",origin_raw),struct.iter_unpack("<f",result)):
        x,y=a.as_integer_ratio(),b.as_integer_ratio()
        # All F32 values are integers at2^-149.
        xa=x[0]*((1<<149)//x[1]);yb=y[0]*((1<<149)//y[1])
        total+=(yb-xa)**2
    squared=F(total,1<<298)
    need(squared<=F(1,64),"full exact original theta0 radius1/8")
    return result,dict(pixel=pixel,slots=slots,changed_slots=changed,
        changed_words=len(changed),actual_row_L1=pair(actual_l1),
        actual_original_L2_squared=pair(squared),original_radius_pass=True,
        outside17_words_byte_exact=True,adapter_flow_policy_text_unchanged=True,
        all_non_selected_modal_head_words_unchanged=True,box4=True)

def verify_video_probe(observations, candidate, event):
    pixel=event["pixel"]
    need(len(candidate)==len(observations)==152,"complete baseline/candidate video probe")
    failures=[];strict=[]
    for i,(old,new) in enumerate(zip(observations,candidate)):
        need(new["context"]==old["context"] and new["payload_id"]==old["payload_id"],"same actual video call")
        valid=bool(new["decoded_valid"]) and len(new["decoded"])==VIDEO_LENGTH
        if len(new["raw"])!=len(old["raw"]):
            failures.append(dict(index=i,reason="canonical_payload_length_changed"))
        if not valid:
            failures.append(dict(index=i,reason="invalid_decoder"));continue
        need(all(type(x) is int and 0<=x<=255 for x in new["decoded"]),"actual decoded byte range")
        if old["early"]:
            if new["raw"]!=old["raw"]: failures.append(dict(index=i,reason="early_payload_changed"))
        else:
            outside=all(a==b for j,(a,b) in enumerate(zip(old["decoded"],new["decoded"])) if j!=pixel)
            if not outside: failures.append(dict(index=i,reason="another_pixel_changed"))
            old_error=(old["decoded"][pixel]-old["target"][pixel])**2
            new_error=(new["decoded"][pixel]-old["target"][pixel])**2
            if new_error>old_error: failures.append(dict(index=i,reason="terminal_SSE_increased",before=old_error,after=new_error))
            if new_error<old_error: strict.append(dict(index=i,context=old["context"],payload_id=old["payload_id"],
                leaf_count=old["leaf_count"],SSE_drop=old_error-new_error))
    selected=[r for r in strict if r["index"]==event["observation_index"]]
    if not selected or selected[0]["SSE_drop"]<event["guaranteed_integer_SSE_drop"]:
        failures.append(dict(index=event["observation_index"],reason="frozen_selected_event_not_realized"))
    return dict(schema="video-head-one-row-actual-probe-guard.v1",passed=not failures,
        early_payload_calls=24,terminal_calls=128,failures=failures,strict_terminal_events=strict,
        old_policy_states_assumed_fixed_without_early_guard=False,
        actual_Q32_and_full96_evaluation_still_required=True)

EVENT_SCIPY_WRAPPERS = {
    "optimize/_linprog_highs.py": (17142,"e3dd49b7bf9809018a3346109d681d32961854a67cb4100f0c509d5fdfb5bc63"),
    "optimize/_highspy/_highs_wrapper.py": (11294,"c15a943a0985bf716d84b93719d0b2f572e698373655ab0258614b4b2ab67303")}

def verify_full_tree_records(before,after,observations,candidate_probe,pixel):
    """Verify exact state/law/early-public invariants on actual original full-tree outputs."""
    need(len(before)==len(after)==8,"all8 original full actual trees")
    by_call={(r["context"],r["payload_id"]):r for r in candidate_probe}
    strict=[];all_rewards=0
    for context,(old,new) in enumerate(zip(before,after)):
        need(old["schema"]==new["schema"]=="neural-media-actual-tree-text-initial-memory-v1","same original tree semantics")
        for key in ("encoder_memory","initial_public_sha256","root_legal_actions","requested_modalities",
                    "policy_nodes","first_branches","integer_total","failure_probability_count",
                    "decoder_route","all_canonical_paths_constructed"):
            need(old[key]==new[key],"actual fixed state/law/public identity:"+key)
        need(len(old["payloads"])==len(new["payloads"])==76 and len(old["leaves"])==len(new["leaves"])==73,"whole finite tree")
        for pid,(op,np) in enumerate(zip(old["payloads"],new["payloads"])):
            for key in ("mode","emission_public_state_f32_hex","model_head_argument_state_f32_hex",
                        "text_uses_encoder_memory"):
                need(op[key]==np[key],"every actual decoder state/route unchanged")
            if pid not in VIDEO_IDS or pid in EARLY:
                for key in ("mode","bytes","sha256","decoded_valid","structural_complete","feedback_f64_hex","quality"):
                    need(op[key]==np[key],"all early and non-video payloads unchanged")
            else:
                observed=by_call[(context,pid)]
                need(np["sha256"]==sha(observed["raw"]) and np["bytes"]==len(observed["raw"])
                     and np["decoded_valid"] and np["structural_complete"],"full generation equals independently probed terminal bytes")
                oq=F(*map(int,op["quality"]));nq=F(*map(int,np["quality"]))
                need(nq>=oq,"all actual terminal payload quality nondecreasing")
        for i,(ol,nl) in enumerate(zip(old["leaves"],new["leaves"])):
            for key in ("payload_ids","count","depth","path","structural_complete","terminal_status","fee"):
                need(ol[key]==nl[key],"unchanged full canonical leaf/fee/count")
            need(nl["reward_q32_raw"]>=ol["reward_q32_raw"],"actual per-leaf Q32 nondecreasing")
            all_rewards+=1
            if ol["count"]>0 and nl["reward_q32_raw"]>ol["reward_q32_raw"]:
                strict.append(dict(context=context,leaf=i,count=ol["count"],
                    original_q32=ol["reward_q32_raw"],candidate_q32=nl["reward_q32_raw"]))
    need(strict,"one actual positive-probability leaf has strictly larger Q32")
    return dict(schema="video-head-one-row-full-generation-guard.v1",passed=True,
        all8_original_full_trees=True,all584_leaf_Q32_checked=all_rewards==584,
        all96_original_quality_gates_still_required=True,
        all_early_public_payloads_and_policy_nodes_exact=True,
        complete_conditional_laws_and_public_partition_fixed=True,
        strict_positive_probability_Q32_leaves=strict,
        continuous_chart_success_substituted_for_actual_integer_guards=False)

def _solve_child():
    import os, resource, signal, sys, time, traceback
    from pathlib import Path
    root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-event-one-row-v1")
    output=root/"actual_one"/"lp_child"
    started=time.monotonic();outcome={"schema":"video-head-one-row-event-LP-result.v1","status":"failed","LP_calls":0}
    def fail(_s,_f): raise RuntimeError("fixed one-LP boundary")
    def read(path,size,digest):
        path=Path(path);need(path.resolve()==path and path.is_absolute(),"canonical child input")
        import stat
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            st=os.fstat(f.fileno());need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==size<=1048576,"bounded child pin")
            data=f.read(size+1)
            end=os.fstat(f.fileno())
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
             (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns,end.st_ctime_ns) and
             len(data)==size and sha(data)==digest,"stable child input")
        return data
    need(len(sys.argv)==4 and sys.argv[1]=="--solve","one fixed child interface")
    input_path=Path(sys.argv[2])
    need(input_path==root/"actual_one"/"lp_request"/"INPUT.json" and len(sys.argv[3])==64,"fixed child request")
    output.mkdir(exist_ok=False)
    signal.signal(signal.SIGALRM,fail);signal.signal(signal.SIGXCPU,fail)
    signal.setitimer(signal.ITIMER_REAL,50)
    resource.setrlimit(resource.RLIMIT_CPU,(40,41));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    try:
        need(input_path.stat().st_size<=262144,"finite LP request")
        raw=read(input_path,input_path.stat().st_size,sys.argv[3]);cfg=json.loads(raw)
        need(cfg["schema"]=="video-head-one-row-event-child-input.v1","child schema")
        need(str(Path(__file__).resolve())==cfg["core"]["path"],"actual frozen core")
        read(cfg["core"]["path"],cfg["core"]["bytes"],cfg["core"]["sha256"])
        tmp=root/"tmp";need(os.environ.get("TMPDIR")==str(tmp) and tmp.resolve()==tmp,"private child TMP")
        import stat,tempfile
        st=tmp.stat();need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode)==0o700 and st.st_uid==os.geteuid(),"owned child TMP")
        tempfile.tempdir=None;need(Path(tempfile.gettempdir())==tmp,"tempfile actual task TMP")
        entries=[r[3:] for r in Path("/proc/self/cgroup").read_text().splitlines() if r.startswith("0::")]
        need(len(entries)==1,"one native child cgroup")
        group=Path("/sys/fs/cgroup")/entries[0].lstrip("/")
        need(str(group)==cfg["parent_cgroup"] and
             {k:(group/k).read_text().strip() for k in ("cpu.max","memory.max","memory.swap.max")}==
             {"cpu.max":"100000 100000","memory.max":"2147483648","memory.swap.max":"0"},"same bounded whole parent unit")
        need(os.sched_getaffinity(0)=={5} and os.getpriority(os.PRIO_PROCESS,0)==15,"same CPU5/nice15")
        need(all(os.environ.get(k)=="1" for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS")),"single thread child")
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        need(sys.version_info[:3]==(3,12,3) and sys.byteorder=="little"
             and np.__version__=="1.26.4" and scipy.__version__=="1.17.0" and "torch" not in sys.modules,"fixed isolated numerical build")
        wrappers=[]
        for relative,(size,digest) in EVENT_SCIPY_WRAPPERS.items():
            path=Path(scipy.__file__).resolve().parent/relative
            read(path,size,digest);wrappers.append(dict(path=str(path),bytes=size,sha256=digest))
        data=cfg["problem"];A,b,c,limits=data["A_ub"],data["b_ub"],data["objective"],data["bounds"]
        need(data["schema"]=="video-head-one-row-event-LP.v1" and len(A)==len(b)<=339 and len(c)==len(limits)==34,"closed finite LP shape")
        need(all(len(row)==34 and all(type(v) in (int,float) and math.isfinite(v) for v in row) for row in A)
             and all(math.isfinite(v) for v in b+c) and all(len(v)==2 and all(math.isfinite(x) for x in v) for v in limits),"finite numeric LP")
        outcome["LP_calls"]=1
        solved=linprog(c,A_ub=A,b_ub=b,bounds=limits,method="highs-ds",
            options={"presolve":True,"time_limit":30.0,"maxiter":10000,
                     "primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
        available=bool(solved.success and solved.x is not None and len(solved.x)==34
                       and np.isfinite(solved.x).all())
        outcome.update(status="complete",numerical_status=int(solved.status),
            numerical_message=str(solved.message),candidate_available=available,
            delta=[float(v) for v in solved.x[:17]] if available else None,
            full_solver_vector=[float(v) for v in solved.x] if available else None,
            numerical_fun=float(solved.fun) if available else None,
            iterations=int(solved.nit),wrappers=wrappers,
            numerical_optimality_is_not_actual_codec_feasibility=True,
            candidate_actual_full96_and_Q32_still_required=True,automatic_retry=False)
    except BaseException as error:
        outcome.update(error=repr(error),traceback=traceback.format_exc(limit=8))
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        outcome["wall_seconds"]=time.monotonic()-started
        outcome["process_CPU_seconds"]=time.process_time()
        data=canonical(outcome)
        need(len(data)<=262144,"bounded original child result")
        with (output/"RESULT.json").open("xb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        print(json.dumps({"status":outcome["status"],"result_bytes":len(data),"result_sha256":sha(data)},sort_keys=True),flush=True)
    return 0 if outcome["status"]=="complete" else 1

if __name__=="__main__":
    raise SystemExit(_solve_child())
