"""Run dispatch per real archived action and rematerialize the nine chosen heads."""
import verify as gate
import sys
D0=gate.P
sys.path.insert(0,str(D0.parent/'general'))
from subsets import *
def run():
    slots,table,_=gate.encode()
    out={'dispatch':gate.allpairs()};panels=[];small=[]
    with gate.native()as gates:
        for n,(dm,acts,rows)in enumerate(data()):
            X=design(rows);y=np.array([acts.index(r[5])for r in rows])
            tr={}
            for t in T:
                I=index(rows,'train',t)
                tr[t]=mass(X[I],np.eye(len(acts))[y[I]],episode_weight([rows[i][2]for i in I]))
            E=index(rows,'test');_,test=judge([rows[i][2]for i in E])
            callers=[T.index(rows[i][2][1])for i in E]
            routes=np.array([gates[0](n,c)for c in callers])
            assert np.array_equal(routes,[gates[1](n,c)for c in callers])
            assert np.array_equal(routes,[table[n,c]for c in callers])
            pred=np.full(len(E),-1);quant=pred.copy();hashes={}
            for raw,k in slots.items():
                domain,s,lam=raw.split('/')
                if domain!=dm:continue
                J=np.flatnonzero(routes==k);A=X[E[J]];W=direct(*agg(tr,s),float(lam))
                U=np.rint(W*2**24).astype('<i8')
                Z=A.copy();Z.data=np.rint(Z.data*2**24).astype('<i8')
                assert float(np.max(abs(Z).astype(float).sum(axis=1)))*float(abs(U).max())<2**62
                S=Z@U
                assert S.dtype==np.int64
                pred[J]=(A@W).argmax(1);quant[J]=S.argmax(1)
                hashes[k]=dict(q24=sha(U.tobytes()),n=len(J),q48=sha(S.astype('<i8').tobytes()))
            assert (pred>=0).all()
            panels.append(test(pred==y[E]));small.append(test(quant==y[E]))
            out[dm]=dict(n=len(E),heads=hashes,calls=2*len(E),different=int(np.count_nonzero(pred!=quant)))
    baseline=np.array(gate.json.loads((D0.parent/'interaction/graph_panel.json').read_bytes())['directed4'])
    assert np.max(abs(np.concatenate(panels)-baseline))<2.e-11
    out['score']=collect(np.concatenate(panels));out['q24']=collect(np.concatenate(small))
    print(out['score']['all'],out['q24']['all'],[(out[k]['n'],out[k]['different'])for k in ['airline','retail']])
    (D0/'result.json').write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()
