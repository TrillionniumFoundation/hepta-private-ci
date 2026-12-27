"""Three-stage lock. No evaluator invoked before all routes are bound."""
from shared import (TRAIN,TEST,record,load,digest,tag,sample,sys,clock,HERE,ROOT,
                   F,MODEL,worlds,encoded,CLEAN)
from route import Registry,run_panel
from finite import N
from library import N as FIT,schedule
import platform
import numpy as np
import scipy

def lock():
    files=['PROTOCOL.md','shared.py','library.py','route.py','finite.py','score.py','study.py']
    deps=['e6_dominance/scene.py','e6_dominance/bounds.py','e6_schedule/task.py',
         'e6_schedule/native.py','e6_schedule/schedule_scoring.py','actuation_e6/policy.py',
         'actuation_e6/certificate.py','innovation_e6/edits.py','neuron_evidence/experiment.py']
    return dict(train=TRAIN,test=TEST,fit=FIT,n=N,source={p:digest(HERE/p) for p in files},
          prior={p:digest(ROOT/p) for p in deps},bank=digest(HERE/'bank.json'),
          costs=digest(HERE/'build_cost.json'))

def signature(items):
    return {tag({k:p[k] for k in worlds.DOMAIN}) for p in items}

def experiment(mode,develop=0):
    if mode=='freeze':
        bank,times=schedule()
        print(record('bank.json',bank,mode),record('build_cost.json',times,mode))
        print(record('lock.json',lock(),mode),flush=True)
        return
    if mode=='dev':
        bank,times=schedule()
        panel=sample(TRAIN,develop)
        env='development'
    else:
        assert mode in ('run','verify')
        env=record('lock.json',lock(),'verify')
        bank=load('bank.json')
        assert tag(schedule()[0])==tag(bank)
        panel=sample(TEST,N)
        for label in panel:
            sig=signature(panel[label])
            assert len(sig)==N
            for n in (64,128,512):
                assert not sig&signature(sample(TRAIN,n)[label])
            for seed in (773019152,64903751821,2012179127):
                assert not sig&signature(sample(seed,N)[label])
    actors=Registry(bank)
    chosen={}
    decisions={}
    cpu={}
    for label,p in panel.items():
        started=clock()
        tasks,info,cost=run_panel(p,actors)
        actors.verify(bank)
        decisions[label]=record('choices_'+label+'.json',info,mode)
        chosen[label]=tasks
        cost['all']=(clock()-started)/1.e9
        cpu[label]=cost
        print(label,info['counts'],cost,flush=True)
    sealed=record('sealed.json',dict(env=env,choices=decisions),mode)
    print('sealed',sealed,flush=True)
    from score import both_laws,floor,analyze
    results=dict(sealed=sealed,domains={},software=[platform.python_version(),np.__version__,scipy.__version__])
    laws=both_laws()
    for label,p in panel.items():
        rows=chosen[label]
        quote,low=floor(rows)
        audit=results['domains'][label]=dict(lower=low,
                   guards=record('d_'+label+'_guard.json',quote,mode),scores={})
        for name,law in laws:
            started=clock()
            book,per_world=analyze(p,rows,law)
            book['series']=record('d_'+label+'_'+name+'.json',per_world,mode)
            audit['scores'][name]=book
            cpu[label]['score_'+name]=(clock()-started)/1.e9
            a=book['finite']
            print(label,name,[float(F(a[k])) for k in ('mean','CVaR95','calls','J')],a['population'],flush=True)
    assert encoded(MODEL)==CLEAN
    if mode=='verify':
        cpu=load('timing.json')
    results['timing']=record('timing.json',cpu,mode)
    print(record('scores.json',results,mode))

if __name__=='__main__':
    experiment(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 0)
