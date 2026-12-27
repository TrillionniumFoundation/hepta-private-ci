"""Run the fixed fresh panels. Standard output is the reproducible result."""
from reduced import (tag,digest,HERE,PREV,sys,np,json,Counter,F,EPS,worlds,plan,
                     serial,singleton,enumerate_tapes,exposures)
from dynamic import audit
from writer import emit,compile_target,impossible,compile_one
from robust import compare,plan_lp
from inspect_gain import evaluate
from task import context,codec,E6
from concurrent.futures import ProcessPoolExecutor

SEED=518620944331
N=2048
PREVIOUS=((173459841,512),(86540219,24),(64903751821,2048),(7492016331,1024))
METHODS=('direct','hard','bp')
FILES=('PROTOCOL.md','CONFIRM.md','reduced.py','writer.py','dynamic.py','inspect_gain.py',
       'confirm.py','../e6_schedule/task.py','../e6_schedule/native.py','../e6_schedule/hard.py',
       '../e6_schedule/tape.py','../e6_schedule/robust.py','../e6_schedule/ahead.py',
       '../e6_schedule/schedule_scoring.py','../e6_schedule/planner.py')


def hashes():
    return {f:digest(HERE/f) for f in FILES}


def panels():
    standard=worlds.sample(SEED,N,'multiread')
    cheap=[dict(p,latency_price=.005,read_price=[.01]*6,read_delay=[1]*6,repair_price=.01)
           for p in standard[:N//2]]
    clean=[dict(p,failure_probability=0.) for p in cheap]
    return dict(standard=standard,cheap=cheap,clean=clean)


def short(p,t):
    return [dict(events=sorted(x.items()),q=int(r.q),bill=float(r.fee),
                 actions=''.join(map(str,(a for a,z in r.path)))) for r,x,n in exposures(p,t)]


def detail(p,arms,records,c):
    some=arms['one']!=arms['reduced']
    c['changed']+=int(some)
    c['r_random']+=int(len(records)>1)
    c['r_one']+=int(arms['old']!=arms['one'])
    c['multi']+=int(any(k>=2 for k,*rest in records))
    c['f0']+=int(not p['failure_probability'])
    c['components']+=len(records)
    c['early']+=int(arms['old']!=arms['e6'])
    receipts=[]
    lows=[]
    highs=[]
    example=[]
    for (w,t),(v,a),(u,b),rec in zip(arms['old'],arms['one'],arms['reduced'],records,strict=True):
        k,d,y,stats,lo,hi=rec
        assert w==v==u
        p0=c['positive_tables']
        n0=c['full_tables']
        assert (k,d)==audit(p,t,y,c)
        if k>=2:
            c['multi_positive_tables']+=c['positive_tables']-p0
            c['multi_tables']+=c['full_tables']-n0
        c[f'joint_{k}_{d}']+=1
        c['more_than_budget']+=int(k>3)
        c['adaptive']+=int(k>d)
        if k>=2:
            assert a==t and d>=2
            c['censored']+=int(0<hi<EPS)
        if a==b:
            lows.append(F(0))
            highs.append(F(0))
            continue
        assert lo==enumerate_tapes(p,a,b)[0]
        lows.append(lo*w)
        highs.append(hi*w)
        c['added']+=1
        c['added_support_'+str(k)]+=1
        c['added_adaptive']+=int(k>d)
        c['added_more_than_budget']+=int(k>3)
        c['added_zero_failure']+=int(not p['failure_probability'])
        c['added_saves_calls']+=int(any(x.n>z.n for x,z,n in stats))
        c['added_saves_reads']+=int(any(n>0 for x,z,n in stats))
        c['added_every_read']+=int(all(n>0 for x,z,n in stats))
        c['read_removed_before_last']+=int(any(
            min(set(x.ticks)-set(z.ticks),default=7)<max(z.ticks,default=0)
            for x,z,n in stats))
        c['repair_saving']+=int(any(sum(g==3 for g,e in x.path)>
                                      sum(g==3 for g,e in z.path) for x,z,n in stats))
        catalog={}
        for mode in ('B','Q','bias'):
            dz,r=compile_target(p,b,mode=mode)
            c[mode+'_ok']+=int(dz is not None)
            if mode!='bias':
                no=impossible(p,b,mode)
                assert not no or dz is None
                c[mode+'_obstruction']+=int(no)
            catalog[mode]=r
        dz,r=compile_one(p,b,'direct')
        c['all_states_ok']+=int(dz is not None)
        catalog['all_states']=r
        receipts.append(catalog)
        example.append(dict(essential=k,depth=d,one=short(p,a),reduced=short(p,b)))
    lo=sum(lows,F(0))
    hi=sum(highs,F(0))
    conditional=F(0)
    overlap={}
    if some:
        bound=compare(p,arms['one'],arms['reduced'])
        assert min(bound)>=0 and bound[-1]>0
        conditional=bound[-1]
        assert conditional>=lo
        c['all']+=int(lo>=EPS)
        c['independent_of_sensor']+=int(lo>=EPS and not c['f0'])
        # Only compare the previous LP to R when R and T have the same traces.
        if arms['one']==arms['old']:
            branches=arms['old']
            parent=tuple(row._replace(q=sum(w*t[j].q for w,t in branches))
                         for j,row in enumerate(branches[0][1]))
            prior={}
            _,blend=plan_lp(p,parent,Counter(),prior)
            c['tested_lp']+=1
            c['lp_gain']+=int(blend is not None)
            c['lp_certified_flat']+=int(prior.get('upper',F(1))<EPS)
            c['lp_certified_weaker']+=int(prior.get('upper',F(1))<conditional)
            overlap=dict(bound=str(prior.get('upper')),gain=str(blend[1][-1] if blend else 0))
    return (lo,hi,conditional),receipts,example,overlap


def world(p):
    plans,records=plan(p)
    c=Counter()
    bounds,diagnosis,example,overlap=detail(p,plans,records,c)
    notes={}
    changed=c['changed']
    for key in METHODS:
        job,rows=emit(p,plans,key)
        used=job.fallback
        c[key+'_full']+=int(used=='reduced')
        c[key+'_new']+=int(used=='reduced' and changed)
        c[key+'_one']+=int(used=='one')
        c[key+'_e6']+=int(used=='e6')
        assert job.receipt==tag(serial(plans[used]))
        notes[key]=rows
        plans[key]=plans[used]
    fingerprint=tag([p,{k:serial(v) for k,v in plans.items()},dict(c),notes,diagnosis,
                     list(map(str,bounds)),overlap])
    return plans,c,bounds,notes,fingerprint,example,overlap


def summarize(numbers):
    if not numbers:
        return {}
    return dict(n=len(numbers),mean=float(np.mean(numbers)),min=float(min(numbers)),max=float(max(numbers)))


def process(rows,executor):
    counts=Counter()
    notes={k:[] for k in METHODS}
    signatures=[]
    executions=[]
    bounds=[]
    failures={k:[] for k in METHODS}
    examples={}
    improvements=[]
    for i,(plans,c,b,logs,seal,example,overlap) in enumerate(executor.map(world,rows,chunksize=4)):
        counts.update(c)
        signatures.append(seal)
        executions.append(plans)
        bounds.append(b)
        if c['changed']:
            improvements.append(i)
            which='all' if c['all'] else 'part'
            if which not in examples:
                examples[which]=dict(index=i,low=float(b[0]),high=float(b[1]),
                                     conditional=float(b[2]),old_lp=overlap,trees=example)
        for key in METHODS:
            for item in logs[key]:
                notes[key].append(item)
                if not item['passed']:
                    counts[key+'_target_failures']+=1
                    if len(failures[key])<6:
                        z=item['details']
                        failures[key].append(dict(index=i,stage=item['candidate'],
                                                  reason=z['reason'],uncut=z.get('uncut')))
        if (i+1)%256==0:
            print(i+1,'of',len(rows),'changed',counts['changed'],file=sys.stderr,flush=True)
    stats={}
    for k in METHODS:
        receipts=notes[k]
        accepted=[item['details'] for item in receipts if item['passed']]
        stats[k]=dict(targets=len(receipts),passed=len(accepted),
                      gradients=summarize([x['details']['calls'] for x in receipts if 'calls' in x['details']]),
                      n_alternate=sum(int(z['extra']) for z in accepted),
                      verified_nodes=sum(z['nodes'] for z in accepted),
                      gap=summarize([z['gap'] for z in accepted]),
                      l2=summarize([z['l2'] for z in accepted]),failures=failures[k])
    scale=10**14
    span={key:float(sum(v,F(0))*scale//len(rows)/scale)
          for key,v in zip(('all_tape','best_tape','sensor'),zip(*bounds),strict=True)}
    assert counts['dp_calls'] and counts['components']==sum(
        v for k,v in counts.items() if k.startswith('joint_'))
    return executions,dict(n=len(rows),counts=dict(counts),seal=tag(signatures),improvements=improvements,
                           lower_floor14=span,compiler=stats,examples=examples)


def main():
    pins=hashes()
    assert pins==json.loads((HERE/'frozen.json').read_bytes())
    kept=('duration','drive','reliability','prior_distance')
    def identity(p):
        return tag([p[k] for k in kept])
    def full(p):
        return tag([p[k] for k in sorted(worlds.DOMAIN)])
    previous=[p for seed,n in PREVIOUS for p in worlds.sample(seed,n,'older')]
    old=set(map(identity,previous))
    all_old=set(map(full,previous))
    groups=panels()
    reports={}
    policy={}
    with ProcessPoolExecutor(max_workers=2) as executor:
        for name,rows in groups.items():
            print(name,file=sys.stderr,flush=True)
            policy[name],reports[name]=process(rows,executor)
            reports[name].update(repeated_fields=len(rows)-len(set(map(identity,rows))-old),
                                 repeated_full=len(rows)-len(set(map(full,rows))-all_old))
    seal=tag([pins,reports])
    print('seal',seal,file=sys.stderr,flush=True)
    from experiment import OWN,E6 as archive
    other=context.load_independent(codec.decode(archive)['nominal_raw'],31)
    boot={}
    for name,rows in groups.items():
        n=len(rows)
        if n not in boot:
            boot[n]=np.random.default_rng(SEED+1).multinomial(n,np.full(n,1/n),size=1024)/n
        for k,law in [('learned',OWN),('independent',other)]:
            reports[name][k]=evaluate(rows,law,policy[name],boot[n])
    return dict(seed=SEED,e6=E6,pins=pins,seal=seal,panels=reports)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,separators=(',',':'),allow_nan=False))
