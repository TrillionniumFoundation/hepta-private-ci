"""Reuse the six synthetic windows, compare all scores to floating recurrence
started from the same Q48 prior. No repeated quantization in either branch."""
from check_exact import *
sys.path.insert(0,str(HERE.parent/'causal_lex_audit_20261229'))
from readout import inputs,confirm,field


def run(folder):
    kernel=Kernel()
    result={}
    sup,query=inputs()
    prefixes=[field.Prefix(v) for v in sup]
    data=np.stack([field.evidence((prefixes[i],prefixes[i-1]),q) for i,q in enumerate(query)]).astype(float)
    for size in old.SIZES:
        f,table=old.load_table(folder,size)
        hh=sha256()
        errors=[]
        prior=np.diff(table.astype('i8'),axis=1,prepend=0)/Q
        initial=np.stack([prior[f.encode(q[:-1]),list(q[1:])] for q in query])
        ref=confirm.probability(initial,data,confirm.STOPS,confirm.EDITABLE[0],1)
        for i,(s,q) in enumerate(zip(sup,query,strict=True)):
            state=old.Head()
            state.support(s)
            keys=f.encode(q[:-1])
            for j,key in enumerate(keys,1):
                ctx=q[max(0,j-5):j]
                offer=forecast(state,table[key],ctx)
                y=q[j]
                n,d=offer.target(y,kernel)
                check((n,d)==expanded(offer.masses[y],[(g,row[y],t) for g,row,t in offer.levels]),'formula')
                errors.append(abs(nll(n,d)+log(ref[i,j-1])))
                hh.update(n.to_bytes(14,'little')+d.to_bytes(14,'little'))
                state.learned(ctx,y)
        check(max(errors)<1e-12,'score')
        result[size]=dict(positions=len(errors),max_log_gap=max(errors),digest=hh.hexdigest())
    return result


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('tables',type=Path)
    arg.add_argument('--out',type=Path)
    opts=arg.parse_args()
    data=run(opts.tables)
    if opts.out:
        with opts.out.open('x') as f:
            json.dump(data,f,indent=2)
    else:
        check(data==json.loads((HERE/'windows.json').read_bytes()),'reference')
    print(data)
