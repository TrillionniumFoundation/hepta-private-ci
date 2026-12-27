"""Independent rational certificate verifier; no LP solver or Actor imports."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import gzip,json,hashlib,time
start=time.process_time()
import argparse
_parser=argparse.ArgumentParser(description=__doc__)
_parser.add_argument('--evidence-root',type=Path,required=True)
BASE=_parser.parse_args().evidence_root
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(path,sha=None):
    b=path.read_bytes()
    if sha:assert ident(b)['sha256']==sha
    return json.loads(gzip.decompress(b) if path.suffix=='.gz' else b),ident(b)
g,gpin=load(BASE/'occupancy_work/FULL_LEGAL_GRAPH.private.json.gz','8a13139dc52488b466ed451598828fdc3f8babfcbf11e7da8f80eabefd2f6ed7')
report,rpin=load(BASE/'occupancy_work/constrained_reference_v2/RESULT.public.json','0027a3d5c0bb2829a36e77a1c909897391ccc9dfa919391b65014a569d8c85e0')
data,dpin=load(BASE/'occupancy_work/constrained_reference_v2/OCCUPANCY_REFERENCE.private.json.gz','63dd7d0782037ce04785854ab6072be70ce25c5db9c7aca220a6c36f5f2922a1')
assert dpin==report['private_evidence']
old,oldpin=load(BASE/'math_delivery/math_work/full_actor_pmf_v1/TRAIN_PMF.private.json.gz','204014e1f72a43037712a58a09568ffff8ed0e127380c43c23b218f7231a0e71')
def joint(rows):return {(F(x['reward']),x['calls']):F(x['mass']) for x in rows}
def metrics(pmf):
    assert sum(pmf.values(),F())==1 and all(p>0 for p in pmf.values())
    mean=sum((r*p for (r,n),p in pmf.items()),F());calls=sum((n*p for (r,n),p in pmf.items()),F())
    loss=defaultdict(F)
    for (r,n),p in pmf.items():loss[-r]+=p
    left=F(1,20);area=F()
    for x,p in sorted(loss.items(),reverse=True):
        mass=min(left,p);area+=x*mass;left-=mass
        if not left:break
    assert left==0
    risk=20*area
    return (mean,risk,calls,mean-risk/4-calls/100)
baseline=joint(next(x for x in old if x['world']=='0000')['parent']);caps=metrics(baseline)
assert caps==tuple(F(report['parent'][k]) for k in ('mean','CVaR95_loss','calls','J'))
nodes=g['nodes'];rows=g['actions'];by_node=defaultdict(list);support=set()
assert [r['id'] for r in rows]==list(range(2195))
for r in rows:
    by_node[r['node']].append(r)
    if 'terminal' in r:
        support.update(-F(x) for x,p in r['terminal'])
        assert sum((F(p) for x,p in r['terminal']),F())==1
    else:
        assert sum((F(e['probability']) for e in r['edges']),F())==1
        for e in r['edges']:assert nodes[e['child']]['tick']==nodes[r['node']]['tick']+1
order=sorted(range(len(nodes)),key=lambda i:(nodes[i]['tick'],i))
assert len(support)==237 and support=={F(r['eta']) for r in data['grid']} and len(data['grid'])==237
def certificate(eta,lam,is_objective):
    assert len(lam)==3 and all(v>=0 for v in lam)
    alpha=lam[0]+int(is_objective)
    beta=lam[1]+(F(1,4) if is_objective else F())
    gamma=lam[2]+(F(1,100) if is_objective else F())
    val={}
    for i in reversed(order):
        options=[]
        for r in by_node[i]:
            if 'terminal' in r:
                q=sum((F(p)*(alpha*F(x)-20*beta*max(-F(x)-eta,F())) for x,p in r['terminal']),F())
            else:q=sum((F(e['probability'])*val[e['child']] for e in r['edges']),F())
            options.append(q-gamma)
        val[i]=max(options)
    return val[0]-beta*eta-lam[0]*caps[0]+lam[1]*caps[1]+lam[2]*caps[2]
certificates=[];uppers=[];excluded=0
for row in data['grid']:
    eta=F(row['eta'])
    if 'phase_I_multipliers' in row:
        value=certificate(eta,[F(x) for x in row['phase_I_multipliers']],False)
        assert value==F(row['exact_feasibility_surplus_upper'])<0
        assert row['exact_infeasibility_proven'] is True
        excluded+=1;kind='exact_infeasibility'
    else:
        value=certificate(eta,[F(x) for x in row['multipliers']],True)
        assert value==F(row['exact_upper'])
        assert F(row['exact_fixed_threshold_objective'])<=value
        uppers.append(value);kind='fixed_eta_objective_upper'
    certificates.append({'eta':str(eta),'kind':kind,'verified_value':str(value)})
assert excluded==233 and len(uppers)==4
x=[F(v) for v in data['selected_occupancy']];flow=[F(v) for v in data['selected_flow']]
assert len(x)==2195 and len(flow)==569 and min(x)>=0
incoming=[F() for _ in nodes];incoming[0]=F(1);outgoing=[F() for _ in nodes];pmf=defaultdict(F)
for r,occupancy in zip(rows,x):
    i=r['node'];outgoing[i]+=occupancy
    if 'terminal' in r:
        for reward,p in r['terminal']:
            if occupancy*F(p):pmf[F(reward),nodes[i]['tick']+1]+=occupancy*F(p)
    else:
        for e in r['edges']:incoming[e['child']]+=occupancy*F(e['probability'])
assert outgoing==incoming==flow
for i,policy in enumerate(data['selected_policy']):
    p={int(a):F(v) for a,v in policy.items()}
    assert sum(p.values(),F())==1 and min(p.values())>0 and set(p)<=set(nodes[i]['legal'])
    for r in by_node[i]:assert x[r['id']]==flow[i]*p.get(r['action'],F())
assert dict(pmf)==joint(data['selected_joint'])
selected=metrics(pmf);eta=F(data['selected_eta'])
fixed_risk=eta+20*sum((p*max(-r-eta,F()) for (r,n),p in pmf.items()),F())
assert selected[0]>=caps[0] and fixed_risk<=caps[1] and selected[2]<=caps[2]
assert selected[1]<=fixed_risk
assert selected==tuple(F(report['selected'][k]) for k in ('mean','CVaR95_loss','calls','J'))
assert selected[2]==sum(x,F())
global_upper=max(uppers)
assert selected[3]==global_upper==F(report['exact_global_upper'])
assert F(report['exact_global_gap'])==0
monotone,mpin=load(BASE/'math_review_work/MONOTONE_TRAIN_PMF.private.json.gz','a13a1f9fe8a8ad2d202b807ab5b80259f39ea609733bf2b2d6e2ff740123a83d')
mr=next(r for r in monotone if r['world']=='0000');mc=joint(mr['candidate'])
assert joint(mr['parent'])==baseline==mc and mc!=dict(pmf)
changed=[r['world'] for r in monotone if joint(r['parent'])!=joint(r['candidate'])]
assert changed==['0002','0044']
failure=json.loads((BASE/'occupancy_work/constrained_reference_v1/FAILURE.private.json').read_bytes())
assert failure['status']=='failed' and failure['full_process_CPU_seconds']=='not recorded'
result={'schema':'hepta.wsp.independent-constrained-occupancy-review.v1','passed':True,'source':ident(Path(__file__).read_bytes()),'parent_result':rpin,'private_evidence':dpin,'graph':gpin,'baseline_input':oldpin,'verified_exact_objective_duals':4,'verified_strictly_negative_phase_I_bounds':233,'exact_flow_equalities':569,'exact_nonnegative_occupancies':2195,'selected_policy_PMF_reconstructed_from_flow':True,'all_component_constraints_exact':True,'global_gap':'0','selected_J':str(selected[3]),'monotone_actual_saved_PMF':mpin,'monotone_TRAIN0000_equals_parent':True,'monotone_TRAIN0000_equals_constrained_optimum':False,'monotone_changed_TRAIN_worlds':changed,'new_Actor_calls':0,'new_worlds':0,'new_LP_solves':0,'additional_exact_policy_PMF_reconstructions':1,'scope':'fixed TRAIN0000 normalized finite own-law over observable/history plus exact-fee randomized policies; no claim of neural realizability or population improvement','failed_v1_CPU_seconds':'not recorded; not included in v2 process cost','CPU_seconds':time.process_time()-start}
p=Path(__file__).with_name('CONSTRAINED_OCCUPANCY_REVIEW.public.json');assert not p.exists();p.write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
q=p.with_name('CONSTRAINED_CERTIFICATE_CHECKS.private.json');q.write_text(json.dumps(certificates,sort_keys=True,separators=(',',':'))+'\n')
print(json.dumps({'passed':True,'result':ident(p.read_bytes()),'CPU_seconds':result['CPU_seconds'],'upper':str(global_upper),'monotone_TRAIN0000_optimal':False}))
