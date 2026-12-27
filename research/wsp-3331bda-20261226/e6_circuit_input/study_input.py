"""Controlled archive replay on CPU. No services are switched."""
from cases import *
from scalar import build,infer,record
from dense import audited_truth
from dense_solver import design,fit,project
from directional import supports,certify
from evaluation import evaluate
from witness_input import alias,spoof
from universal import build_switch,switches,universal,absolute_codes,energy_codes,separation,static_check
import tempfile
import harness as sim

FILES=('PROTOCOL.md','ENERGY.md','design.py','identify.py','exact.py','switch.cpp','universal.py',
       'cases.py','scalar.cpp','scalar.py','witness_input.py','study_input.py')
DEPS=('base.py','fixtures.py','evaluation.py','dense.py','dense_solver.py','full_rank.py',
      'directional.py','run_trial.py','witness.py','inverse.py')


def manifest():
    items=(*FILES,*('../e6_circuit_trace/'+f for f in DEPS),
          *('../e6_circuit_blind/'+f for f in ('decode.py','integer.py','harness.py')),
           '../neuron_evidence/experiment.py','../neuron_evidence/pinned.sha256','../transfer_e6/replay.py')
    return dict(files={p:sha256((HERE_I/p).read_bytes()).hexdigest()for p in items},
           seed=[SEED,LAYOUT_SEED,TELEMETRY,CONFIRM],pairs=PAIRS,names=NAMES)


def save(name,doc):
    data=canonical(doc)+b'\n'
    assert len(data)<90000
    file=HERE_I/name
    if file.exists():assert file.read_bytes()==data
    else:
        with file.open('xb')as dest:dest.write(data)
    print(name,len(data),sha256(data).hexdigest(),flush=True)


def basis(net):
    h=joined(net)
    h=h*np.sign(h[:,85:86])
    assert np.all(h[:,85]>0)
    return sha256(np.ascontiguousarray(h[np.argsort(h[:,85])]).tobytes()).hexdigest()


def prove(cfg,p7,p8,folder):
    w=cfg['network']
    x,y=p7[1],p8[1]
    exe=build_switch(folder)
    return dict(basis=basis(w),seven=p7[2],eight=p8[2],static=static_check(w,36),
        before_switch=separation(absolute_codes(w,x,36),x),
        before_damage=separation(energy_codes(w,y,36),y),
        c7=switches(exe,w,x),c8=switches(exe,w,y),all_energy=universal(w,y))


def recover(front,obs,public):
    H=design(front['network'],obs.x)
    res=fit(H,obs)
    if res is None:return None,None
    t,_,radius,_,_=res
    net=project(front['network'],t)
    candidate=reload_cfg(dict(front,network=net))
    if public is None:return candidate,{}
    gate=certify(actor(candidate),CTX,public,radius,supports(H,obs))
    return candidate,dict(min_gap=gate['smallest'],worlds=gate['worlds'],
          tested=gate['states'],unknown=len(gate['unknown']))


def inspect(exe,index,p7,p8,public):
    # No clean archive, output layout ID or injected address is passed into
    # the inverse and candidate gate functions.
    original,pin=make_parent(index)
    swapped,taps,_,_=variant(original,index,'swap')
    observations=controls(original,swapped,index,p7,p8,taps)
    panel=probes(SEEDS[0],52)
    X=inputs(original,panel)
    obs=noisy(X,measure(original,panel,X),SEEDS[1]+index,24)
    y7=emit(original,*p7[:2],taps)[-1]
    y8=emit(original,*p8[:2],taps)[-1]
    samplers={}
    seven={}
    for b in BITS:
        actual,intact=record(y7,index,b)
        answer,s7=infer(exe,swapped['network'],p7[1],actual,sparse=False)
        tested,proof=infer(exe,swapped['network'],p7[1],intact,sparse=False,uniform=True)
        expected=[Patch(PAIRS[index],0,0,0)]
        seven[str(b)]=dict(**observations[b][1],aggregate=answer==expected,
                           unique=proof['solutions'],all_noise=tested==expected)
        samplers[b]=record(y8,index,b)
        assert np.array_equal(samplers[b][0].code,observations[b][0][-1].code)
    modes={}
    candidates={'healthy':original}
    recovered={}
    for mode in (*SCHEMA,*OTHERS):
        bad,_,expect,clean=variant(original,index,mode)
        blob=sim.encode(bad)
        detail={}
        for b in BITS:
            a0,a1=samplers[b]
            active=observations[b][0]
            by_taps,meta=diagnostics(bad,p8[1],active,expect)
            solutions,cost=infer(exe,bad['network'],p8[1],a0)
            proof,stats=infer(exe,bad['network'],p8[1],a1,uniform=True)
            term=solutions[0]if len(solutions)==1 else None
            detail[str(b)]=dict(taps=meta,scalar=cost['solutions'],screened=cost['screened'],
                   uniform=stats['solutions'],correct=bool(expect is not None and term==expect),
                   all_noise=bool(expect is not None and proof==[expect]))
            if expect is not None and term is not None:assert term==expect
        spec=detail['36']
        spec['expected']=expect
        spec['proposed']=term
        spec['same_as_taps']=by_taps==term
        proposed=bad if term is None else reload_cfg(dict(bad,network=apply(bad['network'],term)))
        spec['difference']=inspect_input(proposed['network'],clean['network'])
        if expect is not None and term is not None:assert spec['difference']['quotient']<1.e-13
        if public is not None:
            assumed,_=recover(bad,obs,None)
            spec['assumed_feasible']=assumed is not None
            approved=bad
            if term is not None:
                key=sha256(canonical(proposed['network'])).hexdigest()
                if key not in recovered:recovered[key]=recover(proposed,obs,public)
                candidate,gate=recovered[key]
                spec['margin']=gate
                if candidate is not None and gate['unknown']==0:
                    approved=candidate
                    if expect is not None:audited_truth(clean['network'],design(proposed['network'],obs.x),obs)
            for tag,artifact in [('raw',bad),('front',proposed),('assume',assumed or bad),
                                 ('combined',approved)]:
                candidates[mode+'/'+tag]=artifact
            spec['accepted']=approved is not bad
        spec['retained']=sim.encode(reload_cfg(bad))==blob
        assert spec['retained']
        modes[mode]=detail
    info=dict(source=pin,basis=basis(original['network']),seven=seven,modes=modes)
    if public is None:return info,None,None
    scores=evaluate(candidates,public)
    for mode in SCHEMA:
        if modes[mode]['36']['accepted']:assert scores[mode+'/combined']['plans']==0
    counter=dict(lag=alias(original,p7,p8,public),spoof=spoof(original,p7,p8,panel,public))if not index else None
    return info,scores,counter


def aggregate(details,scores):
    result={}
    for b in map(str,BITS):
        allitems=[d['modes'][m][b]for m in SCHEMA for d in details.values()]
        count=lambda name:sum(r[name]for r in allitems)
        result[b]=dict(taps=sum(r['taps']['match']for r in allitems),correct=count('correct'),
             uniform=count('all_noise'),many=sum(r['scalar']>1 for r in allitems),
             empty=sum(not r['scalar']for r in allitems),
             seven={s:sum(r['seven'][b][s]for r in details.values())
                   for s in ('correct','aggregate','static_ok','all_noise')})
    table={}
    for name in next(iter(scores.values())):
        batch=[z[name]for z in scores.values()]
        table[name]={k:float(np.mean([entry[k]for entry in batch]))for k in batch[0]if k!='plans'}
        table[name]['plans']=sum(t['plans']for t in batch)
    accept={}
    for mode in (*SCHEMA,*OTHERS):
        subset=[d['modes'][mode]['36']for d in details.values()]
        accept[mode]=dict(single=sum(t['scalar']==1 for t in subset),
               accepted=sum(t['accepted']for t in subset),
               assumed=sum(t['assumed_feasible']for t in subset),
               retained=sum(t['retained']for t in subset))
    return dict(precision=result,accept=accept,score=table)


def main():
    if sys.argv[1:]==['seal']:
        save('seal.json',manifest());return
    assert sys.argv[1:]in (['dev'],['confirm'])
    confirm=sys.argv[1]=='confirm'
    if confirm:assert canonical(manifest())+b'\n'==(HERE_I/'seal.json').read_bytes()
    cfg=make_parent(0)[0]
    p7,p8=[choose(cfg,n)for n in (7,8)]
    with tempfile.TemporaryDirectory(dir=HERE_I)as folder:
        exe=build(folder)
        if not confirm:
            trial=inspect(exe,0,p7,p8,None)[0]
            print(trial['seven'])
            print([(k,v['36']['proposed'])for k,v in trial['modes'].items()])
            return
        proof=prove(cfg,p7,p8,folder)
        panel=worlds.sample(CONFIRM,96,'trace-input-held')
        details={};scores={};witness=None
        for index,k in enumerate(NAMES):
            d,y,w=inspect(exe,index,p7,p8,panel)
            assert d['basis']==proof['basis']
            details[k]=d;scores[k]=y
            if w is not None:witness=w
            print(k,[d['modes'][s]['36']['accepted']for s in (*SCHEMA,*OTHERS)],flush=True)
    save('proof.json',dict(**proof,witness=witness))
    save('diagnostics.json',details)
    save('scores.json',scores)
    save('summary.json',aggregate(details,scores))


if __name__=='__main__':main()
