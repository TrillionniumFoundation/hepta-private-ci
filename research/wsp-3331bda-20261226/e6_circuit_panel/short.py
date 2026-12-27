"""Separate outlier detection rank from hidden function approximation."""
from reduced import *

TAKE=460219810
TEST=713650019
SHIFT=203
OPTIONS={'small82':(82,79,24,True),'small84':(84,81,24,True),'small85':(85,82,24,True),
         'small86':(86,82,24,True),'small88':(88,82,24,True),'full88':(88,84,24,True),
         'morebits':(86,82,28,True),'unselected':(86,82,24,False)}


def manifest_short():
    return dict(previous=protocol(),choices=OPTIONS,seeds=[TAKE,TEST,SHIFT],
        files={f:sha256((AREA/f).read_bytes()).hexdigest()
               for f in ('sealed.json','WEAK.md','reduced.py','short.py')})


def initial(ref,index,q,bits,r):
    x=columns(ref,q)[1]
    y,kept,bad=log_front(ref,q,x,index,bits)
    theta,j=decode_front(x[kept][:,KEEP],y,bits)['ridge']
    if abs(theta).max()>2.:return None,'coefficient over 2',None
    try:guard=Surrogate(x[kept],r)
    except ArithmeticError as err:return None,str(err),None
    for cut in (r,76,72,68):
        if cut==r:detector=guard
        else:
            # The left-inverse approximation will remain at rank r.
            # Only the exclusion test may use a different subspace.
            detector=Surrogate.__new__(Surrogate)
            detector.mass=guard.mass
            detector.h=guard.h
            U=np.linalg.svd(x[kept][:,KEEP],full_matrices=True)[0]
            detector.P=dyadic(U[:,cut:]@U[:,cut:].T)
            if (np.diag(detector.P)<=0).any():continue
            detector.residual=abs(detector.P@detector.h).sum(axis=1)
        if detector.intervals(y,theta,j,bits):break
    else:return None,'gross error unresolved',None
    validate_front(ref,x[kept],y,bits)
    assert np.array_equal(j,bad)
    return restore(ref,theta),(guard,x[kept],y,theta,j,bits),cut


def case(ref,index,q,r,bits,active,seed,held):
    front,info,cut=initial(ref,index,q,bits,r)
    m=len(q)
    row=dict(accepted=False,scalars=m*48,count=m)
    if front is None:
        row.update(reason=info)
        return row,None,None
    controls0=assemble(front,q,seed,adaptive=active)
    obs=output(ref,index,controls0)
    row.update(detector=cut,count=156,scalars=m*48+208,
               controls=sha256(canonical(controls0)).hexdigest())
    sensor=Compact(*info)
    model=head(front,obs)
    t=trace(held,model)
    p=proof(sensor,obs,t)
    if p is None:
        row.update(reason='empty readout')
        return row,model,model
    row.update(initial=summary(t,p['points']),max_extra=float(sensor.budget(t.x).max()),
               hypotheses=p['sizes'])
    frames=output_frames(sensor,obs)
    bases=plausible(frames,obs)
    revised,detail=retry(obs,frames,bases,auditor_reader(ref,obs,4192+index))
    row['query']=detail
    if revised is None:
        row.update(reason='unresolved query',scalars=m*48+209)
        return row,model,model
    fitted=model;u=t;cert=p
    if detail is not None:
        row['scalars']+=1
        fitted,_=baselines(obs,revised,front)
        u=trace(held,fitted)
        cert=certify_again(u,proof(sensor,obs,u),revised,sensor)
    gap,alt=cert['points']
    g,appeals=localized(u,gap,cert['lo'],cert['hi'],info,sensor,revised)
    row.update(accepted=bool(min(g)>1.e-10),pair=appeals,final=summary(u,(g,alt)))
    audit(t,p,ref)
    exact=audit(u,cert,ref)
    assert (g<=exact[0]+1.e-12).all()
    row['tested']=len(u.x)
    row['digest']=sha256(canonical(fitted['network'])).hexdigest()
    return row,model,fitted


def previous(cfg):
    q=first(cfg,SOURCE)[:88]
    held=worlds.sample(HOLD,96,'panel-independent')
    row,_,_=case(cfg,JITTER,q,84,24,True,SOURCE,held)
    return row


def main():
    if sys.argv[1:]==['seal']:
        write('short_seal.json',manifest_short());return
    assert sys.argv[1:]==['confirm']
    assert canonical(manifest_short())+b'\n'==(AREA/'short_seal.json').read_bytes()
    cfg=make_parent(0)[0]
    held=worlds.sample(TEST,96,'compact-independent')
    probes0={(m,r):controls(cfg,TAKE,m,r)for m,r in sorted(set(v[:2]for v in OPTIONS.values()))}
    details={};scores={}
    for index,k in enumerate(NAMES):
        ref=make_parent(index)[0]
        raw=defect(ref,index)
        payload=sim.encode(raw)
        cases={'healthy':ref,'retained':raw}
        log={}
        for tag,(m,r,b,a)in OPTIONS.items():
            q=probes0[m,r]
            row,model,pick=case(ref,SHIFT+index,q,r,b,a,TAKE,held)
            log[tag]=row
            cases[tag+'/point']=model or raw
            cases[tag+'/candidate']=pick or raw
            cases[tag+'/guarded']=pick if row['accepted']else raw
            print(index,tag,row.get('initial',{}).get('worlds'),row.get('final',{}).get('worlds'),flush=True)
        metrics=evaluate(cases,held)
        assert sim.encode(reload_cfg(raw))==payload
        for tag in OPTIONS:
            if log[tag]['accepted']:assert metrics[tag+'/guarded']['plans']==0
            else:assert metrics[tag+'/guarded']==metrics['retained']
        details[k]=log;scores[k]=metrics
        write('short_'+k+'.json',dict(metrics=metrics,detail=log))
    summary={}
    for tag in OPTIONS:
        group=[z[tag]for z in details.values()]
        summary[tag]=dict(accepted=sum(t['accepted']for t in group),
            initial=sum(t.get('initial',{}).get('worlds',0)for t in group),
            passed=sum(t.get('final',{}).get('worlds',0)for t in group),
            fitted=sum('initial'in t for t in group),repeats=sum(t.get('query')is not None for t in group),
            local=sum(len(t.get('pair',[]))for t in group),scalars=[t['scalars']for t in group])
    metrics={}
    for label in next(iter(scores.values())):
        batch=[s[label]for s in scores.values()]
        avg={k:float(np.mean([r[k]for r in batch]))for k in batch[0]}
        avg['plans']=sum(r['plans']for r in batch)
        metrics[label]=avg
    write('short.json',dict(results=summary,metrics=metrics,old=previous(cfg),
        panel=sha256(canonical(held)).hexdigest()))


if __name__=='__main__':main()
