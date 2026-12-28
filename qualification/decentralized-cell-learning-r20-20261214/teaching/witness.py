"""Find a next row that exposes a lost constraint after compression."""
import sys, json
from minimize import HERE, pack, indices, Suite, training, stream, np

def main(s):
    x,y,g=training(s,groups=True)
    rows=list(stream(x))
    inputs=[sum(int(v)<<k for k,v in enumerate(row)) for row in x]
    targets=list(map(pack,y.T))
    src=json.loads((HERE/'minima.json').read_bytes())['scenarios']
    ex=json.loads((HERE/'extension.json').read_bytes())
    out={}
    for j in range(4):
        owner=pack(g%4==j)
        small=owner&sum(1<<i for i in src['withdrawal_support']['rows'])
        stable=sum(1<<i for i in ex[str(j)]['rows'])
        assert stable&owner==stable
        mismatch=[]
        future=[i for i in range(len(g)) if g[i]%4!=j]
        legal=[i for i in future if inputs[i] not in {inputs[k] for k in indices(owner)}]
        for col,tag in enumerate(targets):
            full=[v for v,(m,_,_) in enumerate(rows) if not (m^tag)&owner]
            short=[v for v,(m,_,_) in enumerate(rows) if not (m^tag)&small]
            assert full[0]==short[0] and set(full)<=set(short)
            assert full==[v for v,(m,_,_) in enumerate(rows) if not (m^tag)&stable]
            for k in legal:
                def first(candidates):
                    return next(v for v in candidates if not (rows[v][0]^tag)&(1<<k))
                a,b=first(full),first(short)
                if a!=b:
                    assert b<a
                    wrong=next(indices((rows[b][0]^tag)&owner))
                    mismatch.append(dict(output=col,incoming=k,excluded_old=wrong,
                        old=full[0],retained_after=b,complete_after=a))
        out[j]=dict(out_of_shard=len(future),novel=len(legal),
            differing_next_rows=len({a['incoming'] for a in mismatch}),
            differing_column_rows=len(mismatch),examples=mismatch[:5])
    return out
if __name__=='__main__':
    print(json.dumps(main(Suite(sys.argv[1])),indent=2,sort_keys=True))
