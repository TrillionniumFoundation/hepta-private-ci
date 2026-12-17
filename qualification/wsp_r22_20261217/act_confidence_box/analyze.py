"""Exact real-operator ACT confidence-box enclosure and separate cache scale diagnostics.

Only an immutable previously captured NPZ is read. No Torch, encoder, optimizer,
label, dataset, network library, or checkpoint writer is imported.
"""
from __future__ import annotations
from fractions import Fraction as F
from math import isqrt
from pathlib import Path
import hashlib, io, json, os, resource, stat, sys, time, traceback
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  PYTHONDONTWRITEBYTECODE="1")
sys.dont_write_bytecode=True
START=time.monotonic()
PIN_PROTOCOL="6221bb60ab6ef1e618650127602f452120c8114b09f4ae3818705018acff7ef5"
OUT=None
REPORT={"schema":"wsp.r22.act.full-confidence-exact-box-result.v1",
        "status":"STARTED","model_forward_count":0,"optimizer_steps":0,
        "labels_read":False,"candidate_written":False,"production_write":False,
        "physical_FP32_certificate":False,"quality_or_NDU_claim":False}
def sha(b): return hashlib.sha256(b).hexdigest()
def read_pinned(path, maximum, expected):
    p=Path(path)
    if not p.is_absolute() or p.resolve()!=p: raise RuntimeError("PATH_IDENTITY")
    fd=os.open(p, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
    try:
        b=os.fstat(fd)
        if not stat.S_ISREG(b.st_mode) or b.st_size>maximum: raise RuntimeError("TYPE_SIZE")
        raw=b""
        while True:
            chunk=os.read(fd, 1048576)
            if not chunk: break
            raw+=chunk
        a=os.fstat(fd)
        ident=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if ident(a)!=ident(b) or sha(raw)!=expected: raise RuntimeError("PIN_CHANGED")
        return raw
    finally: os.close(fd)
def write_new(name,raw):
    if OUT is None or Path(name).name!=name: raise RuntimeError("OUTPUT_SCOPE")
    fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600)
    try:
        view=memoryview(raw)
        while view: view=view[os.write(fd,view):]
        os.fsync(fd)
    finally: os.close(fd)
def f32i(word):
    w=int(word); e=(w>>23)&255; f=w&0x7fffff
    if e==255: raise RuntimeError("NONFINITE_WORD")
    v=f if e==0 else ((1<<23)|f)<<(e-1)
    return -v if w>>31 else v
def ints(a):
    return [f32i(w) for w in a.astype("<f4",copy=False).reshape(-1).view("<u4")]
def rational(x):
    x=F(x)
    return {"numerator":str(x.numerator),"denominator":str(x.denominator),
            "display_float64":float(x)}
def sqrt_up(x,bits=80):
    x=F(x)
    if x<0: raise RuntimeError("NEGATIVE_SQRT")
    n=x.numerator<<(2*bits); d=x.denominator
    a=isqrt(n//d)
    if a*a*d<n: a+=1
    if a*a*d<n or (a and (a-1)*(a-1)*d>=n):
        raise RuntimeError("SQRT_DIRECTION")
    return F(a,1<<bits)
def extrema_scaled(values,np):
    a=np.asarray(values,dtype=np.float64)
    return {"min":float(a.min()),"max":float(a.max()),
            "l2":float(np.linalg.norm(a)),"max_abs":float(np.max(np.abs(a)))}
def main():
    global OUT
    bundle=json.loads(sys.stdin.read())
    pt=bundle["protocol_text"].encode()
    if sha(pt)!=PIN_PROTOCOL: raise RuntimeError("LOCK_CHANGED")
    protocol=json.loads(pt)
    source=sys.orig_argv[sys.orig_argv.index("-c")+1].encode()
    if sha(source)!=bundle["source_sha256"]: raise RuntimeError("CODE_CHANGED")
    nr=bundle["norm_reference_text"].encode()
    if sha(nr)!=protocol["inputs"]["norm_reference_sha256"]: raise RuntimeError("NORM_REFERENCE")
    norm=json.loads(nr)
    out=Path(bundle["output"])
    if not out.is_absolute() or out.parent.resolve()!=out.parent: raise RuntimeError("OUTPUT_PARENT")
    out.mkdir(mode=0o700,exist_ok=False);OUT=out
    write_new("LOCK.json",pt);write_new("analyze.py",source);write_new("NORM_REFERENCE.json",nr)
    cr=read_pinned(bundle["capture_receipt_path"],65536,protocol["inputs"]["capture_receipt_sha256"])
    receipt=json.loads(cr)
    raw=read_pinned(bundle["snapshot_path"],1048576,protocol["inputs"]["snapshot_sha256"])
    if len(raw)!=protocol["inputs"]["snapshot_bytes"]: raise RuntimeError("NPZ_SIZE")
    if (receipt["accepted_capture"] is not True or receipt["model_forward_count"]!=4
        or receipt["parent_ACT_B_zero"] is not True): raise RuntimeError("CAPTURE_STATUS")
    import numpy as np
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        if set(z.files)!=set(receipt["arrays"]) or len(z.files)!=27:
            raise RuntimeError("ARRAY_SET")
        a={k:np.array(z[k],copy=True) for k in z.files}
    for k,v in a.items():
        pin=receipt["arrays"][k]
        if (list(v.shape)!=pin["shape"] or str(v.dtype)!=pin["dtype"]
            or sha(v.tobytes(order="C"))!=pin["raw_c_order_sha256"]
            or not bool(np.isfinite(v).all())): raise RuntimeError("ARRAY_PIN_"+k)
    if not bool(np.all(a["parent_factor__model.act_head.2.B"]==0)):
        raise RuntimeError("PARENT_ACT_B_NOT_ZERO")
    P=a["act_final_base_weight"];bias=a["act_final_base_bias"]
    if sha(P.tobytes())!=norm["arrays"]["parent_act_head_2"]["sha256"]:
        raise RuntimeError("FULL_PARENT_ACT_MATRIX")
    PI=ints(P);BI=ints(bias)
    qA=sum(x*x for x in PI)
    q={k:int(v["denominator_scaled_2p298"]) for k,v in norm["exact_squared_norms"].items()}
    if qA!=q["act_head.2"]: raise RuntimeError("EXACT_PARENT_DENOMINATOR")
    R2=F(min(4*qA,sum(q.values())),160000*(1<<298))
    V=a["act_first_weight"];v=a["act_first_bias"]
    if V.shape!=(256,772) or v.shape!=(256,): raise RuntimeError("FIRST_LAYER_SHAPE")
    VI=ints(V);vI=ints(v); c=[F(PI[j]-PI[256+j],1<<149) for j in range(256)]
    b=F(BI[0]-BI[1],1<<149)
    conf_box=[(F(1,7),F(1)),(F(0),F(1)),(F(0),F(1))]
    rows=[];scale=[]
    for s in protocol["states"]:
        h=a["pooled_h"][s];hi=ints(h);ki=ints(a["act_input"][s,-1:])[0]
        if h.shape!=(768,) or a["act_input"][s,:768].tobytes()!=h.tobytes():
            raise RuntimeError("POOLED_PREFIX")
        lower=[];upper=[]
        for i in range(256):
            wi=VI[i*772:(i+1)*772]
            fixed=F(sum(wi[j]*hi[j] for j in range(768))+wi[771]*ki
                    +(vI[i]<<149),1<<298)
            lo=hi_bound=fixed
            for j,(l,u) in enumerate(conf_box):
                coeff=F(wi[768+j],1<<149)
                lo+=coeff*(l if coeff>=0 else u)
                hi_bound+=coeff*(u if coeff>=0 else l)
            if lo>hi_bound: raise RuntimeError("INTERVAL_ORDER")
            lower.append(max(F(0),lo)-F(1,2))
            upper.append(max(F(0),hi_bound))
        low=b+sum(ci*(l if ci>=0 else u) for ci,l,u in zip(c,lower,upper))
        high=b+sum(ci*(u if ci>=0 else l) for ci,l,u in zip(c,lower,upper))
        H2=sum(max(abs(l),abs(u))**2 for l,u in zip(lower[:64],upper[:64]))
        delta=sqrt_up(2*R2*H2)
        final_low=low-delta;final_high=high+delta
        rows.append({"state_index":s,"fixed_fourth_confidence_exact":rational(F(ki,1<<149)),
                     "parent_effective_margin_interval":[rational(low),rational(high)],
                     "hidden_prefix_norm_squared_upper":rational(H2),
                     "ACT_budget_margin_radius_upper":rational(delta),
                     "all_probability_and_ACT_budget_margin_interval":[rational(final_low),rational(final_high)],
                     "strictly_positive_exact":bool(final_low>0),
                     "strictly_negative_exact":bool(final_high<0),
                     "covers_shared_candidates_by_universal_outer_enclosure":True,
                     "not_an_action_correctness_or_new_test_statement":True})
        # These descriptive quantities are F64, never used in rational comparisons.
        VF=V.astype(np.float64);hF=h.astype(np.float64);cf=a["act_input"][s,768:].astype(np.float64)
        pooled=VF[:,:768]@hF
        conf3=VF[:,768:771]@cf[:3]
        count=VF[:,771]*cf[3]
        bf=v.astype(np.float64)
        full=pooled+conf3+count+bf
        actual_pre=a["act_pre"][s].astype(np.float64)
        scale.append({"state_index":s,"baseline":"CONFIGURED_PARENT_52ADEC_ACT_B_ZERO",
                      "pooled_768":extrema_scaled(hF,np),
                      "ACT_first_pre_actual":extrema_scaled(actual_pre,np),
                      "ACT_hidden_actual":extrema_scaled(a["act_hidden"][s],np),
                      "ACT_hidden_first64_actual":extrema_scaled(a["act_hidden"][s,:64],np),
                      "ACT_channel_logits_actual":[float(x) for x in a["act_logits"][s]],
                      "PRICE_logits_actual":extrema_scaled(a["parent_logits"][s],np),
                      "first_affine_pooled_contribution":extrema_scaled(pooled,np),
                      "first_affine_PRICE_confidence_three_contribution":extrema_scaled(conf3,np),
                      "first_affine_marker_count_contribution":extrema_scaled(count,np),
                      "first_affine_bias":extrema_scaled(bf,np),
                      "pooled_over_PRICE_confidence_l2_ratio":float(np.linalg.norm(pooled)/np.linalg.norm(conf3)),
                      "F64_reconstruction_vs_actual_pre_max_abs":float(np.max(np.abs(full-actual_pre))),
                      "causal_importance_or_wrong_action_not_inferred":True})
    REPORT.update(status="SUCCEEDED",protocol_sha256=PIN_PROTOCOL,source_sha256=bundle["source_sha256"],
                  snapshot_sha256=sha(raw),capture_receipt_sha256=sha(cr),norm_reference_sha256=sha(nr),
                  configured_parent_sha256=protocol["inputs"]["configured_parent_sha256"],
                  all_27_arrays_verified=True,full_parent_ACT_exact_norm_verified=True,
                  exact_ACT_radius_squared=rational(R2),
                  exact_integer_norm_denominators={k:str(x) for k,x in q.items()},
                  exact_rational_outer_rows=rows,strict_positive_states=sum(r["strictly_positive_exact"] for r in rows),
                  strict_negative_states=sum(r["strictly_negative_exact"] for r in rows),
                  exact_real_family="Arbitrary real seven-simplex confidence and exact-budget ACT effective delta; fixed pooled and ACT first layer",
                  conditional_F32_result=False,source94_forward_result=False,
                  F64_scale_diagnostics=scale,
                  numpy=np.__version__,python=sys.version.split()[0],
                  nonlinear_certificate_uses_erf_exp_log_or_float_comparisons=False)
if __name__=="__main__":
    code=0
    try:main()
    except BaseException as e:
        code=2;REPORT.update(status="FAILED",error_type=type(e).__name__,error=str(e),
                             traceback=traceback.format_exc())
    REPORT.update(seconds=time.monotonic()-START,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    data=(json.dumps(REPORT,sort_keys=True,indent=2)+"\n").encode()
    if OUT is not None:
        try:write_new("RESULT.json",data)
        except BaseException as e:
            code=2;print(json.dumps({"result_write_error":str(e)}),flush=True)
    print(json.dumps({"status":REPORT["status"],"result_bytes":len(data),"result_sha256":sha(data),
                      "strict_positive_states":REPORT.get("strict_positive_states"),
                      "seconds":REPORT["seconds"],"peak_rss_bytes":REPORT["peak_rss_bytes"],
                      "error":REPORT.get("error")},sort_keys=True),flush=True)
    sys.exit(code)
