"""Frozen full-MLP paired benchmark on saved and prospective finite DAGs."""
from pathlib import Path
from fractions import Fraction as F
import ast,gzip,hashlib,json,math,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
DEP=HERE.parent/'margin_repair'
sys.path.insert(0,str(DEP))
import margin_common as mc
import exact_graph
import value_core as core
from trace_alias_and_attribution import pub43

def checked(path,identity):
    raw=Path(path).read_bytes()
    assert mc.pin(raw)=={k:identity[k] for k in ('bytes','sha256')},str(path)
    return raw

def family_inputs(expected):
    raw=(HERE/'FAMILY.json').read_bytes();assert mc.pin(raw)['sha256']==expected
    family=json.loads(raw)
    for name,pin in family['source_files'].items():checked(HERE/name,pin)
    models={};nets={}
    for arm,item in family['models'].items():
        raw=checked(HERE/item['file'],item)
        model=json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
        models[arm]=model;nets[arm]={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
    return family,models,nets

def full_forward(net,x,interface):
    hidden=np.tanh(net['w1']@x+net['b1'])
    out=interface.cached_head(net,hidden)
    return mc.out8(out,interface)

def original_actor():
    root=DEP/'pinned_source/pinned'
    old,_=mc.head_programs.selected(root/'legacy_task.py',{'public_features'},set(),dict(np=np))
    public,_=mc.head_programs.selected(root/'joint_task.py',{'public_features'},set(),dict(np=np,legacy_public_features=old['public_features']))
    tree=ast.parse((root/'joint_deploy.py').read_bytes())
    nodes=[n for n in tree.body if getattr(n,'name',None) in ('prior_mass','NumpyPolicy') or isinstance(n,ast.Assign)]
    cls=next(n for n in nodes if isinstance(n,ast.ClassDef));pred=next(n for n in cls.body if getattr(n,'name',None)=='predict')
    assert sum(isinstance(n,ast.MatMult) for n in ast.walk(pred))==2
    ns=dict(np=np,public_features=public['public_features'])
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(root/'joint_deploy.py'),'exec'),ns)
    return ns['NumpyPolicy']

def x85(public,state,massbank):
    return np.r_[np.frombuffer(pub43(public,state),dtype='<f8'),massbank]

def differences(new,old):
    delta=[x-y for x,y in zip(new,old)]
    return dict(root=mc.scalar(delta[0]),positive_states=sum(v>0 for v in delta),
      negative_states=sum(v<0 for v in delta),worst_state=mc.scalar(min(delta)))

def value_q(law,values,i,a):
    if a in (0,4,5):return law['rewards'][i][a]
    return sum((p*(values[j]-fee) for p,j,fee in law['edges'][i][a]),F(0))

def call_q(law,values,i,a):
    if a in (0,4,5):return F(1)
    return 1+sum((p*values[j] for p,j,fee in law['edges'][i][a]),F(0))

def propagation_check(law,actions,new,old,advantage):
    for i,a in enumerate(actions):
        rhs=advantage[i]
        if a not in (0,4,5):rhs+=sum((p*(new[j]-old[j]) for p,j,fee in law['edges'][i][a]),F(0))
        assert new[i]-old[i]==rhs,('policy improvement identity',i)

def eval_world(world,actions,cached_e6=None):
    reports={};details={};counts=dict(canonical_DP=0,legacy_DP=0,binary_PMF=0,
        PMF_equalities=0,improvement_state_equalities=0,occupancy_advantage_equalities=0)
    for lname in mc.LAWS:
        raw=world['raw_laws'][lname];law=core.parse_law(raw,world['states'],world['masks'])
        posterior=[F(float(v)) for v in raw['posterior']]
        canon=exact_graph.posterior_canonical(law,posterior);cache={};details[lname]={}
        for arm,act in actions.items():
            if arm=='e6' and cached_e6 is not None:
                cache[arm]=cached_e6[lname]
                continue
            changed={i for i,(a,b) in enumerate(zip(act,actions['e6'])) if a!=b}
            values,hit,calls,cont=core.evaluate_policy(canon,act,changed)
            legacy=core.evaluate_policy(law,act,changed)[0]
            pmf=exact_graph.complete_pmf(law,posterior,act,changed)
            assert pmf['mean']==values[0] and pmf['calls']==calls[0] and pmf['continuation']==cont[0]
            counts['canonical_DP']+=1;counts['legacy_DP']+=1;counts['binary_PMF']+=1;counts['PMF_equalities']+=1
            cache[arm]=(values,calls,legacy,pmf)
        reports[lname]={};basev,basen,basel,basep=cache['e6']
        for arm,(values,calls,legacy,pmf) in cache.items():
            act=actions[arm]
            au=[value_q(canon,basev,i,a)-basev[i] for i,a in enumerate(act)]
            an=[call_q(canon,basen,i,a)-basen[i] for i,a in enumerate(act)]
            propagation_check(canon,act,values,basev,au);propagation_check(canon,act,calls,basen,an)
            counts['improvement_state_equalities']+=2*len(act)
            assert sum((d*v for d,v in zip(pmf['occupancy'],au)),F(0))==values[0]-basev[0]
            assert sum((d*v for d,v in zip(pmf['occupancy'],an)),F(0))==calls[0]-basen[0]
            counts['occupancy_advantage_equalities']+=2
            reports[lname][arm]=dict(canonical_vs_e6=differences(values,basev),legacy_vs_e6=differences(legacy,basel),
              calls_vs_e6=differences(calls,basen),root_value=mc.scalar(values[0]),calls=mc.scalar(calls[0]),
              root_cvar95=mc.scalar(pmf['cvar95']),cvar95_delta=mc.scalar(pmf['cvar95']-basep['cvar95']),
              fees=mc.scalar(pmf['fees']),negative_one_step_utility_states=sum(v<0 for v in au),
              positive_one_step_call_states=sum(v>0 for v in an),changed_actions=sum(a!=b for a,b in zip(act,actions['e6'])))
            details[lname][arm]=dict(values=list(map(str,values)),calls=list(map(str,calls)),
              utility_advantage=list(map(str,au)),call_advantage=list(map(str,an)),
              occupancy=list(map(str,pmf['occupancy'])),payoff=[dict(payoff=str(v),mass=str(m)) for v,m in sorted(pmf['payoff'].items())])
    return reports,details,counts

def mean_record(values):
    scale=10**12;n=len(values)
    floor_sum=sum(v.numerator*scale//v.denominator for v in values)
    low=F(floor_sum,scale*n);high=low+F(1,scale)
    return dict(display=math.fsum(map(float,values))/n,lower_exact=str(low),upper_exact=str(high))

def aggregates(rows,arms):
    groups={'all':rows}
    for group in sorted({r['group'] for r in rows}):groups[group]=[r for r in rows if r['group']==group]
    for split in sorted({r['split'] for r in rows}):groups['split_'+split]=[r for r in rows if r['split']==split]
    result={}
    for name,chosen in groups.items():
        entry=dict(worlds=len(chosen),arms={})
        for arm in arms:
            entry['arms'][arm]={}
            for law in mc.LAWS:
                data=[r['laws'][law][arm] for r in chosen]
                u=[F(d['canonical_vs_e6']['root']['exact']) for d in data]
                c=[F(d['calls_vs_e6']['root']['exact']) for d in data]
                risk=[F(d['cvar95_delta']['exact']) for d in data]
                entry['arms'][arm][law]=dict(
                    mean_utility_gain=mean_record(u),mean_inclusive_call_delta=mean_record(c),
                    mean_per_world_CVaR95_delta=mean_record(risk),
                    positive_roots=sum(v>0 for v in u),negative_roots=sum(v<0 for v in u),zero_roots=sum(v==0 for v in u),
                    negative_roots_beyond_1e12=sum(v<-F(1,10**12) for v in u),
                    negative_states=sum(d['canonical_vs_e6']['negative_states'] for d in data),
                    call_increase_states=sum(d['calls_vs_e6']['positive_states'] for d in data),
                    worst_root_gain=mc.scalar(min(u)),cvar95_worse_roots=sum(v>0 for v in risk),
                    cvar95_better_roots=sum(v<0 for v in risk),changed_actions=sum(d['changed_actions'] for d in data),
                    negative_one_step_utility_states=sum(d['negative_one_step_utility_states'] for d in data),
                    positive_one_step_call_states=sum(d['positive_one_step_call_states'] for d in data))
        result[name]=entry
    return result
