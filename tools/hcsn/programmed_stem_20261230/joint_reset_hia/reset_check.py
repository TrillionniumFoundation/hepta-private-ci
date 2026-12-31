"""Compare sealed forward decisions to the original F64 implementation."""
import hashlib
from reset_scope import np,check,infer,S,C,H,M,START,oracle,arrays_sha,tv,replay,mean_and_evidence
from reset_gate import LOG100,vote,FPTOL
from compare import summary


def binary_digest(flags):
    return arrays_sha(np.where(flags.T,1,-1).astype("i1"))


def record(out,key,mask,**fields):
    coordinates = np.flatnonzero(mask)
    row = dict(count=int(coordinates.size),streams=int(mask.any(0).sum()))
    if coordinates.size:
        j,i = np.unravel_index(int(coordinates[0]),mask.shape)
        row["first"] = dict(step=int(j),stream=int(i),**{
            k:v[j,i].item() for k,v in fields.items()})
    out[key] = row


def primary(lm,m,h):
    # No EWMA arm is under evaluation. Its placeholder does not enter the selected path.
    y = infer(lm,m,h,np.zeros_like(h))
    g = y["prior"]
    increments = np.logaddexp(np.log1p(-g),np.log(g)+y["log_ratio"])
    score = increments.cumsum(axis=1)
    post = y["posterior"]
    use = (score>=LOG100)&(post>=.5)
    values = np.where(use,y["combined"],y["cold"])
    return {k:v.T for k,v in dict(series=y["series"],cold=y["cold"],joint=y["combined"],
        score=score,post=post,prior=g,ratio=y["log_ratio"],use=use,value=values,
        selected=vote(values,h),persistent=y["persistent"]>0).items()}


def verify_base(lm,m,h,base,real):
    """Independent arbitrary-precision chain starts uniform and carries its own states."""
    n,t,_ = lm.shape
    whole = np.tile(np.array(START,"<u4"),(n,1))
    integer = whole.copy()
    digest = hashlib.sha256()
    drift = np.empty((t,n),"<i8")
    for j in range(t):
        x = np.exp(lm[:,j]-lm[:,j].max(1,keepdims=True))
        check((x.max(1)==1).all() and (x>=np.finfo(float).tiny).all())
        q = np.rint(x*S).astype("<u4")
        out = np.array([oracle(w,l) for w,l in zip(integer.tolist(),q.tolist())],"<u8")
        digest.update(out.tobytes())
        integer = out[:,:16].astype("<u4")
        check(np.array_equal(integer,base["history"][j+1]),("integer",j))
        mean,_ = mean_and_evidence(whole,x,m[:,j])
        check(np.array_equal(mean,real["series"][j]),("double",j))
        whole = replay(whole,x).astype("<u4")
        drift[j] = tv(whole,integer)
    check(digest.hexdigest()==base["trace"],"82-word trace")
    check((whole>=C).all() and (integer>=C).all())
    stem = dict(steps=n*t,matched_words=n*t*82,trace=base["trace"],
                prefix_updates=base["replay_cost"],units=summary(drift),
                upper_tv=summary(base["cert"][1:]/(4*H)))
    record(stem,"tv_violation",drift*M>base["cert"][1:],units=drift,bound=base["cert"][1:]/M)
    gate = abs(base["means"])<.125
    expected = abs(real["series"])<.125
    record(stem,"uncertain",base["recovery"])
    record(stem,"gate_changed",gate!=expected)
    record(stem,"bare_changed",(base["means"]>0)!=(real["series"]>0))
    record(stem,"raw_changed",base["raw"]!=real["persistent"])
    record(stem,"protected_changed",base["result"]!=real["persistent"])
    record(stem,"gate_violation",(gate!=expected)&~base["recovery"])
    return stem


def compare_all(lm,m,h,base,run,sealed):
    real = primary(lm,m,h)
    stem = verify_base(lm,m,h,base,real)
    check(np.array_equal(run["cold"],real["cold"]))
    report = dict(original=stem,sealed=sealed,
                  signed_selected=dict(raw=binary_digest(run["raw"]),
                  safe=binary_digest(run["safe"]),reference=binary_digest(real["selected"])))
    values,flags = {},{}
    for key in ("series","ratio","joint","post","score"):
        delta = np.abs(real[key]-run[key])
        rad = run[key+"_rad"]
        values[key] = dict(error=summary(delta),radius=summary(rad))
        record(flags,key+"_violation",delta>rad,actual=delta,radius=rad)
    for key,cut in [("score",LOG100),("post",.5),("use",True)]:
        changed = (real[key]>=cut)!=(run[key]>=cut)
        uncertain = run[key+"_uncertain"]
        record(flags,key+"_uncertain",uncertain)
        record(flags,key+"_changed",changed,main=real[key],hia=run[key])
        record(flags,key+"_gate_violation",changed&~uncertain,main=real[key],hia=run[key])
    for key,data in dict(selected_uncertain=run["uncertain"],
                  selected_changed=run["raw"]!=real["selected"],
                  selected_violation=(run["raw"]!=real["selected"])&~run["uncertain"],
                  protected_changed=run["safe"]!=real["selected"],
                  selected_fallback_changed=(abs(run["value"])<.125)!=(abs(real["value"])<.125),
                  selected_bare_changed=(run["value"]>0)!=(real["value"]>0),
                  reference_cross=real["score"]>=LOG100,reference_use=real["use"]).items():
        record(flags,key,data,main=real["value"],hia=run["value"])
    report.update(intervals=values,flags=flags)
    report["passed"] = all(v["count"]==0 for obj in (flags,stem) for k,v in obj.items()
                            if k.endswith("_violation") or k=="protected_changed")
    return report
