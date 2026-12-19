"""Independent frozen tables as local pseudo-count multipliers and 24-permutation Shapley."""
from itertools import permutations
from review import build,read,Path,sys,np,json,HERE,STUDY,sha,by_region

def replay_case(case,w):
    q0,levels=case
    probabilities={0:q0}
    for j,(m,h2,g) in enumerate(levels):
        r=h2/(2.-h2)
        f=w[j,g]
        a=2*f/(1.+(1.-2*f)*r)
        new={}
        for key,q in probabilities.items():
            for selected,ratio in enumerate((r,r*a)):
                pred=np.where(h2>0,(m+ratio*q)/(1.+ratio),q)
                new[key+(selected<<j)]=pred
        probabilities=new
    scores={k:by_region(-np.log(q).reshape(-1,64).sum(axis=1)) for k,q in probabilities.items()}
    totals={k:s['bits_per_byte'] for k,s in scores.items()}
    attr=np.zeros(4)
    for p in permutations(range(4)):
        key=0
        for j in p:
            nxt=key+(1<<j)
            attr[j]+=(totals[key]-totals[nxt])/24.
            key=nxt
    d=np.subtract(scores[0]['regions'],scores[15]['regions'])
    assert abs(attr.sum()-totals[0]+totals[15])<1e-12
    return totals,attr,d

if __name__=='__main__':
    train,d=read(Path(sys.argv[1]))
    layers={}
    _,info=build(np.r_[train,d['cal']],{k:d[k] for k in ('valid','test')},layers)
    del _
    source=STUDY/'TRANSFER.json'
    ref=json.loads(source.read_bytes())
    own=json.loads((HERE/'HIERARCHY_REPLAY.json').read_bytes())
    assert ref['counts']==[sum(z[name] for z in info['orders'].values()) for name in ['contexts','edges']]
    assert own['verification']['archive_sha256']==ref['input_table_hash']
    assert sha(STUDY/'transfer.py')==ref['source']
    peak=dict(scores=0.,attribution=0.,gain40=0.)
    out={}
    for arm,r in own['branches'].items():
        out[arm]={}
        for k in ('valid','test'):
            truth=ref['models'][arm][k]
            totals,a,diff=replay_case((layers['base'][k],layers['levels'][k]),np.array(r['table']))
            peak['scores']=max(peak['scores'],max(abs(truth['scores'][str(j)]-t) for j,t in totals.items()))
            peak['attribution']=max(peak['attribution'],float(abs(a-truth['attribution']).max()))
            peak['gain40']=max(peak['gain40'],float(abs(diff-truth['gain40']).max()))
            assert int(sum(diff>0))==truth['regions']
            assert abs(truth['gain']-totals[0]+totals[15])<1e-11
            row=dict(bpb=totals[15],gain=totals[0]-totals[15],regions_lower=int(sum(diff>0)),attribution=a.tolist(),
                     increment_in_order=[totals[2**j-1]-totals[2**(j+1)-1] for j in range(4)])
            out[arm][k]=row
            print(arm,k,row,flush=True)
    assert max(peak.values())<1e-10
    print(peak)
    o=dict(source_sha256=sha(source),peak_errors=peak,scores_checked=128,gains_checked=320,arms=out)
    (HERE/'TABLE_TRANSFER.json').write_text(json.dumps(o,indent=2,allow_nan=False)+'\n')

