"""One-panel launcher. All scientific calls use the frozen rational enclosure."""
import hashlib,struct,json,sys,os,math,time,resource,signal,base64,zlib
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from flow import *
from rational import half
SHIFT=10**21
def wall():return time.perf_counter_ns()
def bound(x):
    x=F(x)
    must(x>=0,'nonnegative bound')
    return up(x.numerator*SHIFT,x.denominator)
def fp(x):return F.from_float(x)
def keep(path,raw):
    with path.open('xb') as f:f.write(raw)
def save(out,path,data):
    keep(out/path,(json.dumps(data,sort_keys=True,indent=1)+'\n').encode())
def seal(b):return hashlib.sha256(b).hexdigest()
def summary(exact,active):
    return sum(abs(F(w)-F(v)) for w,v in zip(exact,active,strict=True))
def evaluate(u,L,tag,start,model,tables,bounds):
    p,r,_,_,_=model
    rows=len(p)
    q=4
    w=list(start)
    v=[0]*rows
    denominator=1
    cnt=0
    x=[z/4 for z in start]
    m=[[t/Q for t in row] for row in p]
    reward=[a/Q for a in r]
    mw=list(zip(*m,strict=True))
    pw=list(zip(*p,strict=True))
    y=[0.]*rows
    score=0.
    budget=F(1,50 if L==4 else 100)
    trace=[];ticks=0;bticks=0;all_ok=True
    for k,z in enumerate(bounds,1):
        # Independent integer forward mass and value-function recurrences.
        cnt=cnt*Q+exact_dot(w,r)
        w=[exact_dot(w,col) for col in pw]
        q*=Q
        v=[a*denominator+exact_dot(row,v) for row,a in zip(p,r,strict=True)]
        denominator*=Q
        must(sum(w)==q and min(w)>=0 and exact_dot(start,v)==cnt,'exact duality')
        begin=wall()
        inc=exact_dot(x,reward)
        score+=inc
        x=[exact_dot(x,col) for col in mw]
        ticks+=wall()-begin
        begin=wall()
        y=[a+exact_dot(row,y) for row,a in zip(m,reward,strict=True)]
        backward=exact_dot(start,y)/4
        bticks+=wall()-begin
        must(min(x)>=0 and min(y)>=0 and all(math.isfinite(t) for t in x+y+[score,backward]),'floating')
        forward_err=abs(fp(score)-F(cnt,q))
        backward_err=abs(fp(backward)-F(cnt,q))
        mass_error=summary([F(a,q) for a in w],x)
        must(abs(fp(backward)-fp(score))<=forward_err+backward_err and
             abs(sum(map(fp,x))-1)<=mass_error,'observed arithmetic')
        ref=sources(u,L,tag,k)
        divisor=S*(4 if tag else 1)
        lo,hi=[F(a,divisor) for a in ref]
        ulo,uhi=interval_dot_scaled(start,tables[0][k])
        must(F(ulo,4*S)==lo and F(uhi,4*S)==hi,'true reference')
        deviation=max(abs(lo-fp(score)),abs(hi-fp(score)))
        total=F(exact_dot(start,z['defect']),4*S)+forward_err
        parts=F(z['cells']+z['tail']+z['storage'],S)+forward_err
        must(deviation<=total and deviation<=parts,'certificate enclosure')
        keepers=k in [L,3*L,6*L]
        ok=min(total,parts)<=budget
        if keepers:all_ok=all_ok and ok
        trace.append(dict(k=k,metric=keepers,inside=ok,forward=score,backward=backward,step_reward=inc,
                tail=x[-1],mass=math.fsum(x),reference=[(lo*SHIFT).__floor__(),(hi*SHIFT).__ceil__()],
                deviation=bound(deviation),total=bound(total),parts=bound(parts),
                float_forward=bound(forward_err),float_back=bound(backward_err),mass_l1=bound(mass_error)))
    return dict(initial=tag,passed=all_ok,rows=trace,forward_ns=ticks,backward_ns=bticks)
def cycle(out,u,L,key):
    t=wall()
    model=compile_grid(u,L)
    matrix,reward,rows,ep,er=model
    stored=pack(matrix,reward)
    case=out/(key+'.q48')
    keep(case,stored)
    a,b=unpack(case.read_bytes(),L)
    must(a==matrix and b==reward,'persisted weights')
    model=(a,b,rows,ep,er)
    build=wall()-t
    refstart=wall()
    start=initial(L)
    times=[]
    # Direct analytic counts alone, before building the reference table.
    for i in range(2):
        begin=wall()
        vals=[sources(u,L,i,k) for k in range(1,6*L+1)]
        times.append(wall()-begin)
        must(all(a<=b for a,b in vals),'ordered')
    trial=wall()-refstart
    t=wall()
    tables=references(u,L)
    refs=wall()-t
    t=wall()
    bounds=certificates(u,L,model,tables)
    cert_time=wall()-t
    runs=[evaluate(u,L,i,v,model,tables,bounds) for i,v in enumerate(start)]
    table=dict(parts=[{k:bound(F(v,S)) for k,v in row.items() if k!='defect'} for row in bounds],
         transitions=rows,table_width=S,stored_matrix=matrix,stored_reward=reward,
         defect=[r['defect'] for r in bounds],reference=tables[0],limits=tables[1],runs=runs)
    raw=json.dumps(table,sort_keys=True,separators=(',',':')).encode()
    keep(out/(key+'.proof.z'),zlib.compress(raw))
    results=[]
    for r in runs:
        results.append(dict(initial=r['initial'],passed=r['passed'],forward_ns=r['forward_ns'],
                 backward_ns=r['backward_ns'],metrics=[x for x in r['rows'] if x['metric']]))
    return dict(key=key,mu=str(u),L=L,nodes=len(matrix),field=seal(stored),proof=seal(raw),
        bytes=len(stored),nonzero=sum(x!=0 for row in matrix for x in row),storage_l1=bound(F(ep,S)),
        storage_reward=bound(F(er,S)),times=dict(build=build,direct=trial,by_input=times,table=refs,certificate=cert_time),
        evaluations=results,passed=all(x['passed'] for x in runs))
def run(out):
    out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(179,180))
    def timeout(sig,frame):raise TimeoutError('resource threshold '+str(sig))
    signal.signal(signal.SIGXCPU,timeout)
    signal.signal(signal.SIGALRM,timeout)
    core=next(iter(sorted(os.sched_getaffinity(0))))
    os.sched_setaffinity(0,{core})
    signal.alarm(238)
    pins={k:seal((D/k).read_bytes()) for k in ('flow.py','rational.py','panel.py','PLAN_ZH.md')}
    save(out,'START.json',dict(pins=pins,started=True))
    t=wall()
    results=[]
    try:
        for i,u in enumerate((F(-1,5),F(0),F(1,5))):
            for L in (4,8):
                name='m%d_%d'%(i,L)
                save(out,name+'.start',dict(parameters=[str(u),L],counts=counts.copy()))
                print('start',name,counts,flush=True)
                case=cycle(out,u,L,name)
                case['counts']=counts.copy()
                save(out,name+'.json',case)
                results.append(case)
                print(name,case['passed'],counts,flush=True)
        data=dict(unit='all integer upper bounds per 1e21',pins=pins,cases=results,
             ok=all(v['passed'] for v in results),calls=counts,elapsed_ns=wall()-t,
             rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             cpu_seconds=time.process_time(),cached_gaussian=half.cache_info()._asdict())
        save(out,'RESULTS.json',data)
        print('completed',data['ok'],data['elapsed_ns'],flush=True)
    except Exception as ex:
        save(out,'FAILED.json',dict(error=type(ex).__name__,detail=str(ex)[:120],done=len(results),calls=counts))
        raise
if __name__=='__main__':run(Path(sys.argv[1]))
