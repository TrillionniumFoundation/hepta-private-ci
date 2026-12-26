"""Read-only reachable fee aliases; no model, gradient, or policy DP calls."""
import argparse, gzip, hashlib, json, math, resource, signal, time
from collections import defaultdict, deque
from fractions import Fraction as F
from pathlib import Path

GRAPH_SHA='dc913ee196ad39dad18bc695d642f8ccf92cebc8e2596e4b25643ab721149d34'
MODEL_SHA='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
RAW_SHA='8ce611d55876c97f12f97679decc610c7d2e1c0756fe081f6d3f6bb45101eb49'
ALPHA,GAMMA=F(19,20),F(1,4)

def sha(b): return hashlib.sha256(b).hexdigest()
def word(v):
    v=float(v)
    assert math.isfinite(v)
    return F.from_float(v)
def rec(v): return {'exact':str(v),'display':float(v)}
def canon(v): return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)

def reach(g,law):
    parents,queue,edges={0:None},deque([0]),0
    while queue:
        i=queue.popleft()
        for a in (1,2,3):
            if not g['masks'][i][a]: continue
            row=law['edges'][i][a-1]
            assert row and all(0<=p<=1 and f>=0 for p,j,f in row)
            for p,j,f in row:
                edges+=1
                if p>0 and j not in parents:
                    parents[j]=(i,a,p,f);queue.append(j)
    return parents,edges

def path(g,law,parents,node):
    steps=[];current=node
    while parents[current] is not None:
        i,a,p,f=parents[current]
        total=sum((word(r[0]) for r in law['edges'][i][a-1]),F(0))
        prob=word(p)/total
        assert prob>0
        steps.append(dict(source=i,action=a,child=current,probability=rec(prob),fee=rec(word(f))))
        current=i
    steps.reverse()
    assert current==0 and len(steps)<=6
    prob,fee=F(1),F(0)
    for step in steps:
        prob*=F(step['probability']['exact']);fee+=F(step['fee']['exact'])
    stored=word(g['states'][node]['charges'])
    return dict(node=node,steps=steps,probability=rec(prob),accumulated_edge_fee=rec(fee),
                stored_charges_word=rec(stored),stored_minus_edge_sum=rec(stored-fee))

def scores(p,f,eta):
    lam=GAMMA/(1-ALPHA)
    out={0:-f-lam*max(f-eta,F(0))}
    for a,q in ((4,1-p),(5,p)):
        out[a]=2*q-1-f-lam*(q*max(f-1-eta,F(0))+(1-q)*max(f+1-eta,F(0)))
    return out

def witness(g,law,parents,low,high):
    mask=[True,False,False,False,True,True]
    if g['masks'][low]!=mask or g['masks'][high]!=mask: return None
    p=word(law['posterior'][low])
    if p!=word(law['posterior'][high]): return None
    q=max(p,1-p)
    if not F(1,2)<q<F(6,7): return None
    paths=[path(g,law,parents,i) for i in (low,high)]
    f0,f1=[F(r['accumulated_edge_fee']['exact']) for r in paths]
    if f0>=f1: return None
    k=(2*q-1)*(1-ALPHA)/(GAMMA*(1-q))
    lo,hi=max(f1,f0+1-k),f1+1-k
    assert lo<hi
    eta=(lo+hi)/2
    ss=[scores(p,f,eta) for f in (f0,f1)]
    aa=[max(s,key=s.get) for s in ss]
    assert aa==[5 if p>F(1,2) else 4,0]
    assert all(sum(v==s[a] for v in s.values())==1 for s,a in zip(ss,aa))
    return dict(paths=paths,posterior=rec(p),eta=rec(eta),eta_open_interval=[rec(lo),rec(hi)],
                scores=[{str(a):rec(v) for a,v in s.items()} for s in ss],
                unique_optimal_actions=aa,all_legal_actions_terminal=True,
                common_eta_term_omitted='-gamma*eta',common_terminal_call_cost_omitted=True,
                posthoc_terminal_representational_witness=True,
                actual_global_eta_or_policy_quality_claimed=False)

def cvar(pmf):
    tail,total=1-ALPHA,F(0)
    for reward,mass in sorted(pmf.items()):
        take=min(tail,mass);total-=take*reward;tail-=take
        if not tail: break
    assert tail==0
    return total/(1-ALPHA)

def toy():
    rows=[]
    for low,high in ((False,False),(True,False),(False,True),(True,True)):
        pmf=defaultdict(F);pmf[-F(11,10)]+=F(19,20)
        for risky,f in ((low,F(1,20)),(high,F(3,10))):
            if risky:
                pmf[1-f]+=F(1,40)*F(13,20);pmf[-1-f]+=F(1,40)*F(7,20)
            else: pmf[-f]+=F(1,40)
        assert sum(pmf.values(),F(0))==1
        mean=sum((r*p for r,p in pmf.items()),F(0));risk=cvar(pmf)
        rows.append(dict(policy=[low,high],mean=rec(mean),cvar_loss=rec(risk),J=rec(mean-GAMMA*risk),
                         pmf=[dict(payoff=rec(r),mass=rec(p)) for r,p in sorted(pmf.items())]))
    best=max(F(r['J']['exact']) for r in rows)
    blind=max(F(r['J']['exact']) for r in rows if r['policy'][0]==r['policy'][1])
    assert best-blind==F(1,800)
    assert max(rows,key=lambda r:F(r['J']['exact']))['policy']==[True,False]
    return dict(alpha=rec(ALPHA),gamma=rec(GAMMA),c=0,rows=rows,unique_optimum=[True,False],
                charges_blind_optimality_gap=rec(best-blind),
                conditional_risky_minus_stop_J=rec(F(3,10)-GAMMA),
                global_optimal_eta_for_all_four_policies=rec(F(11,10)),
                complete_declared_policy_family_enumerated=4,synthetic_not_actual_checkpoint_quality=True)


def main():
    ap=argparse.ArgumentParser()
    for flag in ('archive','checkpoint','output'): ap.add_argument('--'+flag,type=Path,required=True)
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    resource.setrlimit(resource.RLIMIT_CPU,(20,22));resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    signal.alarm(30)
    cpu,wall=time.process_time(),time.perf_counter();here=Path(__file__).resolve().parent
    mb=(args.archive/'ALL_GRAPHS_BEFORE_ACTOR.json').read_bytes();assert sha(mb)==GRAPH_SHA
    manifest=json.loads(mb);assert len(manifest['cases'])==256
    packed=args.checkpoint.read_bytes();assert sha(packed)==MODEL_SHA
    raw=gzip.decompress(packed);assert sha(raw)==RAW_SHA
    model=json.loads(raw);column=[row[3] for row in model['network']['w1']]
    assert len(column)==48 and all(word(v)==0 for v in column) and model['family']!='gru'
    intent=dict(schema='hepta-wsp-fee-audit-intent-v1',source_sha256=sha(Path(__file__).read_bytes()),
                protocol_sha256=sha((here/'PROTOCOL.json').read_bytes()),archive_sha256=GRAPH_SHA,
                checkpoint_raw_sha256=RAW_SHA,archive_scan_invocation_bounds=[0,1],new_actor_or_DP_calls=0)
    (args.output/'INTENT.json').write_text(json.dumps(intent,indent=2)+'\n')
    results,witnesses,totals=[],{},defaultdict(int)
    for case in manifest['cases']:
        entry=case['world'];b=(args.archive/entry['file']).read_bytes()
        assert len(b)==entry['bytes'] and sha(b)==entry['sha256']
        g=json.loads(gzip.decompress(b));assert g['root']==0 and len(g['states'])==case['states']
        groups=defaultdict(list)
        for i,state in enumerate(g['states']):
            groups[canon({k:v for k,v in state.items() if k!='charges'})].append(i)
        alias=material=nodes_count=terminal=mismatch=0
        laws={}
        for label,law in g['raw_laws'].items():
            parents,edges=reach(g,law);laws[label]=(law,parents)
            totals['reachability_edges_inspected']+=edges
            totals['reachable_state_law_pairs']+=len(parents)
            assert len(parents)==len(g['states']),'archive includes unreachable states'
        for key,nodes in groups.items():
            ordered=sorted(nodes,key=lambda i:(g['states'][i]['charges'],i))
            low,high=ordered[0],ordered[-1]
            difference=word(g['states'][high]['charges'])-word(g['states'][low]['charges'])
            if difference<=0: continue
            alias+=1
            if difference<=F(1,1000000000): continue
            material+=1;nodes_count+=len(nodes)
            mismatch+=any(g['masks'][i]!=g['masks'][low] for i in nodes)
            terminal+=g['masks'][low]==[True,False,False,False,True,True]
            for label,(law,parents) in laws.items():
                if label not in witnesses:
                    w=witness(g,law,parents,low,high)
                    if w:
                        w.update(case=case['name'],graph_sha256=entry['sha256'],law=label,
                                 identical_state_except_charges=json.loads(key),
                                 material_stored_fee_difference=rec(difference))
                        witnesses[label]=w
        row=dict(case=case['name'],split=case['split'],states=len(g['states']),
                 non_charge_equivalence_classes=len(groups),exact_fee_alias_groups=alias,
                 material_fee_alias_groups=material,material_alias_nodes=nodes_count,
                 terminal_material_alias_groups=terminal,material_alias_mask_mismatch_groups=mismatch)
        results.append(row)
        for k,v in row.items():
            if type(v) is int: totals[k]+=v
        totals['worlds_with_material_alias']+=material>0
        totals['worlds_with_terminal_material_alias']+=terminal>0
    files={'CASE_COUNTS.json':results,'ACTUAL_TERMINAL_WITNESSES.json':witnesses,
           'RATIONAL_GLOBAL_CVAR_COUNTEREXAMPLE.json':toy()}
    pins={}
    for name,value in files.items():
        b=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
        (args.output/name).write_bytes(b);pins[name]=dict(bytes=len(b),sha256=sha(b))
    result=dict(schema='hepta-wsp-fee-identifiability-result-v1',complete=True,
                source_sha256=intent['source_sha256'],protocol_sha256=intent['protocol_sha256'],
                cases=256,totals=dict(totals),charges_input_column=3,charges_weights_exact_zero=48,
                checkpoint_family=model['family'],actual_terminal_witness_laws=sorted(witnesses),
                artifacts=pins,CPU_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
                max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                new_actor_calls=0,new_policy_DP_calls=0,new_gradient_updates=0,new_weight_mutations=0,
                fresh_generalization_data=False,no_numerical_forward_equivalence_run=True,
                policy_quality_or_deployment_claimed=False)
    (args.output/'RESULT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__': main()
