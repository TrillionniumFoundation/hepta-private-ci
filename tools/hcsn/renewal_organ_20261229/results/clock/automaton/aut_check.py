"""Synthetic reachability, precision and recovery checks on the pinned physical Stem."""
from pathlib import Path
from dataclasses import replace
import sys,json,hashlib,itertools,math,random,time
import numpy as np
HERE=Path(__file__).resolve().parent
def check(x):
    if not x:raise ArithmeticError('audit')
def expected(fn):
    try:fn()
    except ValueError:return True
    return False
def codebase(base,deps):
    global c,api
    sys.path[:0]=[str(HERE),str(Path(base).resolve())]
    import aut_core as c
    from hcsn.leased_stem_20261230 import model as api
    check(hashlib.sha256(Path(api.__file__).read_bytes()).hexdigest()==c.SOURCE)
    return c.Wire(deps)

def wire_check(w):
    trial=(0.,1.,-1.,math.inf,-math.inf,math.nan,1e-4,-1e-4)
    for v in trial:
        value,ok=w.execute(w.program,'wire',[15,c.bits(v),c.bits(.1)])['result']
        good=math.isfinite(v)and abs(v)>.1
        check(good==bool(ok))
        if good:check(value==30+int(v>0))
        else:check(expected(lambda:w.route([v],.1)))
    return len(trial)

def control(w):
    z=c.oscillator(3)
    ans={}
    for name in ('open','reset','closed'):
        s=None;v=1;trace=[]
        for i in range(60):
            s,v,g=z.advance(w,None if name=='reset'else s,1 if name=='open'else v)
            trace.append(v)
        ans[name]=trace
    check(ans['closed']==[0,0,1]*20)
    check(ans['reset']!=ans['closed'] and ans['open']!=ans['closed'])
    # A different core, two layers, constant symbol, vanishing elapsed, no output feedback.
    cfg=api.HCSNConfig(width=4,layers=2)
    core={s['name']:np.zeros(s['shape'],np.float32)for s in api.parameter_manifest(cfg)
          if not s['name'].startswith('heads.')}
    core['input_projection.weight'][0,0]=1
    for i in range(2):
        core[f'blocks.{i}.drive.weight'][:]=np.eye(4)
        core[f'blocks.{i}.out.weight'][:]=-np.eye(4)
    weights=np.zeros((28,11),'f4');weights[:4,:4]=np.eye(4)
    fixed=api.Stem(cfg,core,weights,[1.],[1.])
    x=np.ones(32)
    stops=[]
    for elapsed in (0.,1.):
        s=fixed.initial()
        for i in range(2048):
            y,new,f=fixed.step(x,s,elapsed=elapsed)
            if all(np.array_equal(getattr(s,k),getattr(new,k))for k in ('memory','boundary','ready')):
                stops.append(i+1)
                break
            s=new
    check(len(stops)==2)
    check(expected(lambda:fixed.step(x,replace(fixed.initial(),cursor=2**63-1))))
    ans['constant_numeric_fixpoints']=stops
    return ans

def autonomous(w):
    cases=[]
    for period in range(2,33):
        circuit=c.oscillator(period)
        word=1
        s=None;least=1.;correct=True
        for t in range(period*8):
            s,word,margin=circuit.advance(w,s,word)
            least=min(least,margin)
            correct&=word==int((t+1)%period==0)
        check(correct)
        cases.append([period,period*8,least])
    failures={}
    for k in (36,48,60):
        row=[]
        for guard in (0.,1e-12):
            f=c.oscillator(k,guard)
            s=None;v=1;events=[];stop=None
            for i in range(k*5):
                try:s,v,g=f.advance(w,s,v)
                except ValueError as err:
                    check(str(err)=='insufficient margin')
                    stop=i+1
                    break
                if v:events.append(i+1)
            row.append([guard,events,stop])
        failures[k]=row
    return dict(cases=cases,over_range=failures)

def coefficient_check(circuit,address):
    q=circuit.model
    x=np.zeros(32)
    m=circuit.feedback+circuit.input_width
    x[:m]=c.digits(address[0],circuit.feedback)+c.digits(address[1],circuit.input_width)
    h=q.core['input_projection.weight']@x+q.core['input_projection.bias']
    u=h/np.sqrt(np.mean(h*h)+q.config.rms_eps)
    d=q.core['blocks.0.drive.weight']@u+q.core['blocks.0.drive.bias']
    t=q.core['blocks.0.time.weight']@u+q.core['blocks.0.time.bias']
    low=np.flatnonzero(d<0)
    check(len(low)==1 and low[0]==1+address[0]*circuit.symbols+address[1]and abs(d).min()>63)
    z=api.affine_coefficients(d,t,q.config.dt_min,q.config.dt_max)
    error=0.
    for i in range(len(d)):
        high=d[i]>0
        db=c.D
        da=db*db if high else math.exp(-.5)
        g=(db-da)/4 if high else 0.
        rb=(1-db)*(31/48 if high else 3/16)-g/3
        ra=(1-da)*(1/3 if high else 1.)
        for name,val in [('db',db),('da',da),('g',g),('rb',rb),('ra',ra)]:
            error=max(error,abs(float(z[name][i])-val))
    check(error<1e-14)
    return error

def exhaustive(w):
    report={}
    for states,events,theta in ((2,2,False),(3,1,False),(3,1,True)):
        count=steps=0;low=10.;coefficient=0.
        for flat in itertools.product(range(states),repeat=states*events):
            table=[flat[i*events:i*events+events]for i in range(states)]
            f=c.compile_map(table,theta)
            count+=1
            for u in range(states):
                for a in range(events):
                    coefficient=max(coefficient,coefficient_check(f,(u,a)))
                s=None;v=u
                for i in range(14):
                    event=(i//2+i)%events
                    s,new,g=f.advance(w,s,v,event,elapsed=(.95 if i%2 else 1.05))
                    check(new==table[v][event]);v=new
                    low=min(low,g);steps+=1
        report[str((states,events,theta))]=dict(models=count,steps=steps,margin=low,coefficient=coefficient)
    return report

def holdout(w):
    # Plant construction and test stream use disjoint deterministic seeds.
    plant=random.Random(500291);stream=random.Random(400361)
    jitter=np.random.default_rng(510927)
    products=[]
    for q,x in ((7,3),(11,4),(15,4),(16,4)):
        if q==15:
            # Cartesian product of mod 3 and mod 5 counters, event bits advance each coordinate.
            table=[[5*((u//5+(a&1))%3)+(u%5+(a>>1))%5 for a in range(4)]for u in range(15)]
        else:table=[[plant.randrange(q)for _ in range(x)]for _ in range(q)]
        f=c.compile_map(table)
        check(c.Stem.loads(f.model.dumps()).identity==f.model.identity)
        coefficient=max(coefficient_check(f,(i,k))for i in range(q)for k in range(x))
        output=bytearray()
        low=10.;noise_low=10.
        for i in range(8):
            s=r=None;v=z=truth=stream.randrange(q)
            for j in range(192):
                event=stream.randrange(x)
                elapsed=stream.choice((0.,1.,.0001,.5,2.,4.))
                s,v,margin=f.advance(w,s,v,event,elapsed=elapsed)
                r,z,m2=f.advance(w,r,z,event,elapsed=elapsed)
                def perturb(a):
                    return api.immutable(np.clip(a+jitter.choice((-1e-5,1e-5),size=a.shape),0.,1.))
                r=replace(r,boundary=perturb(r.boundary),ready=perturb(r.ready))
                truth=table[truth][event]
                check(truth==v==z)
                low=min(low,margin);noise_low=min(noise_low,m2)
                output.append(v)
        products.append(dict(states=q,alphabet=x,identity=f.model.identity,rows=q*x,
                    clean_steps=len(output),noisy_steps=len(output),min_clean=low,min_noisy=noise_low,
                    output_digest=hashlib.sha256(output).hexdigest(),coefficient=coefficient))
    return products

def theta_test(w):
    row=[]
    table=[[1],[2],[0]]
    for theta in (False,True):
        a=c.compile_map(table,theta)
        state=None;v=0
        least=100.
        for i in range(2048):
            state,v,g=a.advance(w,state,v,elapsed=(.95 if i%2 else 1.05))
            check(v==(i+1)%3)
            least=min(least,g)
        row.append(dict(theta=theta,steps=2048,margin=least))
    # Hold a stale physical memory while continuing to update the event core.
    violations=[]
    for profile in ((1.,0.,0.,0.),(0.,1.,0.,0.),(1.,.01,.01,.01),(1.,2.,.25,0.)):
        state=None;v=0
        for i in range(12):
            try:state,v,g=a.advance(w,state,v,elapsed=profile[i%4])
            except ValueError as err:
                violations.append(dict(elapsed=profile,step=i+1,failure=str(err)))
                break
            if v!=(i+1)%3:
                violations.append(dict(elapsed=profile,step=i+1,wrong=v,expected=(i+1)%3))
                break
    check(violations)
    return dict(in_contract=row,out_of_contract=violations)

def repair(w):
    # One wrong transition inside a 7-state accumulator. The desired code arrives after the output.
    table=[[i,(i+1)%7,(i-1)%7,0] for i in range(7)]
    table[2][2]=4
    parent=c.compile_map(table)
    state=None;v=0
    for event in (1,1):state,v,_=parent.advance(w,state,v,event)
    checkpoint=state,v
    s,bad,_=parent.advance(w,state,v,2)
    answer=1
    check(bad!=answer and v==2)
    child=c.write_edge(parent,(v,2),answer)
    check(child.model.core_id==parent.model.core_id and child.model.parent==parent.model.identity)
    check(c.Stem.loads(child.model.dumps()).identity==child.model.identity)
    r,new,_=child.advance(w,*checkpoint,2)
    check(new==answer)
    # The current step's continuous state is shared, but the feedback wire already differs.
    check(np.array_equal(s.boundary,r.boundary))
    original_next,original_word,_=parent.advance(w,s,bad,1)
    revised_next,revised_word,_=child.advance(w,r,new,1)
    check(not np.array_equal(original_next.boundary,revised_next.boundary))
    check(original_word!=revised_word)
    _,wrong_rollback,_=parent.advance(w,revised_next,revised_word,0)
    _,right_rollback,_=parent.advance(w,original_next,original_word,0)
    check(wrong_rollback!=right_rollback)
    replay,old,_=parent.advance(w,*checkpoint,2)
    replay,old,_=parent.advance(w,replay,old,1)
    check(old==original_word and np.array_equal(replay.boundary,original_next.boundary)and
          np.array_equal(replay.ready,original_next.ready)and np.array_equal(replay.memory,original_next.memory))
    protected=0;diff=0.;bad_edits=[]
    wrong=c.write_edge(child,(3,1),0)
    for u in range(7):
        for x in range(4):
            a,v,_=parent.advance(w,*[revised_next,u,x])
            b,z,_=child.advance(w,revised_next,u,x)
            _,veto,_=wrong.advance(w,revised_next,u,x)
            if (u,x)!=(2,2):check(v==z);protected+=1
            if veto!=z:bad_edits.append((u,x))
            check(np.array_equal(a.boundary,b.boundary))
            inp=np.zeros(32);inp[:5]=c.digits(u,3)+c.digits(x,2)
            y=parent.model.step(inp,revised_next)[0]
            z=child.model.step(inp,revised_next)[0]
            if (u,x)!=(2,2):diff=max(diff,float(abs(y-z).max()))
    check(bad_edits==[(3,1)])
    # Residue can be appreciable on the very next read of a protected address.
    inp=np.zeros(32);inp[:5]=c.digits(1,3)+c.digits(1,2)
    diff=max(diff,float(abs(parent.model.step(inp,r)[0]-child.model.step(inp,r)[0]).max()))
    return dict(parent=parent.model.identity,child=child.model.identity,
           changed_weights=int(np.count_nonzero(parent.model.readout!=child.model.readout)),
           protected=protected,protected_logit_drift=diff,first_wrong=bad,repaired=answer,
           lost_on_wrong_edit=bad_edits,naive_rollback=wrong_rollback,replayed=right_rollback)

def run(base,deps,out):
    w=codebase(base,deps)
    at=time.process_time_ns()
    report=dict(source=c.SOURCE,program=c.PROGRAM,wire_cases=wire_check(w),runtime=api.runtime_id(),
                control=control(w),oscillators=autonomous(w),all_small_maps=exhaustive(w),
                holdout=holdout(w),theta=theta_test(w),edit=repair(w))
    cpu=time.process_time_ns()-at
    report.update(vm_calls=w.calls,vm_steps=w.steps)
    out=Path(out)
    out.mkdir(exist_ok=True)
    for n,value in (('aut_report',report),('aut_time',{'cpu_ns':cpu})):
        raw=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
        (out/(n+'.json')).write_bytes(raw)
        print(n,len(raw),hashlib.sha256(raw).hexdigest())
    print(report['control']['constant_numeric_fixpoints'],report['oscillators']['over_range'])
    print(report['all_small_maps'],report['theta'])
    print(report['holdout'],report['edit'])
    print(w.calls,w.steps)

if __name__=='__main__':run(*sys.argv[1:])
