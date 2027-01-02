"""Frozen two-cell hybrid-state kernel qualification; no random sampling."""
import argparse, collections, hashlib, importlib, json, math, platform, resource, sys, time, traceback
from pathlib import Path
import mpmath, numpy as np, scipy
import kernel_reference as independent

def dump(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

class Audit:
    def __init__(self,p,out):
        self.p=p;self.out=out;self.start=time.process_time();self.checks=0;self.calls=0;self.successes=0
        self.work=collections.Counter();self.worst=None;self.max_ratio=0.
    def budget(self):
        if time.process_time()-self.start>self.p['scientific_cpu_stop_seconds']:raise TimeoutError('protocol CPU budget reached')
        if self.calls>=self.p['max_candidate_calls']:raise RuntimeError('protocol candidate call limit reached')
    def close(self,label,got,want,tol):
        self.checks+=1
        if not math.isfinite(got) or not math.isfinite(want) or abs(got-want)>tol:
            raise AssertionError(f'{label}: {got!r} versus {want!r}; tolerance {tol!r}')
    def exact(self,label,got,want):
        self.checks+=1
        if got!=want:raise AssertionError(f'{label}: {got!r} != {want!r}')
    def point(self,label,got,want,state):
        tol=self.p['candidate_point_atol']+self.p['candidate_point_rtol']*abs(want);ratio=abs(got-want)/tol
        if ratio>self.max_ratio:self.max_ratio=ratio;self.worst=dict(label=label,got=got,reference=want,ratio=ratio,state=state)
        self.close(label,got,want,tol)
    def evaluate(self,candidate,p,state,dual):
        if self.calls%32==0:self.budget()
        self.calls+=1;result=candidate.evaluate_fixed_feedback(p,state,dual);self.successes+=1
        self.work.update(result['counters']);return result

def summarize(p,dual,root,r,P,tail):
    logR=-r['paid']/p['temperature']+r['logH']-math.log(root['H']);Q=P*np.exp(logR)
    total=lambda v:float(np.sum(v,dtype=np.longdouble))
    paid=total(Q*r['paid']);future=total(Q*r['original']);kl=total(Q*logR)
    bound=root['likelihood_upper']*tail
    return dict(passive_mass=total(P),mass=total(Q),risk=total(Q*r['risk']),paid_cost=paid,
        continuation_original=future,step_kl=kl,original_objective=paid+future+p['temperature']*kl,
        controlled_tail_bound=bound,original_objective_tail_bound=bound*max(abs(root['penalized']),abs(root['penalized']-dual))),Q,logR

def execute_case(case,protocol,candidate,a):
    p,s,dual=case['problem'],case['split'],case['dual'];remaining=p['duration']-s
    root=independent.root_reference(p,dual);split_ref=independent.root_reference(dict(p,duration=s),0.)
    initial=dict(elapsed=0.,cells=[dict(kind=c['kind'],coordinate=c['coordinate'],added_count=0) for c in p['cells']])
    actual=a.evaluate(candidate,p,initial,dual)
    for k,v in [('log_h',math.log(root['H'])),('conditional_risk',root['risk']),('original_policy_value',root['value'])]:a.point(case['name']+'/root/'+k,actual[k],v,initial)
    orders=protocol.get('quadrature_orders_by_case',{}).get(case['name'],protocol['quadrature_orders'])
    candidate_order=protocol.get('candidate_order_by_case',{}).get(case['name'],protocol['candidate_order'])
    report=dict(name=case['name'],root=root,quadrature=[],candidate_order=candidate_order)
    for order in orders:
        a.budget();nodes=[];tails=[]
        for cell in p['cells']:
            n,t=independent.physical_nodes(cell,s,remaining,order,protocol['active_upper']);nodes.append(n);tails.append(t)
        left,right=nodes;r=independent.continuation(p,dual,left,right,remaining)
        P=np.outer([n['weight'] for n in left],[n['weight'] for n in right])
        row,Q,logR=summarize(p,dual,root,r,P,sum(tails))
        row.update(order=order,node_counts=[len(left),len(right)],state_pairs=len(left)*len(right),
            phase_count_layers=[dict(collections.Counter(n['layer'] for n in ns)) for ns in nodes],passive_active_tail_bounds=tails,count_marginals=[])
        for i,ns in enumerate(nodes):
            masses=collections.defaultdict(float)
            for n in ns:masses[n['added_count']]+=n['weight']
            row['count_marginals'].append({k:float(v) for k,v in masses.items()})
            if order==orders[-1]:
                for k,v in enumerate(split_ref['passive_counts'][i]):a.close(f"{case['name']}/count/{i}/{k}",masses.get(k,0.),v,protocol['probability_tolerance'])
        if order==candidate_order:
            cH=np.empty(Q.shape);cq=np.empty(Q.shape);cJ=np.empty(Q.shape);histories=set()
            for i,ln in enumerate(left):
                for j,rn in enumerate(right):
                    state=dict(elapsed=s,cells=[{k:n[k] for k in ('kind','coordinate','added_count')} for n in (ln,rn)])
                    actual=a.evaluate(candidate,p,state,dual)
                    for k,v in [('log_h',r['logH'][i,j]),('conditional_risk',r['risk'][i,j]),('original_policy_value',r['original'][i,j])]:
                        a.point(f"{case['name']}/{i},{j}/{k}",actual[k],float(v),state)
                    cH[i,j]=actual['log_h'];cq[i,j]=actual['conditional_risk'];cJ[i,j]=actual['original_policy_value']
                    histories.update(c['history_count'] for c in actual['cells'])
            total=lambda v:float(np.sum(v,dtype=np.longdouble))
            risk=total(Q*cq);future=total(Q*cJ);objective=row['paid_cost']+future+p['temperature']*row['step_kl']
            a.close(case['name']+'/candidate_risk',risk,root['risk'],protocol['probability_tolerance'])
            a.close(case['name']+'/candidate_objective',objective,root['value'],protocol['objective_tolerance'])
            a.close(case['name']+'/candidate_mass',row['mass'],1.,protocol['probability_tolerance'])
            row.update(candidate_integrated_risk=risk,candidate_continuation_original=future,candidate_original_objective=objective,observed_history_counts=sorted(histories))
            if case['name']=='two_active_multihit':
                for v in (65,66):a.exact('history'+str(v),v in histories,True)
                for i in (0,1):a.exact('positive_two_hit_layer'+str(i),row['count_marginals'][i].get(2,0)>1e-4,True)
            np.savez_compressed(a.out/(case['name']+f'_candidate{candidate_order}.npz'),passive_weights=P,controlled_weights=Q,log_likelihood_ratio=logR,
                paid_cost=r['paid'],reference_logH=r['logH'],reference_risk=r['risk'],reference_J=r['original'],candidate_logH=cH,candidate_risk=cq,candidate_J=cJ,
                left_coordinate=[n['coordinate'] for n in left],right_coordinate=[n['coordinate'] for n in right],
                left_count=[n['added_count'] for n in left],right_count=[n['added_count'] for n in right],
                left_phase=[n['kind'] for n in left],right_phase=[n['kind'] for n in right])
        report['quadrature'].append(row);dump(a.out/(case['name']+'_PROGRESS.json'),report)
    fine,old=report['quadrature'][-1],report['quadrature'][-2]
    for k,v in [('passive_mass',1.),('mass',1.),('risk',root['risk'])]:
        a.close(case['name']+'/fine/'+k,fine[k],v,protocol['probability_tolerance'])
        a.close(case['name']+'/convergence/'+k,fine[k],old[k],protocol['quadrature_convergence_tolerance'])
    a.close(case['name']+'/fine/objective',fine['original_objective'],root['value'],protocol['objective_tolerance'])
    a.close(case['name']+'/convergence/objective',fine['original_objective'],old['original_objective'],protocol['quadrature_convergence_tolerance'])
    a.exact(case['name']+'/tail',fine['controlled_tail_bound']<protocol['controlled_tail_tolerance'],True)
    a.exact(case['name']+'/nonnegative_KL',fine['step_kl']>=-protocol['probability_tolerance'],True)
    return report

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    here=Path(__file__).resolve().parent;protocol=json.loads((here/'PROTOCOL.json').read_text())
    out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(protocol['cpu_limit_seconds'],protocol['cpu_limit_seconds']+2))
    a=Audit(protocol,out);manifest=[];frozen=out/'candidate_source';frozen.mkdir()
    for p in sorted(Path(protocol['frozen_candidate_source']).glob('*.py')):
        target=frozen/p.name;target.write_bytes(p.read_bytes());manifest.append(dict(group='unchanged_candidate',name=p.name,sha256=digest(target)))
    for name in ('PROTOCOL.json','THEORY.md','kernel_reference.py','qualify_kernel.py'):
        target=out/name;target.write_bytes((here/name).read_bytes());manifest.append(dict(group='new_qualification',name=name,sha256=digest(target)))
    dump(out/'SOURCE_FREEZE.json',manifest);dump(out/'CASES.json',protocol['cases'])
    sys.path.insert(0,str(frozen));candidate=importlib.import_module('fixed_budget_feedback')
    a.exact('module_from_frozen_copy',Path(candidate.__file__).resolve().parent,frozen)
    result=dict(status='running',cases=[]);wall=time.monotonic()
    try:
        for case in protocol['cases']:
            result['cases'].append(execute_case(case,protocol,candidate,a));dump(out/'RESULT.partial.json',result)
        for row in manifest:
            path=(frozen if row['group']=='unchanged_candidate' else out)/row['name'];a.exact('unchanged/'+row['name'],digest(path),row['sha256'])
        result['status']='passed'
    except Exception:
        error=traceback.format_exc();(out/'FAILURE.log').write_text(error);result.update(status='failed',failure=error)
    result.update(schema='hcsn-two-cell-full-state-kernel-v'+str(protocol['version']),protocol_sha256=digest(here/'PROTOCOL.json'),checks=a.checks,
        actual_candidate_calls=a.calls,candidate_successes=a.successes,candidate_work=dict(a.work),max_candidate_point_ratio=a.max_ratio,worst_point=a.worst,
        scientific_cpu_seconds=time.process_time()-a.start,total_process_cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-wall,
        environment=dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,scipy=scipy.__version__,mpmath=mpmath.__version__,longdouble_mantissa=int(np.finfo(np.longdouble).nmant)),source_freeze=manifest,
        reference_numeric_stats=independent.NUMERIC_STATS,
        scope=dict(cells=2,sampled_paths=0,time_steps=0,owner_writes=0,native_executions=0,claim='Finite full-state kernel quadrature and original-objective composition; no global floating bound or strong-solution proof'))
    dump(out/'RESULT.json',result);print(json.dumps({k:result[k] for k in ('status','checks','actual_candidate_calls','scientific_cpu_seconds','wall_seconds')},indent=2))
    return 0 if result['status']=='passed' else 1

if __name__=='__main__':raise SystemExit(main())
