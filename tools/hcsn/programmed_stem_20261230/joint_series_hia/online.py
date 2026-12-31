"""Post-hoc, label-free certificate for the final vote, independent of the reference tape."""
from pathlib import Path
import hashlib
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compare import WORK,D,np,check,save,build,batch,mean_and_evidence,summary,replay,TOL,FREEZE,pinned
from series_envelope import H,M,ceil,tv
from series_oracle import START,C,P,S

R = 2**16
ROUND = ceil(2*H*(R+1),C*R)


def local(prior,x,nxt):
    """Outward dyadic bounds, independent of all primary weights."""
    mass = prior*x
    y = (mass/mass.sum(1,keepdims=True)*P+C)*R
    low = np.floor(y).astype("<i8")-1
    high = np.ceil(y).astype("<i8")+1
    z = nxt.astype("<i8")
    check((z>=C).all() and (z<=S).all())
    plus = np.maximum(z*R-low,0)
    minus = np.maximum(high-z*R,0)
    p = ceil(plus*(H//R),np.maximum(low//R,C)).max(1)
    q = ceil(minus*(H//R),z).max(1)
    return p+q


def decide(fn,lm,m,h,contract=None):
    n,t,k = lm.shape
    check((n,t,k)==(2048,256,16))
    history = np.empty((t+1,n,k),"<u4")
    history[0] = START
    cert = np.zeros((t+1,n),"<i8")
    recovery = np.zeros((t,n),bool)
    bare_risk = np.zeros((t,n),bool)
    result = np.empty((t,n),bool)
    raw = np.empty((t,n),bool)
    means = np.empty((t,n),"<f8")
    # The online state is a mass and a bound. Recorded arrays support the later audit.
    # Prefix recovery uses a checkpoint per stream and earlier likelihoods.
    checkpoint = history[0].copy()
    seen = np.zeros(n,"<i8")
    past = np.empty((t,n,k),"<f8")
    digest = hashlib.sha256()
    for j in range(t):
        x = np.exp(lm[:,j]-lm[:,j].max(1,keepdims=True))
        u = history[j]
        mean,_ = mean_and_evidence(u,x,m[:,j])
        means[j] = mean
        upper = cert[j]/(2*H)+TOL
        raw[j] = np.where(np.abs(mean)<.125,h[:,j]>0,mean>0)
        result[j] = raw[j]
        recovery[j] = np.abs(np.abs(mean)-.125)<=upper
        bare_risk[j] = np.abs(mean)<=upper
        for i in np.flatnonzero(recovery[j]):
            sl = slice(i,i+1)
            for r in range(seen[i],j):
                checkpoint[sl] = replay(checkpoint[sl],past[r,sl])
            seen[i] = j
            a,_ = mean_and_evidence(checkpoint[sl],x[sl],m[sl,j])
            result[j,i] = h[i,j]>0 if abs(a[0])<.125 else a[0]>0
        past[j] = x
        trace = batch(fn,u,np.rint(x*S).astype("<u4"),False)
        digest.update(trace.tobytes())
        history[j+1] = trace[:,:16]
        check((cert[j]<=256*2048*H).all())
        carry = ceil(248*cert[j],249) if contract is None else contract(cert[j],u,x)
        cert[j+1] = carry+ROUND+local(u,x,history[j+1])
    return dict(raw=raw,result=result,recovery=recovery,bare_risk=bare_risk,means=means,
                history=history,cert=cert,replay_cost=int(seen.sum()),trace=digest.hexdigest(),
                sealed=hashlib.sha256(result.tobytes()).hexdigest())


def audit(trial,lm,m,h,ref,saved):
    t,n = trial["raw"].shape
    check(trial["trace"]==saved["traces"]["recursive"])
    all_main = np.empty_like(trial["raw"])
    for j in range(t):
        x = np.exp(lm[:,j]-lm[:,j].max(1,keepdims=True))
        main,_ = mean_and_evidence(ref[:,j],x,m[:,j])
        all_main[j] = np.where(np.abs(main)<.125,h[:,j]>0,main>0)
        difference = tv(trial["history"][j+1],ref[:,j+1])
        check((difference*M<=trial["cert"][j+1]).all(),"online TV")
        check((np.abs(main-trial["means"][j])<=trial["cert"][j]/(2*H)+TOL).all())
        check((((np.abs(main)<.125)==(np.abs(trial["means"][j])<.125)) |
               trial["recovery"][j]).all(),"gate guarantee")
    miss = all_main!=trial["raw"]
    check((~miss|trial["recovery"]).all(),"unprotected mismatch")
    check(np.array_equal(trial["result"],all_main),"recovery mismatch")
    check(int(miss.sum())==saved["metrics"]["state_final_changed"]["nonzero"])
    return dict(rows=t*n,unprotected_changes=int(miss.sum()),protected_changes=0,
                uncertain=summary(trial["recovery"]),bare_uncertain=summary(trial["bare_risk"]),
                replayed_updates=trial["replay_cost"],upper_tv=summary(trial["cert"][1:]/(4*H)),
                trace_sha256=trial["trace"],result_sha256=trial["sealed"])


def evaluate(fn,name,contract=None):
    path = WORK/"series31"/(name+".npz")
    pinned(path.parent/"FREEZE.json",FREEZE)
    index = json.loads((path.parent/"FREEZE.json").read_text())
    with path.open("rb") as fp:
        check(hashlib.file_digest(fp,"sha256").hexdigest()==index["files"][name]["outputs"])
    with np.load(path,allow_pickle=False) as f:
        lm,m,h = [f[key] for key in ("lm","m","h")]
        trial = decide(fn,lm,m,h,contract)
        # First access to the primary tape follows sealed predictions.
        weights = f["weights"]
    saved = json.loads((D/(name.upper()+".json")).read_text())
    return audit(trial,lm,m,h,weights,saved)


if __name__=="__main__":
    with build() as (fn,receipt):
        data = dict(build=receipt,freeze=FREEZE,round_h=ROUND)
        for name in ("grid","shift"):
            data[name] = evaluate(fn,name)
            print(name,data[name],flush=True)
        save("ONLINE.json",data)
