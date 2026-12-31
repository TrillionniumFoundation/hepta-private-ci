from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
P=D.parent/"joint_persist"
sys.path[:0]=[str(D),str(P)]

"""Audit records by sign and count. No training or candidate selection."""
from batch import *
from scipy.stats import beta

def ratio(x):
    p=np.array([10,13,13,13])/16
    h=np.array([0,1,9,18])/64
    right=left=np.full((len(x),4),.5)
    for o in x.T:
        q=np.where(o[:,None]>0,p,1-p)
        right,left=q*(right*(1-h)+left*h),(1-q)*(left*(1-h)+right*h)
    return right+left

def recompute(folder):
    checks={};files={};bundle={};seen=set()
    for part,n in (("small",128),("main",8192)):
        key=part+".json"
        files[key]=sha((folder/key).read_bytes())
        report=json.loads((folder/key).read_text())
        need(report["part"]==part and report["lock"]==LOCK)
        bundle[part]=report
        first=base(report["pin"])+(0 if part=="small" else 1000000)
        need(report["first"]==first)
        recs=checks[part]={}
        for i,s in enumerate(tasks.HELDOUT_SCENARIOS):
            record=report["scenes"][i]
            path=folder/part/(s.name+".npz")
            need(record["rows"]==sha(path.read_bytes()))
            with np.load(path,allow_pickle=False) as z: a={k:z[k] for k in z.files}
            ids=a["ids"]
            first_id=2*(first+100000*i)
            need(np.array_equal(ids,np.arange(first_id,first_id+2*n)))
            need(not seen.intersection(ids));seen.update(ids)
            x,y=a["x"],a["y"]
            need(np.array_equal(x[::2],-x[1::2]) and np.array_equal(y[::2],-y[1::2]))
            p=ratio(x)
            log=np.log(p[:,0])-np.log(p[:,1:].sum(axis=1))
            need(np.array_equal(log>=np.log(3.),a["info_exact"]),"stable log-odds")
            need(np.array_equal(p[:,0]>2*p[:,1:].max(axis=1),a["info_previous"]))
            need((a["info_log_error"]<=record["guard_width"]).all())
            need(not (a["info_guard"]&~a["info_exact"]).any())
            scores={}
            for rep in REP:
                pri=a[rep+"_prior"];fast=a[rep+"_fast"];ready=-a[rep[0]][:,3]
                support=a["info_exact"]&(abs(pri)<=.25)
                ref=a[rep+"_exact"]
                need(np.array_equal(np.where(support,ready,pri)>0,ref>0))
                need(np.array_equal(pri[~support],ref[~support]))
                for k,r in record["methods"][rep].items():
                    pred=a[rep+"_"+k]
                    for b,comp in (("vs_fast",fast),("vs_exact",ref)):
                        v=r[b]
                        correct=sign_correct(pred,y)
                        prev=sign_correct(comp,y)
                        need(v["correct"]==int(correct.sum()))
                        need(v["loss"]==int((prev&~correct).sum()))
                        need(v["repair"]==int((correct&~prev).sum()))
                        need(v["changed"]==v["loss"]+v["repair"]==int(((pred>0)!=(comp>0)).sum()))
                        need(v["delta"]==(v["repair"]-v["loss"])/(2*n))
                    if "support" in r:
                        z=a[rep+"_support_"+k]
                        v=r["support"]
                        need(v["new"]==int((z&~support).sum()) and v["removed"]==int((support&~z).sum()))
                        need(np.array_equal(pri[~z],pred[~z]))
                scores[rep]=dict(changes=int(((ref>0)!=(fast>0)).sum()),on=int(support.sum()))
                if rep=="hcsn":
                    d=(sign_correct(ref,y).astype("i1")-sign_correct(fast,y)).reshape(n,2).mean(axis=1)
                    bound=0.
                    for t in (.5,1.):
                        wins=int((d>=t).sum());losses=int((d<=-t).sum())
                        lo=beta.ppf(.05/24,wins,n-wins+1) if wins else 0.
                        hi=beta.isf(.05/24,losses+1,n-losses) if losses<n else 1.
                        bound+=.5*(lo-hi)
                    need(abs(float(bound)-record["ci"]["simultaneous_lower"])<1e-12)
            recs[s.name]=dict(min_abs_log_gap=float(abs(log-np.log(3.)).min()),
                max_abs_log_discrepancy=float(abs(log-a["info_ratio"]).max()),replay=scores)
    need(bundle["main"]["pin"]==bundle["small"]["pin"])
    return dict(episodes=len(seen),files=files,checks=checks),bundle

if __name__=="__main__":
    import zlib,base64
    bind()
    audit,bundle=recompute(Path(sys.argv[1]))
    report=(json.dumps(bundle,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    audit["digest"]=sha(report)
    print(json.dumps(dict(audit=audit,raw=base64.b64encode(zlib.compress(report,9)).decode()),allow_nan=False))
