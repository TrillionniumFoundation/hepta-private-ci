"""New calibration records, full held-out policy trees, untouched outputs."""
from budget import *
from functools import lru_cache

SOURCE=355803909
HOLD=868190837
JITTER=101
GRID={'legacy':(128,24,'legacy'),'forced88':(88,24,'forced'),
      'forced92':(92,24,'forced'),'forced96':(96,24,'forced'),
      'forced112':(112,24,'forced'),'low':(96,20,'forced'),
      'high':(96,28,'forced'),'random':(96,24,'random'),
      'partial88':(88,24,'partial'),'partial92':(92,24,'partial'),
      'partial96':(96,24,'partial')}
FROZEN=['PROTOCOL.md','BLIND.md','lab.py','geometry.py','actions_safe.py',
        'dual.py','judge.py','budget.py','validate.py',
        *('../e6_circuit_input/'+p for p in ('seal.json','real_seal.json','guard.py',
          'envelope.py','rank_input.py','real_front.py','excite.py'))]


def protocol():
    return dict(files={f:sha256((AREA/f).read_bytes()).hexdigest()for f in FROZEN},
                grid=GRID,seed=[SOURCE,HOLD,JITTER],archives=NAMES)


def design_output(front,q,strategy):
    if strategy=='legacy':return probes(SEEDS[0],52)
    if strategy=='partial':
        q=sum(([u for u in q if code(u)==k][:24]for k in (1,2,3)),[])
    return assemble(front,q,SOURCE,adaptive=strategy!='random')


def baselines(obs,bases,front):
    # When pruning leaves one omission in a block, fit that block using the
    # identified rows. Unresolved blocks retain the original point fit.
    point=head(front,obs)
    u=effective(point['network'])
    h=design(front['network'],obs.x)
    chosen=[]
    for k,block in enumerate(bases):
        if len(block)!=1:continue
        y,r=data(obs.y[k],obs.bits,k)
        idx=[i for i in range(51)if np.array_equal(np.delete(y,i),block[0].y)]
        if len(idx)!=1:continue
        sel=np.arange(51)!=idx[0]
        u[k]=np.linalg.lstsq(h[k,sel],y[sel],rcond=None)[0]
        chosen.append([k,idx[0]])
    return reload_cfg(dict(front,network=project(front['network'],u))),chosen


def localized(t,gap,lo,hi,info,sensor,bases):
    out=gap.copy();reports=[]
    if len(bases[1])!=1 or len(bases[2])!=1:return out,reports
    poly=Slice(info)
    for i in np.flatnonzero(gap<=1.e-10)[:4]:
        a=int(t.act[i])
        if a not in (1,2):continue
        rivals=np.flatnonzero(t.legal[i]&(hi[i]>=lo[i,a]-1.e-10))
        if set(rivals)!={1,2}:continue
        bound=pair_gap(poly,sensor.image(t.x[i:i+1]),bases,a)
        others=t.legal[i].copy()
        others[[1,2]]=False
        floor=lo[i,a]-max(hi[i,others])
        out[i]=max(out[i],min(bound,floor))
        reports.append([int(i),float(gap[i]),float(out[i])])
    return out,reports


def do_one(ref,index,front,info,q,strategy,held):
    obslist=design_output(front,q,strategy)
    controls={canonical(x)for x in q}
    controls.update(canonical(x)for rows in obslist for x in rows)
    obs=output(ref,index+JITTER,obslist)
    model=head(front,obs)
    sensor=Projection(*info)
    t=trace(held,model)
    p=proof(sensor,obs,t)
    record=dict(count=len(controls),calibration=sha256(canonical(obslist)).hexdigest(),
                scalars=48*len(q)+208,passed=False)
    if p is None:
        record['reason']='empty output set'
        return model,model,record
    baseline=summary(t,p['points'])
    record.update(initial=baseline,branches=p['sizes'])
    frames=output_frames(sensor,obs)
    bases=plausible(frames,obs)
    # This policy has no access to any evaluation state when choosing
    # a calibration repeat. The reader only gets a group and recorded row.
    revised,detail=retry(obs,frames,bases,auditor_reader(ref,obs,1911+index))
    record['query']=detail
    if revised is None:
        record['reason']='inconsistent repeat'
        return model,model,record
    active=model
    u=t;info2=p
    if detail is not None:
        active,chosen=baselines(obs,revised,front)
        record['fit_rows']=chosen
        u=trace(held,active)
        wide=proof(sensor,obs,u)
        info2=certify_again(u,wide,revised,sensor)
        record['scalars']+=1
    gap,alt=info2['points']
    if strategy=='partial':
        gap,reports=localized(u,gap,info2['lo'],info2['hi'],info,sensor,revised)
        record['pair']=reports
    record['final']=summary(u,(gap,alt))
    record['passed']=bool(np.min(gap)>1.e-10)
    # Evaluate only after all verification decisions, with no feedback.
    audit(t,p,ref)
    actual=audit(u,info2,ref)
    assert np.all(gap<=actual[0]+1.e-12)
    return model,active,record


def all_cases(index,fronts,held):
    ref,pin=make_parent(index)
    raw=defect(ref,index)
    immutable=sim.encode(raw)
    results={'healthy':ref,'retained':raw}
    logs={}
    cache={}
    for key,config in GRID.items():
        n,bits,strategy=config
        q=fronts[key=='legacy'][:n]
        setting=(n,bits)
        if setting not in cache:cache[setting]=initiate(ref,index+JITTER,q,bits)
        front,info=cache[setting]
        if front is None:
            row=dict(reason=info,passed=False,count=n,scalars=n*48)
            model=active=raw
        else:model,active,row=do_one(ref,index,front,info,q,strategy,held)
        row['stored']=sha256(canonical(active['network'])).hexdigest()
        logs[key]=row
        results[key+'/point']=model
        results[key+'/candidate']=active
        results[key+'/guarded']=active if row['passed']else raw
        print(index,key,row.get('initial',{}).get('worlds'),row.get('final',{}).get('worlds'),flush=True)
    metrics=evaluate(results,held)
    assert sim.encode(reload_cfg(raw))==immutable
    for key,row in logs.items():
        if row['passed']:assert metrics[key+'/guarded']['plans']==0
        else:assert metrics[key+'/guarded']==metrics['retained']
    return logs,metrics


def report(logs,scores):
    rows={}
    for key in GRID:
        batch=[entry[key]for entry in logs.values()]
        row=dict(count=[int(t['count'])for t in batch],
            scalars=[int(t['scalars'])for t in batch],
            fit=sum('initial'in t for t in batch),
            accepted=sum(int(t['passed'])for t in batch),
            repeats=sum(t.get('query')is not None for t in batch),
            initial=sum(t.get('initial',{}).get('worlds',0)for t in batch),
            worlds=sum(t.get('final',{}).get('worlds',0)for t in batch),
            pair=sum(len(t.get('pair',[]))for t in batch))
        rows[key]=row
    table={}
    for key in next(iter(scores.values())):
        batch=[v[key]for v in scores.values()]
        item={s:float(np.mean([t[s]for t in batch]))for s in batch[0]}
        item['plans']=sum(t['plans']for t in batch)
        table[key]=item
    return dict(rows=rows,metrics=table)


def main():
    if sys.argv[1:]==['seal']:
        write('sealed.json',protocol());return
    assert sys.argv[1:]==['confirm']
    assert canonical(protocol())+b'\n'==(AREA/'sealed.json').read_bytes()
    cfg=make_parent(0)[0]
    controls=[first(cfg,SOURCE),all_designs(cfg)['early128']]
    held=worlds.sample(HOLD,96,'panel-independent')
    details={};scores={}
    for i,k in enumerate(NAMES):
        d,s=all_cases(i,controls,held)
        details[k]=d;scores[k]=s
        write('new_'+k+'.json',dict(detail=d,metrics=s))
    result=report(details,scores)
    result['controls']=[sha256(canonical(q)).hexdigest()for q in controls]
    result['hold']=sha256(canonical(held)).hexdigest()
    write('new.json',result)


if __name__=='__main__':main()
