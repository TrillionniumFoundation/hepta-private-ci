"""Frozen study and end-to-end replay. All edited model files remain in memory."""
from fixtures import *
from inverse import build,solve
from evaluation import evaluate
from witness import identify
from collections import defaultdict
import tempfile

FILES=('base.py','fixtures.py','kernel.cpp','inverse.py','evaluation.py','witness.py',
       'run_trial.py','PROTOCOL.md','ADDENDUM.md','../e6_circuit_blind/decode.py',
       '../e6_circuit_blind/integer.py','../e6_circuit_blind/harness.py',
       '../neuron_evidence/experiment.py','../neuron_evidence/pinned.sha256',
       '../transfer_e6/replay.py','../transfer_e6/symmetry.py')
GATES=('linear','snapped','rerank','rerank_snap')


def seal():
    return dict(files={f:digest(f)for f in FILES},archives=NAMES,seeds=DATA,
             holdout=HOLDOUT,worlds=96,precision=list(LEVELS),primary=BUDGET)


def delta(cfg,ref):
    total=0
    peak=0.
    for a,b in zip(arrays(cfg['network']),arrays(ref['network']),strict=True):
        peak=max(peak,float(np.max(abs(a-b))))
        total+=int(np.count_nonzero(a!=b))
    return dict(peak=peak,different=total)


def constrain(exe,raw,obs):
    # The same diagnostic algorithm is run on the damaged arrays alone.
    return solve(exe,raw['network'],obs,linear=True,rerank=obs.bits==BUDGET)


def one(exe,index,confirm):
    c=cohort(index)
    healthy=c['healthy']
    candidates={'healthy':healthy}
    details={}
    for name,(before,truth)in c['variants'].items():
        raw=reload_cfg(before)
        original=encode(raw)
        cases={}
        for bits in LEVELS if name in SCOPE else (BUDGET,):
            answers,ls,meta=constrain(exe,raw,c['observations'][bits])
            if truth is not None:
                if len(answers)==1:assert answers[0]==truth
                meta.update(exact=len(answers)==1 and answers[0]==truth,
                    snapped=ls['snapped']==truth,bridge_correct=ls['linear'].bridge==truth.bridge)
            cases[str(bits)]=meta
            if bits!=BUDGET:continue
            if len(answers)==1:
                direct=answers[0]
                candidate=reload_cfg(dict(raw,network=amend(raw['network'],direct)))
                meta['proposed']=direct
                meta['accepted']=passes(candidate,c['gate'],c['validation'])
                meta['direct_error']=delta(candidate,healthy)
            else:candidate=raw;meta['accepted']=False
            grid=candidate if meta['accepted'] else raw
            group={'damaged':raw,'grid':grid}
            if truth is not None:
                meta['truth']=truth
                for m in ('head_only','bridge_only'):
                    patch=amend(raw['network'],direct,bridge=m=='bridge_only',head=m=='head_only') if meta['accepted'] else raw['network']
                    group[m]=reload_cfg(dict(raw,network=patch))
                for m,solution in ls.items():
                    trial=reload_cfg(dict(raw,network=amend(raw['network'],solution)))
                    group[m]=trial
                    meta[m+'_stats']=dict(bridge=solution.bridge,
                        exact=solution==truth,validation=passes(trial,c['gate'],c['validation']),
                        **delta(trial,healthy))
            else:
                group['ungated']=candidate
                where=measure(raw,c['plans'])-c['measurements']
                meta['max_signal']=float(np.max(abs(where)))
            for m,cfg in group.items():candidates[name+'/'+m]=cfg
            meta['before']=sha256(original).hexdigest()
            meta['after']=sha256(encode(grid)).hexdigest()
            meta['restored']=encode(reload_cfg(raw))==original
            assert meta['restored']
        details[name]=cases
    rival,witness=identify(exe,healthy)
    candidates['drive_alias']=rival
    info=dict(source=c['checksum'],cases=details,nulls=c['nulls'],witness=witness,
       plan_hash=sha256(canonical(c['plans'])).hexdigest())
    if not confirm:return info,None
    # No held states or task scores until all candidates of this family member
    # have been constructed, reloaded and checked on their allotted records.
    panel=worlds.sample(HOLDOUT,96,'trace-held')
    return info,evaluate(candidates,panel)


def summary(details,scores):
    counts={}
    for bits in LEVELS:
        trials=[obj['cases'][case][str(bits)]for obj in details.values()for case in SCOPE]
        counts[str(bits)]={k:sum(int(x[k])for x in trials)for k in ('exact','snapped','bridge_correct')}
        counts[str(bits)]['multiple']=sum(x['status']=='multiple'for x in trials)
        counts[str(bits)]['empty']=sum(x['status']=='empty'for x in trials)
    stats={}
    for case in (*SCOPE,*OPEN):
        entries=[obj['cases'][case][str(BUDGET)]for obj in details.values()]
        cfg=dict(prior=sum(x['status']=='unique'for x in entries),passed=sum(x['accepted']for x in entries))
        if case in SCOPE:
            for m in GATES:
                cfg[m]=dict(exact=sum(x[m+'_stats']['exact']for x in entries),
                    passed=sum(x[m+'_stats']['validation']for x in entries),
                    max_error=max(x[m+'_stats']['peak']for x in entries))
        stats[case]=cfg
    def comparison(values,base,bad):
        a=[v['J']-r['J']for v,r in zip(values,base,strict=True)]
        b=[v['J']-r['J']for v,r in zip(values,bad,strict=True)]
        return dict(**{k:float(np.mean([v[k]for v in values]))for k in values[0]if k!='plans'},
                    plans=sum(v['plans']for v in values),delta_healthy=float(np.mean(a)),
                    delta_bad=float(np.mean(b)),worst_bad=min(b),best_bad=max(b),
                    improved=sum(x>1.e-10 for x in b),harmed=sum(x< -1.e-10 for x in b))
    references=[s['healthy']for s in scores.values()]
    grouped={'healthy':comparison(references,references,references)}
    for key in next(iter(scores.values())):
        if key=='healthy':continue
        fam=key.split('/')[0]
        old=[s[fam+'/damaged']for s in scores.values()]if '/'in key else references
        values=[s[key]for s in scores.values()]
        grouped[key]=comparison(values,references,old)
        if '/'in key and key.split('/')[1]in GATES:
            gate=key.split('/')[1]+'_stats'
            validated=[val if d['cases'][fam][str(BUDGET)][gate]['validation']else ref
                  for val,ref,d in zip(values,old,details.values(),strict=True)]
            grouped[key+'_guarded']=comparison(validated,references,old)
    return dict(precision=counts,diagnosis=stats,score=grouped)


def save(name,obj):
    data=canonical(obj)+b'\n'
    assert len(data)<90000
    fn=HERE/name
    if fn.exists():assert fn.read_bytes()==data
    else:
        with fn.open('xb')as f:f.write(data)
    print(name,len(data),sha256(data).hexdigest(),flush=True)


def run():
    if sys.argv[1:]==['seal']:
        save('seal.json',seal())
        return
    assert sys.argv[1:]in (['dev'],['confirm'])
    confirm=sys.argv[1]=='confirm'
    if confirm:assert (HERE/'seal.json').read_bytes()==canonical(seal())+b'\n'
    cases={};scores={}
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        exe=build(d)
        for index,label in enumerate(NAMES if confirm else NAMES[:1]):
            info,values=one(exe,index,confirm)
            cases[label]=info;scores[label]=values
            print(label,{k:v[str(BUDGET)]['status']for k,v in info['cases'].items()},flush=True)
    if not confirm:
        print(canonical(cases['e6']['witness']).decode())
        return
    report=summary(cases,scores)
    save('diagnosis.json',cases)
    save('metrics.json',scores)
    save('summary.json',report)

if __name__=='__main__':run()
