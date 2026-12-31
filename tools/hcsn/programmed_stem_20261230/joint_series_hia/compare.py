"""Checked cross-event update and arithmetic comparison on frozen, unlabeled tapes."""
from pathlib import Path
import hashlib
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import D,E,WORK,np,check,save,pinned
from series_native import build
from series_bridge import batch
from series_oracle import START,S,P,C
from series_envelope import H,M,advance,observed_bound,tv
from series_double import mean_and_evidence,dyadic,replay

PROTOCOL = "96e1e755865356be6acf119f19cf7aef95238e34"
PARENT = E/"joint_series"
PLAN = "2800ef10ac5796b71a3be7cd6016a04fa7bfc91d6d0bb7968bbf0bf0b0b0ca78"
MIX = "bfad412dd27218efdb4fd111df754d30d6f408b906d7321acb814060b1e8b89e"
TOL = 2.0**-40


def summary(x):
    a = np.asarray(x,"<f8")
    row = dict(count=a.size,nonzero=int(np.count_nonzero(a)),min=float(a.min()),
               mean=float(a.mean()),max=float(a.max()),p99=float(np.quantile(a,.99)))
    if a.ndim==2:
        row["streams_nonzero"] = int((a!=0).any(0).sum())
        row["last_max"] = float(a[-1].max())
        row["last_nonzero"] = int(np.count_nonzero(a[-1]))
    return row


def witness(store,name,step,flag,**columns):
    if name in store or not flag.any():
        return
    i = int(np.flatnonzero(flag)[0])
    store[name] = dict(stream=i,step=step,**{k:v[i].tolist() for k,v in columns.items()})


def decision(target,other,h,upper,tight,step,key,first,measures):
    gate,g2 = np.abs(target)<.125,np.abs(other)<.125
    bare,b2 = target>0,other>0
    final = np.where(gate,h>0,bare)!=np.where(g2,h>0,b2)
    margin = np.abs(np.abs(target)-.125)
    delta = np.abs(target-other)
    check((delta<=tight).all() and (tight<=upper).all(),"posterior bound")
    check((~(final|(gate!=g2))|(margin<=tight)).all(),"gate certificate")
    check((~(bare!=b2)|(np.abs(target)<=tight)).all(),"sign certificate")
    for k,data in dict(fallback_changed=gate!=g2,bare_changed=bare!=b2,
                       final_changed=final,abs_mean_delta=delta,
                       final_uncertified_recurrence=margin<=upper,
                       final_uncertified_observed=margin<=tight,
                       bare_uncertified_recurrence=np.abs(target)<=upper,
                       bare_uncertified_observed=np.abs(target)<=tight).items():
        measures.setdefault(key+"_"+k,[]).append(data)
    for name,mask in [("gate",gate!=g2),("sign",bare!=b2),("final",final)]:
        witness(first,key+"_"+name,step,mask,main=target,altered=other,bound=tight)


def compare(fn,lm,ref,m,h,scalar=False):
    n,t,k = lm.shape
    check(0<n<=2048 and 0<t<=256 and k==16 and m.shape==lm.shape and h.shape==(n,t))
    check(ref.shape==(n,t+1,k) and ref.dtype==np.dtype("<u4"))
    check(lm.dtype==m.dtype==h.dtype==np.dtype("<f8"))
    check(np.isfinite(lm).all() and np.isfinite(h).all() and (np.abs(m)<=1).all())
    check((ref[:,0]==S//16).all() and (ref>=C).all() and (ref.sum(2)==S).all())
    counters,first,metrics,by_step = {},{},{},[]
    rec_sha,step_sha,like_sha = [hashlib.sha256() for _ in range(3)]
    prior = np.tile(np.array(START,"<u4"),(n,1))
    bound = np.zeros(n,"<i8")
    main_nll = np.zeros(n)
    rec_nll = np.zeros(n)
    q_nll = np.zeros(n)
    log_abs_bound = np.zeros(n)
    for j in range(t):
        w = ref[:,j]
        target = ref[:,j+1]
        peak = lm[:,j].max(1)
        x = np.exp(lm[:,j]-peak[:,None])
        check((x.max(1)==1).all() and ((0<=x)&(x<=1)).all())
        check(((x==0)|(x>=np.finfo(float).tiny)).all(),"subnormal likelihood")
        l = np.rint(x*S).astype("<u4")
        check((l.max(1)==S).all() and (np.abs(x-l/S)<=.5/S).all())
        like_sha.update(l.tobytes())
        check(np.array_equal(replay(w,x),target),"main replay changed")
        rational = dyadic(w,x)
        direct_gap = tv(target,rational)
        rec = batch(fn,prior,l)
        # Identical priors need no second native call. Reuse the fully verified trace.
        differ = (prior!=w).any(1)
        single = rec.copy()
        if differ.any():
            single[differ] = batch(fn,w[differ],l[differ])
        nxt = rec[:,:16].astype("<u4")
        rec_sha.update(rec.tobytes())
        step_sha.update(single.tobytes())
        r_tv = tv(target,nxt)
        s_tv = tv(target,single[:,:16])
        n_bound,r_part,t_part = advance(bound,rec,single,target,scalar)
        local = observed_bound(w,prior,bound)
        mean,d = mean_and_evidence(w,x,m[:,j])
        recmean,d_rec = mean_and_evidence(prior,x,m[:,j])
        qmean,d_q = mean_and_evidence(prior,l/S,m[:,j])
        check(np.array_equal(d_q*S*S,rec[:,80]),"quantized evidence")
        main_nll -= peak+np.log(d)
        rec_nll -= peak+np.log(d_rec)
        q_nll -= peak+np.log(d_q)
        log_abs_bound += local/H
        upper,tight = bound/(2*H)+TOL,local/(2*H)+TOL
        decision(mean,recmean,h[:,j],upper,tight,j,"state",first,metrics)
        extra = S/rec[:,80]
        decision(mean,qmean,h[:,j],upper+extra,tight+extra,j,"both",first,metrics)
        check((np.abs(np.log(d)-np.log(d_rec))<=local/H+TOL).all())
        for key,value in dict(real_dyadic_units=direct_gap,one_step_units=s_tv,
                              recursive_units=r_tv,recursive_tv=r_tv/S,
                              drift_from_teacher_units=tv(nxt,single[:,:16]),
                              bound_units=n_bound/M,bound_tv=n_bound/(4*H),
                              prior_bound_observed=local/(4*H),
                              hia_local_h=r_part/H,teacher_local_h=t_part/H,
                              bound_slack_units=n_bound/M-r_tv,
                              likelihood_drop=((l==0)&(x>0)).sum(1),
                              posterior_upper=upper).items():
            metrics.setdefault(key,[]).append(value)
        for label,values in [("real",direct_gap),("single",s_tv),("recursive",r_tv)]:
            witness(first,label,j,values>0,tv_units=values,old=w,main=target,
                    dyadic=rational,prior=prior,recursive=nxt,teacher=single[:,:16])
        args = np.argmax(r_tv)
        if "worst" not in first or first["worst"]["tv_units"]<int(r_tv[args]):
            first["worst"] = dict(step=j,stream=int(args),tv_units=int(r_tv[args]),
                                  upper_units=float(n_bound[args]/M))
        for key,number in dict(extra_teacher=differ.sum(),dropping=((l==0)&(x>0)).sum(),
                    main_fallback=(np.abs(mean)<.125).sum(),
                    equal_halves=((np.abs(x-l/S)*S)==.5).sum()).items():
            counters[key] = counters.get(key,0)+int(number)
        by_step.append([int(np.count_nonzero(s_tv)),int(np.count_nonzero(r_tv)),
                        int(r_tv.max()),float(n_bound.max()/M)])
        bound,prior = n_bound,nxt
    nll_delta = rec_nll-main_nll
    check((np.abs(nll_delta)<=log_abs_bound+1e-8).all(),"cumulative evidence")
    counters.update(rows=n*t,profiles=n,steps=t,bound_violations=0,
                    full_trace_checks=n*t+counters["extra_teacher"])
    counters["integer_words_checked"] = counters["full_trace_checks"]*82
    metrics.update(main_nll=main_nll,state_nll_delta=nll_delta,
                   abs_state_nll_delta=np.abs(nll_delta),both_nll_delta=q_nll-main_nll,
                   abs_both_nll_delta=np.abs(q_nll-main_nll),accum_log_bound=log_abs_bound)
    return dict(counters=counters,first=first,metrics={k:summary(v) for k,v in metrics.items()},
                traces=dict(recursive=rec_sha.hexdigest(),teacher=step_sha.hexdigest(),q=like_sha.hexdigest()),
                per_step=by_step)

FREEZE = "414ee4d1b8263be74140c5abf6d665812bb48ede6c9c585201168d90fb1955f8"


def load_frozen(name):
    root = WORK/"series31"
    check(name in ("grid","shift"))
    pinned(PARENT/"PLAN_ZH.md",PLAN)
    pinned(PARENT/"integer_mix.py",MIX)
    pinned(root/"FREEZE.json",FREEZE)
    index = json.loads((root/"FREEZE.json").read_text())
    check(index["protocol"]==PROTOCOL and index["code"]["integer_mix.py"]==MIX)
    check(index["n"]==2048)
    p = root/(name+".npz")
    with p.open("rb") as fp:
        checksum = hashlib.file_digest(fp,"sha256").hexdigest()
    check(checksum==index["files"][name]["outputs"],"frozen tape")
    with np.load(p,allow_pickle=False) as f:
        fields = [f[key] for key in ("lm","weights","m","h")]
    check(fields[0].shape==(2048,256,16))
    return checksum,fields


if __name__=="__main__":
    with build() as (fn,receipt):
        for name in ("grid","shift"):
            checksum,data = load_frozen(name)
            result = compare(fn,*data)
            del data
            result.update(build=receipt,freeze=FREEZE,file_sha256=checksum)
            save(name.upper()+".json",result)
            print(name,result["counters"],flush=True)
