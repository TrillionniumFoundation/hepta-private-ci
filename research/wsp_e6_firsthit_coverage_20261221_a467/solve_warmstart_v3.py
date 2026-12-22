"""Standard HiGHS mixed-integer coverage proposal; no generic solver research."""
from prepare import *
import copy,math,signal,traceback
import scipy
from scipy.optimize import Bounds,LinearConstraint,milp,minimize
from scipy.sparse import coo_matrix

def down(x):
    y=float(x)
    return float(np.nextafter(y,-np.inf)) if F(y)>x else y

def up(x):
    y=float(x)
    return float(np.nextafter(y,np.inf)) if F(y)<x else y

def fit_pins():
    paths=[HERE/'solve_warmstart_v3.py',HERE/'warmstart_highs.py',PREV/'fit_padded/utility_minimum_norm_read49/PROPOSED_THETA.f64le',PREV/'fit_padded/utility_minimum_norm_read49/READ_LEGAL_ACTIONS.u8',HERE/'postcheck.py',HERE/'METHOD.md',HERE/'RESOURCE_CAPS_V3.json',HERE/'FIT_PROTOCOL.json',HERE/'prepare.py',HERE/'DATA_PROTOCOL.json',
      HERE/'data/OUTPUT_MANIFEST.json',HERE/'data/RESULT.json',PREV/'data/STATE_RECORDS.json.gz',
      PREV/'data/PHI49.f64le.gz',PREV/'data/E6_MODEL.json.gz']
    for family in ('utility','cost'):paths += [HERE/'data'/family/'FLOW.json.gz',HERE/'data'/family/'SUPPORT.json']
    return {str(p.resolve()):mc.pin(p.read_bytes()) for p in paths}

def freeze():
    p=dict(schema='hepta.e6-firsthit-coverage-warmstart-v3',inputs=fit_pins(),
      radius=0.6290078693833516,target_margin='0.000001',padding='0.000000000001',box_padding='0.000000000001',
      worlds=177,MILP_solver='scipy.optimize.milp/HiGHS',MILP_time_limit=180.,MILP_gap=0.,
      MILP_threads=1,CPU_seconds_per_arm=300,wall_seconds_per_arm=360,
      QP='SLSQP ftol1e-14,maxiter2000; fixed incumbent policy then minimum norm',
      integrality_readback_tolerance=1e-6,no_alternate_targets=True,no_retry=True,
      numpy=np.__version__,scipy=scipy.__version__,fresh_worlds_used_for_fitting=0)
    p.update(warmstart_revision=True,native_solver_seconds=45.,full_primal_seed='existing frozen utility direct with unchanged145-state coverage problem',resource_caps=mc.load(HERE/'RESOURCE_CAPS_V3.json'),original_fit_protocol=mc.pin((HERE/'FIT_PROTOCOL.json').read_bytes()))
    raw=mc.jb(p)
    with (HERE/'FIT_PROTOCOL_WARMSTART_V3.json').open('xb') as f:f.write(raw)
    print(json.dumps(mc.pin(raw)),flush=True)

class Rows:
    def __init__(self,n):self.n=n;self.r=[];self.c=[];self.v=[];self.low=[];self.high=[]
    def add(self,entries,low=-np.inf,high=np.inf):
        row=len(self.low)
        for col,value in entries.items():
            if value:self.r.append(row);self.c.append(col);self.v.append(float(value))
        self.low.append(low);self.high.append(high)
    def constraint(self):
        a=coo_matrix((self.v,(self.r,self.c)),shape=(len(self.low),self.n)).tocsc()
        return LinearConstraint(a,np.asarray(self.low),np.asarray(self.high))

def problem(family,records,phi,support,flow,p):
    events=support['eligible'];k=len(events);idx={rec:j for j,rec in enumerate(events)}
    total=49+k+4*k+1;eta=total-1;rows=Rows(total)
    bound=down(F(p['radius'])/7-F(p['box_padding']));assert 49*F(bound)**2<=F(p['radius'])**2
    lo=np.zeros(total);hi=np.full(total,np.inf);lo[:49]=-bound;hi[:49]=bound
    hi[49:49+k]=1.;integrality=np.zeros(total,dtype='u1');integrality[49:49+k]=1
    padding=F(p['padding']);target=F(p['target_margin']);signs={};keep={};cross={}
    for i,r in enumerate(records):
        signs[i]=1 if r['alternative']==2 else -1
        keep[i]=F(r['parent_gap'])-F(r['retention_margin'])-padding
        cross[i]=F(r['parent_gap'])+target+padding
    for i in support['guards']:
        rows.add({j:signs[i]*phi[i,j] for j in range(49)},high=down(keep[i]))
    for i in events:
        z=49+idx[i];coef={j:signs[i]*phi[i,j] for j in range(49)}
        magnitude=sum((abs(F(float(v)))*F(bound) for v in phi[i]),F(0))
        b=up(magnitude);upper=down(keep[i]);lower=up(cross[i])
        rows.add(coef|{z:-(b-upper)},high=upper)
        rows.add({j:-v for j,v in coef.items()}|{z:lower+b},high=b)
    for li,law in enumerate(mc.LAWS):
        y0=49+k+li*2*k;t0=y0+k;graph=flow[law];objective={eta:1.}
        incoming={i:{} for i in events}
        for src,edge in graph['transitions'].items():
            for dst,prob in edge.items():incoming[int(dst)][int(src)]=float(F(prob))
        for i in events:
            j=idx[i];y=y0+j;t=t0+j;z=49+j;mass=up(F(graph['occupancy'][str(i)]))
            hi[y]=hi[t]=mass;coefficients={y:1.,t:1.}
            for source,prob in incoming[i].items():coefficients[t0+idx[source]]=-prob
            root=float(F(graph['root'].get(str(i),'0')))
            rows.add(coefficients,low=root,high=root)
            rows.add({y:1.,z:-mass},high=0.)
            rows.add({t:1.,z:mass},high=mass)
            objective[y]=-float(F(records[i]['utility_advantages'][law])/177)
        rows.add(objective,high=0.)
    c=np.zeros(total);c[eta]=-1.
    return c,integrality,Bounds(lo,hi),rows.constraint(),dict(events=events,box=bound,variables=total,rows=len(rows.low),signs=signs,keep=keep,cross=cross)


def resource_bounds(family):
    import resource
    cap=mc.load(HERE/'FIT_PROTOCOL_WARMSTART_V3.json')['resource_caps'][family]
    resource.setrlimit(resource.RLIMIT_CPU,(cap['CPU_seconds'],cap['CPU_seconds']+3))
    resource.setrlimit(resource.RLIMIT_AS,(cap['memory_bytes'],cap['memory_bytes']))
    def alarm(*_):raise TimeoutError('remaining cumulative wall cap')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(cap['wall_seconds'])

def existing_seed(meta,flow,records,theta0):
    from postcheck import exact_flow
    prior=PREV/'fit_padded/utility_minimum_norm_read49'
    theta=np.frombuffer((prior/'PROPOSED_THETA.f64le').read_bytes(),dtype='<f8').reshape(4,49)
    actions=(prior/'READ_LEGAL_ACTIONS.u8').read_bytes();events=meta['events'];k=len(events)
    selected={i for i in events if actions[i]!=records[i]['parent']}
    exact=exact_flow(flow,events,selected,records);seed=np.zeros(meta['variables'])
    seed[:49]=theta[1]-theta0[1]
    for j,i in enumerate(events):
        seed[49+j]=i in selected
        for li,law in enumerate(mc.LAWS):
            y0=49+k+li*2*k
            seed[y0+j]=float(exact[law]['firsthit'][i])
            seed[y0+k+j]=float(exact[law]['unhit_continuation'][i])
    lower={law:d['mean_lower_bound'] for law,d in exact.items()}
    seed[-1]=down(min(lower.values()))-1e-12
    return seed,lower

def run(family,expected):
    start,cpu=time.monotonic(),time.process_time();resource_bounds(family)
    signal.signal(signal.SIGXCPU,lambda *_:(_ for _ in ()).throw(TimeoutError('fixed CPU cap')))
    p=mc.load(HERE/'FIT_PROTOCOL_WARMSTART_V3.json');assert mc.pin((HERE/'FIT_PROTOCOL_WARMSTART_V3.json').read_bytes())['sha256']==expected
    assert p['inputs']==fit_pins();writer=mc.Writer(HERE/'fit_warmstart_v3'/family)
    model=mc.load(PREV/'data/E6_MODEL.json.gz');theta0=np.c_[np.asarray(model['network']['w2']),np.asarray(model['network']['b2'])]
    info=dict(completed=False,admitted=False,family=family,protocol_sha256=expected)
    try:
        records=mc.load(PREV/'data/STATE_RECORDS.json.gz')
        phi=np.frombuffer(gzip.decompress((PREV/'data/PHI49.f64le.gz').read_bytes()),dtype='<f8').reshape(-1,49)
        support=mc.load(HERE/'data'/family/'SUPPORT.json');flow=mc.load(HERE/'data'/family/'FLOW.json.gz')
        c,integer,bounds,constraint,meta=problem(family,records,phi,support,flow,p)
        info['problem']=dict(variables=meta['variables'],rows=meta['rows'],binary_variables=len(meta['events']),parameter_box=meta['box'])
        t=time.process_time()
        seed,seed_lower=existing_seed(meta,flow,records,theta0)
        writer.save('MIP_START_FULL_PRIMAL.f64le',mc.words(seed))
        writer.json('MIP_START_LOWER_BOUNDS.json',{law:mc.scalar(v) for law,v in seed_lower.items()})
        from warmstart_highs import solve as warm_solve
        solved=warm_solve(c,integer,bounds,constraint,seed,p['native_solver_seconds'])
        info['warm_start']=solved.warm_start
        info['native_run_status']=solved.native_run_status
        info['MILP']=dict(success=bool(solved.success),status=int(solved.status),message=str(solved.message),
            objective=None if solved.fun is None else float(solved.fun),
            dual_bound=None if getattr(solved,'mip_dual_bound',None) is None else float(solved.mip_dual_bound),
            gap=None if getattr(solved,'mip_gap',None) is None else float(solved.mip_gap),
            nodes=None if getattr(solved,'mip_node_count',None) is None else int(solved.mip_node_count),CPU_seconds=time.process_time()-t)
        if solved.x is None:raise ValueError('MILP returned no incumbent; no retry')
        writer.save('MILP_INCUMBENT.f64le',mc.words(solved.x))
        bits=solved.x[49:49+len(meta['events'])]
        assert np.all(np.abs(bits-np.rint(bits))<=p['integrality_readback_tolerance'])
        selected={i for i,z in zip(meta['events'],np.rint(bits)) if z==1}
        writer.json('SELECTED_RECORDS.json',sorted(selected));info['selected_count']=len(selected)
        if not selected:raise ValueError('MILP selected no positive coverage; abstain')
        rr=support['guards']+meta['events'];a=[];b=[]
        for i in rr:
            if i in selected:a.append(-meta['signs'][i]*phi[i]);b.append(down(-meta['cross'][i]))
            else:a.append(meta['signs'][i]*phi[i]);b.append(down(meta['keep'][i]))
        a=np.asarray(a);b=np.asarray(b);t=time.process_time()
        qp=minimize(lambda d:.5*float(d@d),solved.x[:49],jac=lambda d:d,
            bounds=[(-meta['box'],meta['box'])]*49,constraints=LinearConstraint(a,-np.inf,b),
            method='SLSQP',options=dict(ftol=1e-14,maxiter=2000))
        info['QP']=dict(success=bool(qp.success),message=str(qp.message),iterations=int(qp.nit),
            max_residual=float(np.max(a@qp.x-b)),CPU_seconds=time.process_time()-t)
        theta=theta0.copy();theta[1]+=qp.x;proposed=copy.deepcopy(model)
        proposed['network']['w2'][1]=theta[1,:48].tolist();proposed['network']['b2'][1]=float(theta[1,48])
        writer.save('PROPOSED_THETA.f64le',mc.words(theta));writer.json('PROPOSED_MODEL.json',proposed)
        from postcheck import action_check,exact_flow,full_replay
        actions,gate=action_check(theta,theta0,records,phi,selected,support,p)
        writer.save('READ_LEGAL_ACTIONS.u8',bytes(actions));writer.json('ACTION_GATE.json',gate)
        info['actual_gate_passed']=gate['passed'];info['changed_actions']=gate['changed_actions']
        if not qp.success or not gate['passed']:raise ValueError('QP or serialized action gate rejected; abstain')
        exact=exact_flow(flow,meta['events'],selected,records)
        lower={law:mc.scalar(d['mean_lower_bound']) for law,d in exact.items()}
        writer.json('FIRSTHIT_LOWER_BOUNDS.json',lower);info['mean_lower_bounds']=lower
        info['exact_lower_bound_improves_seed']=min(d['mean_lower_bound'] for d in exact.values())>min(seed_lower.values())
        if not all(d['mean_lower_bound']>0 for d in exact.values()):raise ValueError('no positive both-law lower bound')
        replay=full_replay(writer,family,records,actions,exact,selected)
        writer.json('DEVELOPMENT_REPLAY.json',replay);info['development_replay']=replay
        info.update(completed=True,admitted=True,incremental_l2=float(np.linalg.norm(theta[1]-theta0[1])))
        info['model']=writer.json('MODEL.json',proposed);writer.save('THETA.f64le',mc.words(theta))
    except BaseException as error:
        info.update(completed=False,admitted=False)
        info['error']=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        info['model']=writer.json('MODEL.json',model);writer.save('THETA.f64le',mc.words(theta0))
        info['abstention_model_is_E6']=True
    spent=time.process_time()-cpu;elapsed=time.monotonic()-start;cap=p['resource_caps'][family]
    info.update(cumulative_CPU_with_shared_data=spent+cap['prior_arm_CPU_seconds']+cap['shared_data_CPU_charged'],cumulative_wall_with_shared_data=elapsed+cap['prior_arm_wall_seconds']+cap['shared_data_wall_charged'])
    info.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,model_BP_steps=0,new_worlds=0)
    writer.json('RESULT.json',info);writer.finish();print(json.dumps(info),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=('freeze','run'));p.add_argument('--family',choices=('utility','cost'));p.add_argument('--protocol-sha256');a=p.parse_args()
    if a.phase=='freeze':freeze()
    else:run(a.family,a.protocol_sha256)
