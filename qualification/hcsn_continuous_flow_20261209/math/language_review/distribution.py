"""Descriptive novelty decomposition and frozen-alpha full-dictionary transfer."""
from smoothing import prob
from review import build,read,Path,sys,np,json,HERE,sha,by_region

def decompose(X,case,fitted):
    e,b,g=X
    base=e[:,:,4].ravel()
    mask=np.arange(base.size)%64
    q=prob(case,fitted)
    wb=-np.log2(base)
    diff=np.log2(base/q)
    assert max(abs(prob(case,0)-base))<1e-13
    out=dict(targets=base.size,wb4=float(wb.mean()),fitted_bpb=float(-np.log2(q).mean()),
             observed_byte_bin_fractions=(np.bincount(b.ravel(),minlength=6)/len(base)).tolist(),orders={})
    for k,(m,h2,_) in enumerate(case[1],1):
        # Novel follower means the history is known and the actual edge is missing.
        ready=mask>=k-1
        new=ready&(h2>0)&(m==0)
        seen=ready&(h2>0)
        out['orders'][k]=dict(eligible=int(ready.sum()),known_context=int(seen.sum()),
                              context_missing_per_eligible=float(np.count_nonzero(ready&~seen)/np.count_nonzero(ready)),
                              new_follower_per_known=float(np.count_nonzero(new)/np.count_nonzero(seen)))
    groups={'short_prefix':~ready,'missing_context':ready&~seen,'new_follower':new,'seen_edge':seen&~new}
    out['terms']={}
    for name,I in groups.items():
        out['terms'][name]=dict(n=int(I.sum()),fraction=float(I.mean()),baseline_group_bpb=float(wb[I].mean()),
                                alpha_minus_wb_group_bpb=float(diff[I].mean()),
                                alpha_minus_wb_contribution=float(diff[I].sum()/len(base)))
    assert sum(z['n'] for z in out['terms'].values())==len(base)
    assert abs(sum(z['alpha_minus_wb_contribution'] for z in out['terms'].values())-diff.mean())<1e-12
    out['frozen_alpha']=by_region(-np.log(q).reshape(-1,64).sum(axis=1))
    out['wb4_regions']=by_region(-np.log(base).reshape(-1,64).sum(axis=1))['regions']
    out['alpha_minus_wb_bpb']=float(diff.mean())
    out['alpha_better_regions']=int(sum(np.subtract(out['frozen_alpha']['regions'],out['wb4_regions'])<0))
    return out

def summarize(train,pieces,fitted):
    layer={}
    data,_=build(train,pieces,layers=layer)
    return {k:decompose(x,(layer['base'][k],layer['levels'][k]),fitted) for k,x in data.items()}

if __name__=='__main__':
    train,d=read(Path(sys.argv[1]))
    source=HERE/'SMOOTHING.json'
    frozen=json.loads(source.read_bytes())
    s=frozen['log2_alpha']
    prefix=summarize(train,d,s)
    full=summarize(np.concatenate([train,d['cal']]),{k:v for k,v in d.items() if k!='cal'},s)
    check=json.loads((HERE/'EXTENDED.json').read_bytes())['all_train_dictionary']['metrics']
    for k in full:
        assert abs(prefix[k]['fitted_bpb']-frozen[k]['bits_per_byte'])<1e-12
        assert abs(full[k]['wb4']-check[k]['WB_4']['bits_per_byte'])<1e-12
    for k,cases in [('prefix',prefix),('full',full)]:
        for n,r in cases.items():
            print(k,n,r['orders'][4],r['wb4'],r['fitted_bpb'],r['alpha_better_regions'],
                  {q:term['alpha_minus_wb_contribution'] for q,term in r['terms'].items()})
    out=dict(frozen_source_sha256=sha(source),alpha=frozen['alpha'],prefix=prefix,full=full)
    (HERE/'TRANSFER.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

