from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
P=D.parent/"joint_persist"
sys.path[:0]=[str(D),str(P)]

"""Post-hoc observed disagreement and opposite-latent construction."""
from batch import *
def run(out):
    cells=load();fields=consume(cells)
    p=out/"main"/"static_iid.npz"
    with np.load(p,allow_pickle=False) as data:
        ix=np.flatnonzero((data["hcsn_exact"]>0)!=(data["hcsn_log16"]>0))
        need(len(ix)>0)
        i=int(ix[0])
        code=int(data["ids"][i]);sign=1-2*(code%2)
        x,y=tasks.episode(tasks.BASE_SCENARIOS[0],code//2,sign)
        check,q=execute_small(cells,fields,x)
        info=read_stream(fields,x[:,0][None,:])
        scores,active=decide(fields,"hcsn",check["hcsn"][None,:],info)
        for name in ("exact","guard","log16","packed"):
            score=scores[name if name!="packed" else "exact"][0]
            need(np.sign(score)==np.sign(data["hcsn_"+name][i]))
        need(int(data["y"][i])==sign)
        need(np.sign(scores["exact"][0])==-sign and np.sign(scores["log16"][0])==sign)
        # If the opposite fixed latent sign had emitted these same noisy
        # observations the classification effect would reverse.
        return dict(scene="static_iid",seed=code//2,mirror=sign,obs=tasks.input_hash(x),calls=check["core_calls"],
           signed_count=int(x[:,0].sum()),exact_log_odds=float(info["ratio"][0]),
           quantized_log_odds=float(quantized(fields,x)),threshold=float(np.log(3.)),
           scores={k:float(scores[k][0]) for k in ("prior","exact","guard","log16")},
           active={k:bool(active[k][0]) for k in ("exact","guard","log16")})
def quantized(fields,x):
    q=Log16(fields,1)
    for v in x:q.push(v[:1])
    return q.ratio()[0]
if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,allow_nan=False))
