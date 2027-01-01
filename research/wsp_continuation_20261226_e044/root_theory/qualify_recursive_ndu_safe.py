"""Exact artificial checks for safe recursive-value editing, no model execution."""
from fractions import Fraction as F
import hashlib,itertools,json,os,resource,signal,sys,time
from pathlib import Path
Q=1<<32

def round_even(n,d):
    assert d>0
    q,r=divmod(n,d)
    return q+(2*r>d or (2*r==d and q%2!=0))

def q32(x):
    x=F(x)
    return round_even(x.numerator*Q,x.denominator)

def mul(gamma,value):
    assert 0<=gamma<=Q and -(1<<63)<=value<(1<<63)
    return round_even(gamma*value,Q)

def clip(x,lo,hi):
    assert lo<hi
    return min(max(x,lo),hi)

def path_values(events,terminal,lo,hi):
    assert lo<=terminal<=hi
    out=[0]*(len(events)+1);out[-1]=terminal
    for i in reversed(range(len(events))):
        instant,gamma=events[i]
        assert lo<=instant<=hi
        out[i]=clip(instant+mul(gamma,out[i+1]),lo,hi)
    return out

def operator(profile,node,action,v):
    if node==1:return (F(0),F(1))[action]
    if node==2:return (F(-1,4),F(1,2))[action]
    assert node==0
    if action==0:return F(0)
    if profile in ('linear_discounted','clipped_positive_kernel'):
        continuation=(v[1]+v[2])/2
    elif profile=='worst_of_two_positive_kernels':
        continuation=min((v[1]+3*v[2])/4,(3*v[1]+v[2])/4)
    else:raise AssertionError(profile)
    value=-F(1,10)+F(7,8)*continuation
    return clip(value,-F(1,4),F(1,4)) if profile=='clipped_positive_kernel' else value

def policy_value(profile,policy):
    v=[F(0)]*3
    for n in (2,1,0):v[n]=operator(profile,n,policy[n],v)
    return v

def finite_policies():
    rows=[];policies=list(itertools.product(range(2),repeat=3))
    for profile in ('linear_discounted','worst_of_two_positive_kernels','clipped_positive_kernel'):
        safe=strict=0
        for old,new in itertools.product(policies,repeat=2):
            before=policy_value(profile,old);after=policy_value(profile,new)
            advantages=[operator(profile,n,new[n],before)-before[n] for n in range(3)]
            if min(advantages)>=0:
                assert all(a>=b for a,b in zip(after,before))
                safe+=1;strict+=after[0]>before[0]
        rows.append({'profile':profile,'all_policy_pairs':64,'safe_pairs':safe,'strict_root_improvements':strict})
    return rows

def q32_checks():
    gold=path_values([(q32(F(1,2)),q32(F(4,5))),(q32(F(1,4)),q32(F(4,5)))],Q,-2*Q,2*Q)
    assert gold==[5755256177,4509715661,4294967296]
    assert [round_even(n,2) for n in (-7,-5,-3,-1,1,3,5,7)]==[-4,-2,-2,0,0,2,2,4]
    grid=sorted(set(range(-9,10))|{-2*Q,-Q-1,-Q,-Q+1,Q-1,Q,Q+1,2*Q})
    pairs=projected=0
    for gamma in (0,1,Q//8,Q//2,Q-1,Q):
        for left,right in itertools.product(grid,repeat=2):
            if left>right:continue
            a,b=mul(gamma,left),mul(gamma,right)
            assert a<=b and b-a<=F(gamma,Q)*(right-left)+1
            pairs+=1
            for instant in (-Q,0,Q):
                assert clip(instant+a,-Q,Q)<=clip(instant+b,-Q,Q)
                projected+=1
    assert mul(1,0)==mul(1,1)==0
    assert clip(Q+1,-Q,Q)==clip(Q+2,-Q,Q)
    assert mul(Q//2,3)-mul(Q//2,1)==2 and F(1,2)*(3-1)==1
    return {'golden_values_raw':gold,'monotone_multiplier_pairs':pairs,'projected_monotone_pairs':projected,
        'signed_half_ties_checked':8,'strictness_can_be_lost':True,
        'quantum_free_discount_Lipschitz_counterexample':True,'Rust_executions':0,
        'scope':'exact reference arithmetic and documented golden only'}

def affine_euler(v,p,m,h,ay,bz,constant=F(0)):
    d=len(m[0]);assert sum(p,F(0))==1
    means=[sum((pi*mi[k] for pi,mi in zip(p,m)),F(0)) for k in range(d)]
    centered=[[mi[k]-means[k] for k in range(d)] for mi in m]
    cov=[[sum((pi*mi[j]*mi[k] for pi,mi in zip(p,centered)),F(0)) for k in range(d)] for j in range(d)]
    assert all(cov[j][j]>0 for j in range(d))
    assert all(cov[j][k]==0 for j in range(d) for k in range(d) if j!=k)
    r=[[mi[k]/cov[k][k] for k in range(d)] for mi in centered]
    z=[sum((pi*vi*ri[k] for pi,vi,ri in zip(p,v,r)),F(0)) for k in range(d)]
    mean=sum((pi*vi for pi,vi in zip(p,v)),F(0))
    B=[sum((pi*(vi-mean)*mi[k] for pi,vi,mi in zip(p,v,centered)),F(0)) for k in range(d)]
    assert all(z[k]*cov[k][k]==B[k] for k in range(d))
    value=sum((pi*(vi+h*(ay*vi+sum((b*t for b,t in zip(bz,z)),F(0))+constant)) for pi,vi in zip(p,v)),F(0))
    coefficients=[pi*(1+h*ay+h*sum((b*t for b,t in zip(bz,ri)),F(0))) for pi,ri in zip(p,r)]
    assert value==sum((c*vi for c,vi in zip(coefficients,v)),F(0))+h*constant
    return value,coefficients,z,cov

def euler_checks():
    p=[F(1,2)]*2;m=[[F(1)],[F(-1)]]
    before=affine_euler([F(0),F(0)],p,m,F(1),F(0),[F(-2)])
    after=affine_euler([F(1),F(0)],p,m,F(1),F(0),[F(-2)])
    assert before[0]==0 and after[0]==-F(1,2) and after[1]==[-F(1,2),F(3,2)]
    assert clip(after[0],-F(1,10),F(1,10))<clip(before[0],-F(1,10),F(1,10))
    advantages=[F(0),F(1),F(0)]
    assert min(advantages)>=0 and after[0]<before[0]
    shorter=affine_euler([F(1),F(0)],p,[[F(1,4)],[F(-1,4)]],F(1,16),F(0),[F(-2)])
    assert shorter[1]==[F(1,4),F(3,4)] and shorter[0]==F(1,4)
    p4=[F(1,4)]*4;m4=[[F(1),F(0)],[-F(1),F(0)],[F(0),F(2)],[F(0),-F(2)]]
    vectors=list(itertools.product((F(0),F(1)),repeat=4));rows=[]
    for ay in (-F(1,2),F(0),F(1,2)):
        for bz in ([F(0),F(0)],[F(1),-F(1)],[F(-1),F(1)]):
            values={v:affine_euler(v,p4,m4,F(1,4),ay,bz) for v in vectors}
            coefficients=values[vectors[0]][1];assert min(coefficients)>=0
            checked=0
            for v,w in itertools.product(vectors,repeat=2):
                if all(x<=y for x,y in zip(v,w)):
                    assert values[v][0]<=values[w][0];checked+=1
            rows.append({'ay':str(ay),'bz':list(map(str,bz)),'coefficients':list(map(str,coefficients)),
                         'ordered_binary_value_pairs':checked})
    return {'nonmonotone_counterexample':{'dt':'1','driver_values':['1','-1'],'probabilities':['1/2','1/2'],
        'generator':'f(y,z)=-2z','covariance':'1','baseline_children':['0','0'],'candidate_children':['1','0'],
        'baseline_root':'0','candidate_root':'-1/2','local_baseline_advantages':list(map(str,advantages)),
        'effective_weights':list(map(str,after[1])),'clipping_does_not_restore_order':True},
        'shorter_step_example':{'dt':'1/16','driver_values':['1/4','-1/4'],'covariance':'1/16',
        'effective_weights':list(map(str,shorter[1])),'candidate_root':str(shorter[0]),
        'same_time_horizon_convergence_claim':False},
        'two_driver_nonstandard_scale_cases':rows,'covariance_profile':'diagonal(1/2,2); full rank and not dt*I'}

def main():
    here=Path(__file__).resolve().parent;p=json.loads((here/'RECURSIVE_NDU_PROTOCOL.json').read_bytes())
    assert __debug__ and not (here/'RECURSIVE_NDU_QUALIFICATION.json').exists()
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==p['source_sha256']
    resource.setrlimit(resource.RLIMIT_CPU,(8,9));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def timeout(*_):raise TimeoutError('15 second bound')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(15);start,cpu=time.monotonic(),time.process_time()
    out={'schema':'hepta.recursive-ndu-safe-editing-qualification.v1','source_sha256':p['source_sha256'],
        'source_bindings':p['source_bindings'],'finite_policy_comparisons':finite_policies(),
        'q32_reference':q32_checks(),'finite_euler':euler_checks(),'limits':p['limits'],
        'new_model_calls':0,'new_worlds':0,'optimizer_calls':0,'Rust_executions':0,'native_calls':0,
        'production_state_modified':False,'scope':'artificial exact arithmetic; conditional proofs in accompanying document','result':'PASS'}
    out.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,python=sys.version);signal.alarm(0)
    with (here/'RECURSIVE_NDU_QUALIFICATION.json').open('x') as stream:
        json.dump(out,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(out,sort_keys=True))

if __name__=='__main__':main()

