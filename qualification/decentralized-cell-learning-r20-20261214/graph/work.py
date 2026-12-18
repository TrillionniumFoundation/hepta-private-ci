"""Account for binary readout support separately from nominal dense rows."""
import csv,json,sys
import circuit as c
from circuit import d,np,X,HERE,N


def run():
    r=json.loads((HERE/'results.json').read_text())
    with np.load(HERE/'decisions.npz') as a:
        mask=np.unpackbits(a['calls'],axis=2,count=N).astype(int)
    labels=r['label_order']
    x={key:np.zeros(N,int) for key in ('a','b','partial_a','partial_b','wsp','matched')}
    for f,parts,held in d.splits(True):
        tr=np.sort(np.concatenate(parts))
        n=len(held)
        keep=np.arange(n)<159*(n+n//3)-211*n
        for b in (0,1):
            a=tr[X[tr,47]==b]
            sel=np.flatnonzero(X[held,47]==b)
            ids=held[sel]
            features=d.feat(X[ids],c.dictionary(a))
            x['wsp'][ids]=features.sum(1)
            x['matched'][ids]=features[:,:211].sum(1)+features[:,211]*keep[sel]
            for key,col in [('a',c.A),('b',c.B)]:
                x[key][ids]=features[:,col].sum(1)
                x['partial_'+key][ids]=features[:,col[:132]].sum(1)
    out={}
    for i,name in enumerate(labels):
        msg=0
        if name in x:
            active=x[name]
        elif name=='central':
            active=x['a']+x['b']
        elif name in ('reverse','reverse_gate'):
            active=x['b']+mask[i]*(x['partial_a']+1)
            msg=mask[i].sum()
        elif name in ('avg','add','gate_avg','gate_add'):
            active=x['a']+mask[i]*x['b']
        else:
            on=int(name not in ('cut','gate_cut'))
            active=x['a']+mask[i]*(x['partial_b']+on)
            msg=mask[i].sum()*on
        raw=r['metrics'][name]['mean'][-1]
        avg=active.sum()/(len(c.SEEDS) if active.ndim>1 else 1)
        assert 0<avg<=raw
        out[name]=dict(dense_per_block=c.rounded(raw/N),nonzero_per_block=c.rounded(avg/N),
                       zero_fraction=c.rounded(1-avg/raw),
                       action_messages=c.rounded(msg/len(c.SEEDS)))
    return json.dumps(out,sort_keys=True,indent=2)+'\n'

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    result=run()
    path=HERE/'work.json'
    if '--write' in sys.argv:path.write_text(result)
    else:assert path.read_text()==result
    print('verified active binary input counts')
