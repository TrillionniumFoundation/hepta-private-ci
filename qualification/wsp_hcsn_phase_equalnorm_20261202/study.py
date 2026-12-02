"""Frozen equal-stored-radius head optimization; actual native output is decisive."""
import ctypes
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import struct
import subprocess
import sys
import time
import traceback

IW, IC = time.perf_counter(), time.process_time()
import numpy as np
IMPORT_WALL, IMPORT_CPU = time.perf_counter()-IW, time.process_time()-IC
CREATED=False
LEDGER={}
PREFIX=8704
HEAD=2174
ARMS=("DIRECT_TRUST","PGD64","PGD_LIMIT")
ORIGINAL_SHA="2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
ADAM_SHA="388f3738bd95abc872aa5139179c5c9c2148eb6ced828541c7a40579b779aead"
BINARY_SHA="63cca30a017bd64e5964a1f4b514c2a919a9e9c5846fc6e834959d3b9ce11f96"

def sha(x):
    return hashlib.sha256(x).hexdigest()

def cpu():
    a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime

def save(p,x):
    raw=(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with p.open("xb") as f:
        f.write(raw)
    return sha(raw)

def fsq(x):
    return sum((Fraction.from_float(float(v))**2 for v in np.asarray(x).reshape(-1)),Fraction(0))

def fdiff_sq(a,b):
    assert np.shape(a)==np.shape(b)
    return sum(((Fraction.from_float(float(u))-Fraction.from_float(float(v)))**2
                for u,v in zip(np.asarray(a).reshape(-1),np.asarray(b).reshape(-1))),Fraction(0))

def fadd_error_sq(stored,original,change):
    assert np.shape(stored)==np.shape(original)==np.shape(change)
    return sum(((Fraction.from_float(float(a))-Fraction.from_float(float(b))-Fraction.from_float(float(c)))**2
                for a,b,c in zip(np.asarray(stored).reshape(-1),np.asarray(original).reshape(-1),np.asarray(change).reshape(-1))),Fraction(0))

def fraction_json(x):
    return {"numerator":str(x.numerator),"denominator":str(x.denominator),"float":float(x)}

def lower_sqrt(x):
    v=math.sqrt(float(x))
    assert math.isfinite(v) and v>=0
    for _ in range(8):
        if Fraction.from_float(v)**2<=x:
            return v
        v=math.nextafter(v,0.0)
    raise ArithmeticError("lower sqrt enclosure failed")

def upper_sqrt(x):
    v=math.sqrt(float(x))
    assert math.isfinite(v) and v>=0
    for _ in range(8):
        if Fraction.from_float(v)**2>=x:
            return v
        v=math.nextafter(v,math.inf)
    raise ArithmeticError("upper sqrt enclosure failed")

def score_frame(raw,n):
    dt=np.dtype([("class","u1"),("events","<u2"),("logits","<f4",(10,))])
    assert raw[:8]==b"PENLOG01" and len(raw)==12+43*n
    assert struct.unpack("<I",raw[8:12])[0]==n
    a=np.frombuffer(raw,dtype=dt,offset=12).copy()
    assert np.isfinite(a["logits"]).all()
    assert np.array_equal(a["class"],a["logits"].argmax(axis=1))
    return a

def theta_from_raw(raw):
    z=np.frombuffer(raw[PREFIX:],dtype="<f4").astype("f8")
    assert z.size==490
    return np.vstack([z[:480].reshape(10,48).T,z[480:]])

def head_from_theta(theta):
    return np.concatenate([theta[:48].T.reshape(-1),theta[48]]).astype("<f4")

def loss(logits,y):
    x=logits.astype("f8")
    m=x.max(axis=1)
    r=m+np.log(np.exp(x-m[:,None]).sum(axis=1))-x[np.arange(len(y)),y]
    assert np.isfinite(r).all()
    return r

def main(root):
    global CREATED,LEDGER
    begin_cpu,begin_wall=cpu(),time.perf_counter()
    root=root.resolve()
    source=Path(__file__).resolve().parent
    out=root/"equalnorm_execution_v1"
    out.mkdir(exist_ok=False)
    CREATED=True
    LEDGER={"start_cpu":begin_cpu,"start_wall":begin_wall,"phase":"setup",
            "requested_full_encoder_rows":0,"completed_full_encoder_rows":0,
            "native_costs":{},"direct_linear_solves":0,"direct_qr_solves":0,
            "head_gradient_steps":0,"cached_full_train_head_evaluations":0}
    def note(stage,detail):
        LEDGER["phase"]=stage
        x={"stage":stage,"cpu":cpu()-begin_cpu,"wall":time.perf_counter()-begin_wall,"detail":detail}
        with (out/"PROGRESS.jsonl").open("a") as f:
            f.write(json.dumps(x,allow_nan=False)+"\n")
        print(json.dumps(x,allow_nan=False),flush=True)
    def budget():
        assert cpu()-begin_cpu<=60,"scientific CPU cap"
        assert time.perf_counter()-begin_wall<=180,"scientific wall cap"
        assert shutil.disk_usage(root).free>=1073741824,"disk reserve"
    freeze=json.loads((root/"EQUALNORM_SOURCE_FREEZE.json").read_text())
    for name,pin in freeze["files"].items():
        assert sha((source/name).read_bytes())==pin,name
    pins=json.loads((source/"PARENT_INPUT_MANIFEST.json").read_text())
    for name,item in pins["files"].items():
        raw=(root/name).read_bytes()
        assert len(raw)==item["bytes"] and sha(raw)==item["sha256"],name
    assert np.__version__=="2.1.3"
    thread_env={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}
    assert all(v=="1" for v in thread_env.values())
    fegetround=ctypes.CDLL(None).fegetround
    fegetround.restype=ctypes.c_int
    assert fegetround()==0
    from threadpoolctl import threadpool_info
    blas=threadpool_info()
    assert all(x["num_threads"]==1 for x in blas)
    build=json.loads((root/"BUILD_RECEIPT.json").read_text())
    binary=Path(build["instrumented"]["binary"])
    assert sha(binary.read_bytes())==BINARY_SHA
    parent=root/"execution_v1"
    old=(parent/"KEEP.bin").read_bytes()
    adam=(parent/"HEAD_ADAM64.bin").read_bytes()
    assert len(old)==len(adam)==10664 and old[:8]==b"HCSNPD01"
    assert sha(old)==ORIGINAL_SHA and sha(adam)==ADAM_SHA
    assert old[:PREFIX]==adam[:PREFIX]
    theta0=theta_from_raw(old)
    theta_adam=theta_from_raw(adam)
    radius2=fdiff_sq(theta_adam,theta0)
    assert radius2>0
    rho_lower,rho_upper=lower_sqrt(radius2),upper_sqrt(radius2)
    # Outward magnitude enclosure uses exact fractions to handle near-binade boundaries.
    magnitude=np.empty_like(theta0)
    ulps=np.empty_like(theta0)
    for idx in np.ndindex(theta0.shape):
        exact=abs(Fraction.from_float(float(theta0[idx])))+Fraction.from_float(rho_upper)
        m=np.float32(float(exact))
        for _ in range(8):
            if math.isfinite(float(m)) and Fraction.from_float(float(m))>=exact:
                break
            m=np.nextafter(m,np.float32(np.inf),dtype=np.float32)
        else:
            raise ArithmeticError("magnitude enclosure failed")
        assert np.isfinite(m) and Fraction.from_float(float(m))>=exact
        step=float(np.spacing(m))
        assert step>0 and math.isfinite(step)
        magnitude[idx]=float(m)
        ulps[idx]=step
    error2=fsq(ulps)
    error_upper=upper_sqrt(error2)
    inner=math.nextafter(rho_lower-error_upper,0.0)
    assert inner>0 and Fraction.from_float(inner)+Fraction.from_float(error_upper)<=Fraction.from_float(rho_lower)
    inner2=Fraction.from_float(inner)**2
    reserve={"outer_radius_squared_exact":fraction_json(radius2),
             "rho_lower":rho_lower,"rho_upper":rho_upper,
             "rounding_error_squared_exact":fraction_json(error2),
             "rounding_error_upper":error_upper,"inner_radius":inner,
             "inner_radius_squared_exact":fraction_json(inner2)}
    np.savez(out/"rounding_reserve.npz",theta0=theta0,magnitude_upper=magnitude,ulp_bound=ulps)
    save(out/"RADIUS.json",reserve)
    hraw=(parent/"train_features.stdout").read_bytes()
    hdt=np.dtype([("events","<u2"),("h","<f4",(48,))])
    assert hraw[:8]==b"PENFEA01" and len(hraw)==12+7494*194
    assert struct.unpack("<I",hraw[8:12])[0]==7494
    h=np.frombuffer(hraw,dtype=hdt,offset=12)["h"].astype("f8")
    assert h.shape==(7494,48) and np.isfinite(h).all()
    y=np.load(parent/"train_labels.npy",allow_pickle=False)
    assert y.shape==(7494,) and np.all((0<=y)&(y<10))
    with np.load(parent/"ridge_calculation.npz",allow_pickle=False) as z:
        sd=z["sd"].copy()
    assert sd.shape==(48,) and np.isfinite(sd).all() and (sd>=1e-5).all()
    assert np.array_equal(sd,np.maximum(h.std(axis=0,ddof=0,dtype=np.float64),1e-5))
    x=np.column_stack([h,np.ones(7494,dtype="f8")])
    t=5*np.eye(10,dtype="f8")[y]
    d=np.concatenate([sd*sd,np.zeros(1)])
    train_frame=(parent/"train_coordinates.frame").read_bytes()
    test_frame=(parent/"test_coordinates.frame").read_bytes()
    setup_cpu,setup_wall=cpu()-begin_cpu,time.perf_counter()-begin_wall
    note("setup_complete",reserve)
    stage_cpu,stage_wall=cpu(),time.perf_counter()
    residual=x@theta0-t
    LEDGER["cached_full_train_head_evaluations"]+=1
    gram=x.T@x+np.diag(d)
    gram=(gram+gram.T)*0.5
    g=x.T@residual+d[:,None]*theta0
    f0=float(np.square(residual).sum()+np.sum(d[:,None]*theta0*theta0))
    assert np.isfinite(gram).all() and np.isfinite(g).all() and math.isfinite(f0)
    chol=np.linalg.cholesky(gram)
    eigenvalues=np.linalg.eigvalsh(gram)
    assert np.isfinite(chol).all() and np.isfinite(eigenvalues).all() and eigenvalues[0]>0
    chol_residual=float(np.linalg.norm(chol@chol.T-gram))/max(1.0,float(np.linalg.norm(gram)))
    assert chol_residual<=1e-10
    gram_diagnostics={"numerical_cholesky_passed":True,"cholesky_relative_residual":chol_residual,
                      "numerical_eigen_min":float(eigenvalues[0]),"numerical_eigen_max":float(eigenvalues[-1]),
                      "numerical_condition":float(eigenvalues[-1]/eigenvalues[0]),
                      "certified_interval_spd":False}
    def quadratic(delta):
        return f0+float(2*np.sum(g*delta)+np.sum(delta*(gram@delta)))
    stat_cpu,stat_wall=cpu()-stage_cpu,time.perf_counter()-stage_wall
    np.savez(out/"sufficient_statistics.npz",gram=gram,g=g,d=d,f0=np.asarray(f0),theta0=theta0)
    note("statistics",{"cpu_seconds":stat_cpu,"wall_seconds":stat_wall,"f0":f0})
    budget()
    # One shared-multiplier convex trust-region solve.
    stage_cpu,stage_wall=cpu(),time.perf_counter()
    eye=np.eye(49,dtype="f8")
    solve_trace=[]
    def solve(mu):
        assert cpu()-stage_cpu<=15, 'direct solve CPU cap'
        budget()
        value=np.linalg.solve(gram+mu*eye,-g)
        LEDGER["direct_linear_solves"]+=1
        assert np.isfinite(value).all()
        n=float(np.linalg.norm(value))
        solve_trace.append({"mu":float(mu),"norm":n})
        return value,n
    unconstrained,unorm=solve(0.0)
    doubled=0
    bisected=0
    if unorm<=inner*(1-2.0**-40):
        mu=0.0
        direct=unconstrained
    else:
        lo=0.0
        hi=max(1.0,float(np.linalg.norm(g))/inner)
        high,hn=solve(hi)
        while hn>inner:
            doubled+=1
            assert doubled<=64
            hi*=2
            assert math.isfinite(hi)
            high,hn=solve(hi)
        for _ in range(64):
            mid=lo+(hi-lo)*0.5
            if mid==lo or mid==hi:
                break
            val,vn=solve(mid)
            bisected+=1
            if vn>inner:
                lo=mid
            else:
                hi=mid
        mu=hi*(1+2.0**-40)
        direct,dnorm=solve(mu)
    assert fsq(direct)<=inner2
    station=gram@direct+g+mu*direct
    denom=max(1.0,float(np.linalg.norm(g)),float(np.linalg.norm(gram@direct)),mu*float(np.linalg.norm(direct)))
    station_rel=float(np.linalg.norm(station))/denom
    assert station_rel<=1e-9
    aug=np.vstack([x,np.diag(np.sqrt(d)),math.sqrt(mu)*eye])
    rhs=np.vstack([-residual,-np.sqrt(d)[:,None]*theta0,np.zeros((49,10))])
    q,r=np.linalg.qr(aug,mode="reduced")
    independent=np.linalg.solve(r,q.T@rhs)
    LEDGER["direct_qr_solves"]+=1
    qr_rel=float(np.linalg.norm(independent-direct))/max(1.0,float(np.linalg.norm(direct)))
    assert qr_rel<=1e-8
    assert cpu()-stage_cpu<=15, "direct solve and QR CPU cap"
    direct_stats={"mu":mu,"doublings":doubled,"bisections":bisected,
                  "linear_system_solves":LEDGER["direct_linear_solves"],
                  "independent_augmented_qr_solves":1,
                  "stationarity_relative":station_rel,"qr_delta_difference_relative":qr_rel,
                  "continuous_quadratic":quadratic(direct),
                  "continuous_delta_squared_exact":fraction_json(fsq(direct)),
                  "cpu_seconds":cpu()-stage_cpu,"wall_seconds":time.perf_counter()-stage_wall,
                  "neural_gradient_steps":0}
    np.savez(out/"direct_calculation.npz",delta=direct,delta_qr=independent,mu=np.asarray(mu))
    save(out/"direct_scalar_trace.json",solve_trace)
    note("direct_complete",direct_stats)
    budget()
    # Identical quadratic and ball, first64 steps then a bounded continuation.
    stage_cpu,stage_wall=cpu(),time.perf_counter()
    lhat=float(np.abs(gram).sum(axis=1).max())
    lipschitz=math.nextafter(lhat*(1+2.0**-40),math.inf)
    assert lipschitz>0 and math.isfinite(lipschitz)
    assert all(sum((abs(Fraction.from_float(float(v))) for v in row),Fraction(0))<=Fraction.from_float(lipschitz) for row in gram)
    slack=1-2.0**-40
    delta=np.zeros_like(theta0)
    pgd64=None
    pgd_trace=[]
    stop_reason="ITERATION_CAP"
    grad64_cpu=grad64_wall=None
    for step in range(1,4097):
        derivative_half=gram@delta+g
        v=delta-derivative_half/lipschitz
        vn=float(np.linalg.norm(v))
        delta=v if vn<=inner*slack else v*(inner*slack/vn)
        assert np.isfinite(delta).all()
        derivative_half=gram@delta+g
        obj=quadratic(delta)
        gap=float(2*np.sum(derivative_half*delta)+2*inner*np.linalg.norm(derivative_half))
        scale=max(1.0,2*inner*float(np.linalg.norm(derivative_half)))
        assert gap>=-1e-9*scale,"invalid negative numerical gap"
        threshold=1e-8*max(1.0,f0-obj)
        pgd_trace.append({"step":step,"quadratic":obj,"numerical_fw_gap":gap,"gap_threshold":threshold})
        LEDGER["head_gradient_steps"]=step
        if step==64:
            pgd64=delta.copy()
            grad64_cpu,grad64_wall=cpu()-stage_cpu,time.perf_counter()-stage_wall
        if step>=64 and max(gap,0.0)<=threshold:
            stop_reason="NUMERICAL_GAP_REACHED"
            break
        if cpu()-stage_cpu>=15:
            stop_reason="CPU_CAP"
            break
        if step%64==0:
            budget()
    assert pgd64 is not None,"CPU cap before64 steps"
    pgd_limit=delta.copy()
    assert fsq(pgd64)<=inner2 and fsq(pgd_limit)<=inner2
    pgd_stats={"steps_total":LEDGER["head_gradient_steps"],"stop_reason":stop_reason,
               "numerical_gap_is_floating_certificate":False,"lipschitz_row_sum_bound":lipschitz,
               "pgd64_cpu_seconds":grad64_cpu,"pgd64_wall_seconds":grad64_wall,
               "all_steps_cpu_seconds":cpu()-stage_cpu,"all_steps_wall_seconds":time.perf_counter()-stage_wall,
               "final":pgd_trace[-1],"step64":pgd_trace[63]}
    np.savez(out/"pgd_calculation.npz",step64=pgd64,final=pgd_limit)
    save(out/"pgd_trajectory.json",pgd_trace)
    note("gradient_controls_complete",pgd_stats)
    budget()
    # Materialize every preregistered endpoint, then freeze before any test label parse.
    stage_cpu,stage_wall=cpu(),time.perf_counter()
    patches={}
    candidates={}
    for arm,change in zip(ARMS,[direct,pgd64,pgd_limit]):
        assert fsq(change)<=inner2
        raw_head=head_from_theta(theta0+change)
        assert np.isfinite(raw_head).all()
        candidate=old[:PREFIX]+raw_head.tobytes()
        stored_theta=theta_from_raw(candidate)
        stored_norm2=fdiff_sq(stored_theta,theta0)
        assert stored_norm2<=radius2,"stored-word outer-radius gate"
        exact_error=fadd_error_sq(stored_theta,theta0,change)
        assert exact_error<=error2
        original_bits=np.frombuffer(old[PREFIX:],dtype="<u4")
        new_bits=raw_head.view("<u4")
        changes=[{"word_index":HEAD+i,"old_bits":f"{int(original_bits[i]):08x}","new_bits":f"{int(new_bits[i]):08x}"}
                 for i in range(490) if original_bits[i]!=new_bits[i]]
        applied=bytearray(old)
        for c in changes:
            at=8+4*c["word_index"]
            assert applied[at:at+4]==struct.pack("<I",int(c["old_bits"],16))
            applied[at:at+4]=struct.pack("<I",int(c["new_bits"],16))
        assert bytes(applied)==candidate
        inverse=bytearray(candidate)
        for c in reversed(changes):
            at=8+4*c["word_index"]
            assert inverse[at:at+4]==struct.pack("<I",int(c["new_bits"],16))
            inverse[at:at+4]=struct.pack("<I",int(c["old_bits"],16))
        assert bytes(inverse)==old
        path=out/(arm+".bin")
        path.write_bytes(candidate)
        (out/(arm+".inverse.bin")).write_bytes(inverse)
        ph=save(out/(arm+".patch.json"),{"original_sha256":ORIGINAL_SHA,"candidate_sha256":sha(candidate),"changes":changes})
        cached=x@stored_theta
        LEDGER["cached_full_train_head_evaluations"]+=1
        cached_objective=float(np.square(cached-t).sum()+np.sum(d[:,None]*stored_theta*stored_theta))
        patches[arm]={"candidate_sha256":sha(candidate),"patch_sha256":ph,"changed_words":len(changes),
                      "exact_stored_delta_squared":fraction_json(stored_norm2),
                      "exact_total_rounding_error_squared":fraction_json(exact_error),
                      "stored_delta_l2":math.sqrt(float(stored_norm2)),
                      "outer_cap_passed":True,"prefix_unchanged":True,"complete_inverse_equal":True,
                      "continuous_quadratic":quadratic(change),"stored_f64_rowwise_objective":cached_objective,
                      "cached_f64_train_nll":float(loss(cached,y).mean())}
        candidates[arm]=path
    seal=save(out/"CANDIDATES_SEALED.json",{"source_commit":freeze["commit"],"all_arms":patches,
             "radius":reserve,"test_labels_parsed_this_run":False,"test_split_previously_disclosed":True})
    patch_cpu,patch_wall=cpu()-stage_cpu,time.perf_counter()-stage_wall
    note("all_candidates_sealed",{"sha256":seal,"patches":patches})
    # Actual full-body Rust evaluation with persistent failure output.
    def native(name,path,frame,n):
        budget()
        a,b=cpu(),time.perf_counter()
        LEDGER["requested_full_encoder_rows"]+=n
        note(name+"_requested",{"rows":n,"model_sha256":sha(path.read_bytes())})
        proc,problem=None,None
        try:
            proc=subprocess.run([str(binary),str(path),sha(path.read_bytes())],input=frame,capture_output=True,timeout=30)
        except BaseException as e:
            problem=e
        finally:
            sout=proc.stdout if proc is not None else (getattr(problem,"stdout",None) or b"")
            serr=proc.stderr if proc is not None else (getattr(problem,"stderr",None) or b"")
            (out/(name+".stdout")).write_bytes(sout)
            (out/(name+".stderr")).write_bytes(serr)
            rec={"cpu_seconds":cpu()-a,"wall_seconds":time.perf_counter()-b,"requested_rows":n,
                 "completed_rows":0,"returncode":proc.returncode if proc is not None else None,
                 "timed_out":isinstance(problem,subprocess.TimeoutExpired),
                 "error":repr(problem) if problem is not None else None,
                 "stdout_bytes":len(sout),"stderr_bytes":len(serr)}
            LEDGER["native_costs"][name]=rec
        if problem is not None:
            note(name,rec)
            raise problem
        if proc.returncode:
            note(name,rec)
            raise RuntimeError(name+" native failed")
        parsed=score_frame(sout,n)
        rec["completed_rows"]=n
        LEDGER["completed_full_encoder_rows"]+=n
        note(name,rec)
        return parsed
    old_train=score_frame((root/"temperature_execution_v1/KEEP_parent_train.stdout").read_bytes(),7494)
    old_test=score_frame((parent/"KEEP_test.stdout").read_bytes(),3498)
    adam_train=score_frame((root/"temperature_execution_v1/HEAD_ADAM64_parent_train.stdout").read_bytes(),7494)
    adam_test=score_frame((parent/"HEAD_ADAM64_test.stdout").read_bytes(),3498)
    preds={}
    for arm in ARMS:
        tr=native(arm+"_train",candidates[arm],train_frame,7494)
        te=native(arm+"_test",candidates[arm],test_frame,3498)
        assert np.array_equal(tr["events"],old_train["events"])
        assert np.array_equal(te["events"],old_test["events"])
        preds[arm]=(tr,te)
    ty=np.load(parent/"test_labels.npy",allow_pickle=False)
    assert ty.shape==(3498,) and np.all((0<=ty)&(ty<10))
    def metrics(tr,te):
        return {"train_correct":int(np.count_nonzero(tr["class"]==y)),
                "test_correct":int(np.count_nonzero(te["class"]==ty)),
                "train_rows":7494,"test_rows":3498,
                "train_nll":float(loss(tr["logits"],y).mean()),
                "test_nll":float(loss(te["logits"],ty).mean()),
                "test_fixes_vs_KEEP":int(np.count_nonzero((old_test["class"]!=ty)&(te["class"]==ty))),
                "test_breaks_vs_KEEP":int(np.count_nonzero((old_test["class"]==ty)&(te["class"]!=ty))),
                "test_class_changes_vs_KEEP":int(np.count_nonzero(te["class"]!=old_test["class"]))}
    measurements={"KEEP":metrics(old_train,old_test),"ADAM64":metrics(adam_train,adam_test)}
    for arm,(tr,te) in preds.items():
        measurements[arm]=metrics(tr,te)
        np.save(out/(arm+".test_nll_rows.npy"),loss(te["logits"],ty),allow_pickle=False)
    assert (parent/"KEEP.bin").read_bytes()==old and (parent/"HEAD_ADAM64.bin").read_bytes()==adam
    assert LEDGER["requested_full_encoder_rows"]==LEDGER["completed_full_encoder_rows"]==32976
    budget()
    result={"schema":"hepta.hcsn.equal-radius-head.result.v1","status":"ALL_FROZEN_ARMS_COMPLETE",
            "source_commit":freeze["commit"],"radius":reserve,"gram_diagnostics":gram_diagnostics,"direct":direct_stats,"pgd":pgd_stats,
            "patches":patches,"metrics":measurements,"candidate_seal_sha256":seal,
            "cost":{"import_cpu_seconds":IMPORT_CPU,"import_wall_seconds":IMPORT_WALL,
                    "setup_cpu_seconds":setup_cpu,"setup_wall_seconds":setup_wall,
                    "shared_statistics_cpu_seconds":stat_cpu,"shared_statistics_wall_seconds":stat_wall,
                    "patch_cpu_seconds":patch_cpu,"patch_wall_seconds":patch_wall,
                    "total_setup_and_scientific_cpu_seconds":cpu()-begin_cpu,
                    "total_setup_and_scientific_wall_seconds":time.perf_counter()-begin_wall,
                    "completed_full_encoder_rows":LEDGER["completed_full_encoder_rows"],
                    "requested_full_encoder_rows":LEDGER["requested_full_encoder_rows"],
                    "cached_full_train_head_evaluations":LEDGER["cached_full_train_head_evaluations"],
                    "cached_head_rows":7494*LEDGER["cached_full_train_head_evaluations"],
                    "head_gradient_steps_total":LEDGER["head_gradient_steps"],
                    "direct_linear_system_solves":LEDGER["direct_linear_solves"],
                    "direct_qr_solves":LEDGER["direct_qr_solves"],"new_body_training_steps":0,
                    "new_independent_rows":0},
            "native_costs":LEDGER["native_costs"],
            "runtime":{"numpy":np.__version__,"python":sys.version,"rounding_mode":fegetround(),
                       "blas":blas,"thread_environment":thread_env,"binary_sha256":BINARY_SHA},
            "same_new_arm_quadratic_and_inner_ball":True,"original_adam_objective_matched":False,
            "independent_holdout":False,"production_eligible":False,"all_inverse_bytes_equal":True,
            "parent_artifacts_unchanged":True}
    rh=save(out/"RESULT.json",result)
    note("complete",{"result_sha256":rh,"metrics":measurements})

if __name__=="__main__":
    try:
        main(Path(sys.argv[1]))
    except BaseException as error:
        if CREATED:
            save(Path(sys.argv[1])/"equalnorm_execution_v1/FAILURE.json",
                 {"status":"FAILED_KEEP","error":repr(error),"traceback":traceback.format_exc(),
                  "ledger":LEDGER,"elapsed_cpu_seconds":cpu()-LEDGER["start_cpu"],
                  "elapsed_wall_seconds":time.perf_counter()-LEDGER["start_wall"]})
        raise
