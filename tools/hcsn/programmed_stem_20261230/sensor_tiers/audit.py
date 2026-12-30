"""All-key F64 scan of F32 operands, plus exact integer refinement of close winners."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from sensor_tiers import scan as F,bank as B
from digit_pipeline.pipeline import check,tag

EPS=2.**-33
MODES=B.D.MODES


def fixed(v):
    # Every finite binary32 number is an integer multiple of 2^-149.
    out=[]
    for z in v:
        n,d=float(z).as_integer_ratio()
        check((1<<149)%d==0)
        out.append(n*((1<<149)//d))
    return out


def exact_winner(folder,config,q,m,j,nt,est):
    x=fixed(q[j])
    best=[None]*10
    counts=np.array(config['classes'][m])*B.GROUP
    off=sum(B.ROWS[:m])*B.GROUP
    length=int(counts.sum())
    refined=0
    for i in range(nt):
        payload=(folder/B.name(i)).read_bytes()
        check(tag(payload)==config['shards'][i]['sha256'])
        a=np.frombuffer(payload,'<f4').reshape(B.SHAPE)[off:off+length]
        vals=a.astype('f8')@q[j].astype('f8')
        k=0
        for d,n in enumerate(counts):
            for pos in np.flatnonzero(vals[k:k+n]>=est[d]-2*EPS):
                candidate=sum(u*v for u,v in zip(x,fixed(a[k+pos]),strict=True))
                refined+=1
                if best[d] is None or candidate>best[d]:
                    best[d]=candidate
            k+=int(n)
    check(None not in best)
    check(max(abs(c/(1<<298)-s) for c,s in zip(best,est,strict=True))<=EPS)
    order=sorted(range(10),key=lambda i:-best[i])
    gap=best[order[0]]-best[order[1]]
    return dict(denominator_power=298,numerators=list(map(str,best)),rows_refined=refined,
                order=order,winner=order[0] if gap else None,gap=gap/(1<<298))


def check_tier(results,arrays,indices,refs,tier,panels,y,queries,weights,config):
    a,b=arrays
    key=B.SIZES[tier]
    ref=refs[key]
    check(tag(a.tobytes())==ref['score_digest'] and tag(indices[0].tobytes())==ref['key_digest'])
    controls={}
    for name,mat in zip(('f32','f64'),arrays,strict=True):
        verdict,_=F.score(mat,panels,y,F.S.PulseGate())
        if name=='f32':
            check(verdict==ref['panels'])
        controls[name]=[dict(sensors=v['sensors'],matched=v['aligned'],harm=v['harm'],rank=v['rank_digest'],
                             outcomes={k:x['sha256'] for k,x in v['controls'].items()}) for v in verdict]
    margins=np.diff(np.sort(b,axis=-1),axis=-1)
    summary={}
    for m,mode in enumerate(MODES):
        old,new=a[m],b[m]
        f32gap=np.diff(np.sort(old)[:,-2:]).ravel()
        diff=margins[m]
        lead=old.argmax(1)
        target=new.argmax(1)
        inspect=np.flatnonzero((f32gap<1e-6)|(diff.min(1)<=2*EPS)|(lead!=target))
        tests=[]
        for j in inspect:
            exact=exact_winner(weights,config,queries[m],m,int(j),tier,new[j])
            tests.append(dict(index=int(j),f32=int(lead[j]),f64=int(target[j]),truth=int(y[j]),
                f32gap=float(f32gap[j]),f64gap=float(diff[j,-1]),exact=exact))
        summary[mode]=dict(closest_f32=float(f32gap.min()),closest_f64=float(diff[:,-1].min()),
              all_rank_minimum=float(diff.min()),max_abs_error=float(abs(old-new).max()),
              winner_changed=int((lead!=target).sum()),
              class_key_changed=int(np.sum(indices[0][m]!=indices[1][m])),
              rank_or_tie_changed=int(np.sum([F.S.ranked(x)!=F.S.ranked(z) for x,z in zip(old,new,strict=True)])),
              full_rank_certified_by_gap=int(np.sum(diff.min(1)>2*EPS)),
              top_certified_by_gap=int(np.sum(diff[:,-1]>2*EPS)),refined=tests)
    results[key]=dict(summary=summary,decisions=controls,addresses64=tag(indices[1].tobytes()),
                      score64=tag(b.tobytes()),both_leaders_equal_at_all_controls=all(
                      u['outcomes']==v['outcomes'] for u,v in zip(*controls.values(),strict=True)))


def audit(data,weights):
    refs=json.loads((HERE/'RESULTS.json').read_text())['versions']
    config=json.loads((HERE/'BANK.json').read_bytes())
    check(tag((HERE/'BANK.json').read_bytes())=='dfdffc15c1cecb07df6a7a4e93cc2619d9b28aa49b892cdb43c03555322cdf6c')
    panels,_=F.data_panels(data)
    rows=[r for block,_ in panels for r in block]
    y=np.array([x[0] for _,meta in panels for x in meta])
    q=[B.kernel(x) for x in (B.pen_features(np.stack([r.pen for r in rows])/50.-1),
        B.D.optical(np.stack([r.optical for r in rows])),B.D.voice([r.voice for r in rows]))]
    check(len(y)==1700 and max(float(abs(x).max()) for x in q)<1.01)
    shape=(3,len(y),10)
    arrays=[np.full(shape,-np.inf,dtype=t) for t in ('<f4','<f8')]
    indices=[np.full(shape,-1,dtype='i8') for _ in arrays]
    offsets=np.r_[0,np.cumsum(np.array(B.ROWS)*B.GROUP)]
    results={}
    for i,pin in enumerate(config['shards']):
        payload=(weights/B.name(i)).read_bytes()
        check(tag(payload)==pin['sha256'])
        w=np.frombuffer(payload,'<f4').reshape(B.SHAPE)
        check(abs(w).max()<1.01)
        for m,t in enumerate(q):
            start,end=offsets[m:m+2]
            counts=np.array(config['classes'][m])*B.GROUP
            for idx in range(2):
                part=w[start:end]
                h=t@part.T if not idx else t.astype('f8')@part.astype('f8').T
                F.inspect_table(h,arrays[idx][m],counts,i*B.SHAPE[0]+start,indices[idx][m])
                del h
        if i+1 in B.SIZES:
            check_tier(results,arrays,indices,refs,i+1,panels,y,q,weights,config)
            print('certified scan',i+1,file=sys.stderr,flush=True)
    return dict(versions=results,absolute_bound=EPS,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
