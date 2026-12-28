"""Rebuild public receiver training and development payoff tensors from pinned material."""
from pathlib import Path
import sys,json,hashlib,tempfile
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'channel').exists() else D.parent/'r20'
sys.path.insert(0,str(R/'channel'))
from trees import np,Suite,compiler,panel,GOALS,encode,replay,send,T,HERE,solutions

def build(tau,hepta):
    s=Suite(tau)
    text,i,src,y=panel(s)
    x=np.stack([encode(t) for t in text])
    _,uid=np.unique(x,axis=0,return_inverse=True)
    te=i>=74
    tr=(~te)&~np.isin(uid,uid[te])
    assert tr.sum()==200 and te.sum()==640
    frozen=send(x,y,tr,te)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        fn,sha=compiler(hepta,tmp)(tmp/'actor.so',(T/'evidence/merged.hia').read_bytes())
        assert sha==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        table=replay(s,fn).astype('int64')
    label=np.array([GOALS.index(s.goal(k)) for k in s.groups['train']])
    tr_pay=np.stack([table[:74][label==g].sum((0,1)) for g in range(6)])
    te_pay=np.stack([table[i[te][frozen==g]].sum(0) for g in range(6)])
    assert tr_pay.shape==(6,6,5) and te_pay.shape==(6,2,6,5)
    return dict(machine=sha,train=tr_pay.tolist(),dev=te_pay.tolist())
if __name__=='__main__':
    print(json.dumps(build(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
