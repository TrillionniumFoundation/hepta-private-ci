import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import hashlib,json,math,sys,time,resource,gzip
from pathlib import Path
from dataclasses import asdict,replace
import numpy as np
from hepta_cells.improvement_program import Program,apply_program,predicted
from hepta_cells.subspace_retention import learned_prior,fit_new_context
from hepta_cells.retention import MacBudget

DIR=Path(__file__).resolve().parent
PLAN=json.loads((DIR/'CROSS_PLAN.json').read_bytes())
ACTIONS=['keep','shared8','shared12','private8','private12','halve_development','quarter_development','damp_private']
BASES=[Program(),Program(residual_threshold=.2,development_rows=32)]
LAM=PLAN['lambda']
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def rng_for(*keys):return np.random.default_rng(int.from_bytes(hashlib.sha256(canonical(list(keys))).digest()[:8],'big'))
def modify(base,a):
    if a=='keep':return base
    if a in ('shared8','shared12'):return replace(base,shared_rows=int(a[6:]))
    if a in ('private8','private12'):return replace(base,private_rows=int(a[7:]))
    if a in ('halve_development','quarter_development'):
        return replace(base,development_rows=base.development_rows//(2 if a=='halve_development' else 4))
    if a=='damp_private':return replace(base,private_scale=.75)
    raise ValueError(a)

def sample(r,n,d,family):
    if family=='laplace':return r.laplace(size=(n,d))/np.sqrt(2.)
    if family=='bounded_uniform':return r.uniform(-np.sqrt(3.),np.sqrt(3.),size=(n,d))
    x=r.normal(size=(n,d))
    if family=='gaussian':return x
    if family=='gaussian_ma':
        old=x.copy();x[:,1:]=.6*old[:,:-1]+.8*old[:,1:];return x
    if family=='block_ar':
        for j in range(1,d):
            if j%8:x[:,j]=.85*x[:,j-1]+np.sqrt(1-.85**2)*x[:,j]
        return x
    raise ValueError(family)

def create(part,seed,fam,residual):
    d=64
    axis,_=np.linalg.qr(rng_for('law',part,seed).normal(size=(d,3)))
    law=(axis[:,0:1],axis[:,1:2],np.sqrt(1-residual**2)*(axis[:,0:1]+axis[:,1:2])/np.sqrt(2.)+residual*axis[:,2:3])
    def data(task,n,role):
        r=rng_for('panel',part,seed,fam,residual,task,role)
        x=sample(r,n,d,fam);clean=x@law[task];y=clean+r.normal(0,.1,clean.shape);return x,y
    old={'A0':data(0,128,'old'), 'A1':data(1,128,'old')}
    budget=MacBudget(2000000);prior,_=learned_prior(old,seed,budget)
    train=data(2,16,'inner-train');dev=data(2,128,'inner-dev')
    return dict(id=[part,seed,fam,residual],initial=prior,init_mac=budget.used,train=train,dev=dev,
        evaluate=lambda:data(2,256,'independent-score'))

def cases(part):
    seeds=PLAN['seeds'][part]
    for i,seed in enumerate(seeds):
        fams=PLAN['confirm_families'] if part=='confirm' else [PLAN['meta_families'][i%2]]
        for fam in fams:
            for residual in PLAN['residuals'][part]:
                yield create(part,seed,fam,residual)

def observe(case):
    x,y=case['train'];budget=MacBudget(2000000)
    m,_=fit_new_context(case['initial'],'B',x,y,budget,organization='shared')
    p=predicted(m,'B',x,budget,kind='training')
    return float(np.mean((y-p)**2)),budget.used

def adapt(case,p):
    budget=MacBudget(2000000)
    initial=case['initial'];before=initial.digest
    m,proposals,r=apply_program(initial,case['train'],case['dev'],p,budget,parameter_price=.0001)
    assert initial.digest==before and all(x.parameters<=200 for _,x in proposals)
    return dict(model=m,adapt=budget.used,proposal_count=len(proposals),digest=m.digest,initial=initial.digest,organization=r['selected_organization'])

def score(fit,x,y):
    ev=MacBudget(2000000);pred=predicted(fit['model'],'B',x,ev,kind='validation')
    return float(np.mean((pred-y)**2)),ev.used,sha(np.ascontiguousarray(pred.astype('<f8')).tobytes())

def metatable(part):
    table=[];init=0;feature=0;adapt_macs=0;outer=0;proposals=0
    for c in cases(part):
        init+=c['init_mac'];v,feat=observe(c);feature+=feat
        # Fit all candidates before generating independent scoring observations for this case.
        fitted=[[adapt(c,modify(b,a)) for a in ACTIONS] for b in BASES]
        x,y=c['evaluate']();ids=c['id']
        for bi,group in enumerate(fitted):
            opts=[]
            for a,f in zip(ACTIONS,group):
                loss,e,ph=score(f,x,y);adapt_macs+=f['adapt'];outer+=e;proposals+=f['proposal_count']
                opts.append([a,loss,f['adapt'],f['digest'],ph,f['proposal_count'],e])
            table.append(dict(case=ids,base=bi,initial=c['initial'].digest,probe=v,probe_mac=feat,options=opts))
    return table,dict(init_mac=init,feature_mac=feature,adaptation_mac=adapt_macs,outer_mac=outer,proposals=proposals,
                      case_action_fits=sum(len(r['options']) for r in table),initial_priors=len(table)//2)

def choose_actions(train,threshold):
    rule={}
    for base in (0,1):
        rows=[r for r in train if r['base']==base]
        for group in (0,1) if threshold is not None else (0,):
            members=[r for r in rows if threshold is None or int(r['probe']>threshold)==group]
            if not members:members=rows
            val=[]
            for i,a in enumerate(ACTIONS):
                vals=[r['options'][i][1]+LAM*r['options'][i][2] for r in members]
                val.append((float(np.mean(vals)),i,a))
            rule[str(base)+'-'+str(group)]=min(val)[2]
    return dict(threshold=threshold,choices=rule)

def policy_action(rule,bi,probe):
    group=int(probe>rule['threshold']) if rule['threshold'] is not None else 0
    return rule['choices'][str(bi)+'-'+str(group)]

def score_rule(table,rule):
    scores=[]
    for row in table:
        a=policy_action(rule,row['base'],row['probe'])
        op=row['options'][ACTIONS.index(a)]
        scores.append(op[1]+LAM*(op[2]+(row['probe_mac'] if rule['threshold'] is not None else 0)))
    return float(np.mean(scores))

def freeze_meta():
    t,c=time.monotonic_ns(),time.process_time_ns()
    train,tc=metatable('train');valid,vc=metatable('valid')
    policies=[choose_actions(train,th) for th in PLAN['thresholds']]
    vals=[score_rule(valid,p) for p in policies]
    ix=min(range(len(vals)),key=lambda i:(vals[i],i))
    seal={'kind':'inherited finite proposal policy','rules':policies,'validation':vals,'selected':ix,
          'training_cost':tc,'validation_cost':vc,'solver_base_digests':[p.digest for p in BASES],
          'train_rows':train,'valid_rows':valid,'confirmation_generated':False,'plan':sha((DIR/'CROSS_PLAN.json').read_bytes())}
    seal.update(time_ns=time.monotonic_ns()-t,cpu_ns=time.process_time_ns()-c,python=sys.version,numpy=np.__version__)
    return seal

def confirm():
    raw=Path('generator-checkpoint.json').read_bytes();seal=json.loads(raw)
    assert set(seal)=={'rules','selected','independent_rule','training_checkpoint_sha256','plan','confirmation_generated'} and not seal['confirmation_generated']
    assert seal['plan']==sha((DIR/'CROSS_PLAN.json').read_bytes())
    rules=seal['rules'];idx=seal['selected'];rows=[];init=0
    for case in cases('confirm'):
        init+=case['init_mac'];fitted=[];probes=0
        for bi,base in enumerate(BASES):
            for role in ['identity','first_mutation','trained_global','trained_point2','validated_generator','ordinary_table']:
                use_rule=rules[0] if role=='trained_global' else rules[2] if role=='trained_point2' else rules[idx]
                needs_probe=role not in ('identity','first_mutation') and use_rule['threshold'] is not None
                value,charge=observe(case) if needs_probe else (0.,0);probes+=int(needs_probe)
                if role=='identity':a='keep'
                elif role=='first_mutation':a='shared8'
                elif role=='ordinary_table':
                    # Independent reducer learns the selected function from raw training and validation tables.
                    # The caller receives only the sealed independently computed rule and panel observations.
                    rule=seal['independent_rule']
                    branch=int(value>rule['threshold']) if rule['threshold'] is not None else 0
                    a=rule['choices'][str(bi)+'-'+str(branch)]
                else:a=policy_action(use_rule,bi,value)
                fit=adapt(case,modify(base,a));fitted.append((bi,role,a,fit,charge,probes))
        x,y=case['evaluate']()
        for bi,role,a,f,probe_mac,_ in fitted:
            error,e,digest=score(f,x,y);rows.append({'case':case['id'],'base':bi,'role':role,'action':a,
               'mse':error,'mac':f['adapt']+probe_mac,'adapt':f['adapt'],'probe_mac':probe_mac,'evaluation_mac':e,
               'model':f['digest'],'prediction':digest,'proposal_count':f['proposal_count'],'initial':f['initial']})
    assert len(rows)==864
    return dict(rows=rows,checkpoint_sha256=sha(raw),initialization_mac=init,source_scope='12 new seed groups, each across two residuals and three new generator families; one independent assessment sample array per case shared among arms; each arm physically fits its chosen policy from the same prior.')

def independently_reduce(seal):
    import statistics
    train=seal['train_rows'];valid=seal['valid_rows']
    ranked=[]
    for t in PLAN['thresholds']:
        parts={}
        for i in (0,1):
            whole=[r for r in train if r['base']==i]
            groups=[0] if t is None else [0,1]
            for g in groups:
                group=[r for r in whole if t is None or int(r['probe']>t)==g] or whole
                triples=[]
                for a in ACTIONS:
                    measurements=[]
                    for r in group:
                        x=next(x for x in r['options'] if x[0]==a)
                        measurements.append(x[1]+PLAN['lambda']*x[2])
                    triples.append((statistics.fmean(measurements),ACTIONS.index(a),a))
                parts[str(i)+'-'+str(g)]=min(triples)[2]
        scores=[]
        for row in valid:
            g=int(row['probe']>t) if t is not None else 0
            choice=parts[str(row['base'])+'-'+str(g)]
            x=next(x for x in row['options'] if x[0]==choice)
            scores.append(x[1]+PLAN['lambda']*(x[2]+(row['probe_mac'] if t is not None else 0)))
        ranked.append((statistics.fmean(scores),len(ranked),dict(choices=parts,threshold=t)))
    return min(ranked,key=lambda e:(e[0],e[1]))[2]

def entry(phase):
    import traceback,platform
    started,cpu=time.monotonic_ns(),time.process_time_ns()
    obj=dict(phase=phase,passed=False)
    try:
        if phase=='methods':
            meta=freeze_meta();ind=independently_reduce(meta)
            assert ind==meta['rules'][meta['selected']]
            subset={k:meta[k] for k in ('rules','selected','plan','confirmation_generated')}
            subset.update(independent_rule=ind,training_checkpoint_sha256=sha(canonical(meta)))
            deploy=canonical(subset)
            with Path('deployment.json').open('xb') as f:f.write(deploy)
            obj.update(measurements=meta,deployment=subset,deployment_sha256=sha(deploy))
        else:
            assert phase=='confirm';obj.update(measurements=confirm())
        obj['passed']=True
    except BaseException:obj['failure']=traceback.format_exc(limit=15)
    obj.update(wall_ns=time.monotonic_ns()-started,cpu_ns=time.process_time_ns()-cpu,maxrss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               python=sys.version,executable=sys.executable,numpy=np.__version__,implementation=platform.python_implementation(),plan_sha256=sha((DIR/'CROSS_PLAN.json').read_bytes()))
    data=gzip.compress(canonical(obj),compresslevel=9,mtime=0)
    if len(data)>384*1024:raise ValueError('frozen artifact bound')
    with Path('cross-'+phase+'.json.gz').open('xb') as f:f.write(data)
    print(json.dumps(dict(phase=phase,passed=obj['passed'],sha256=sha(data),bytes=len(data))),flush=True)
    return int(not obj['passed'])

if __name__=='__main__':sys.exit(entry(sys.argv[1]))
