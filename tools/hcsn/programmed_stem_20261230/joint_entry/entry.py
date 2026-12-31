"""Compile a row for a fresh input, then reuse the frozen 59-state chain."""
from pathlib import Path
import sys,time,resource,signal,os,json,struct,base64,zlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_space_transfer'))
from transfer import F,S,Q,L,H,MUS,OFF,TIMES,selector,grid,count,unpack,exact_dot,wall,save,keep,seal,bound,SHIFT,counts,must
from basis import bins,project
from flow import R,VAR,A,first,interval_dot_scaled
from rational import up,phi,mul,prob,sub,exponential
from split import moment
X,_=grid(L);N=8*L;T=H/L
NEW=(1,7,43,201,852,1317,2468,3789,4213,6287,10991,19973,42979,80911,130087,206641,294649,361777,397901,399999)
OLD=tuple(v*100 for v in OFF)
PINS={"RESULTS.json":"0f55c7810058a866f952b1799b1ae54238f2e380024318e5b66a0a4e66cba340","POINTS.z.b64":"1338de32bede2037eb3bc2ad875c2d7112c5c31833e521001b0790b04d3a702a","START.json":"40160226e14a69e7b193520fbf9e859e652c5c41c2cc218501bbcbc3046b8199","Q48.json":"b6429bd31e68f800704e1348fe74bc5440706477ca1d5cc34b97276ee66434cd"}

def make(d,u):
    z=[(2*j+1)*R/(2*N) for j in range(N)]
    q,base,target=bins(d,u,T,z)
    event=first(d,T,u)
    e=event[0]*Q//S
    y=min(e,moment(d,T,u,event)[0]*Q//S)
    # Upper-tail mass of the surviving density.
    tail=prob(sub(phi(d+u*T-R,VAR*T),mul(exponential(-2*u*d/VAR),phi(-d+u*T-R,VAR*T))))
    t=tail[0]*Q//S
    finite=prob(target[0])
    must(sum(r[0] for r in (event,tail,finite))<=S<=sum(r[1] for r in (event,tail,finite)),'entry split')
    _,placed,_,_=project(q,z,finite,Q-e-t)
    row=[0]*52+[y,e-y]+[0]*4+[t,e]
    for a,j in zip(placed,z,strict=True):row[X.index(j)]=a
    return struct.pack('<60Q',*row)

def defect(target,row,e,prior,errors):
    lo,hi=interval_dot_scaled(row,prior)
    delta=max(abs(target[0]*Q-e*S-hi),abs(target[1]*Q-e*S-lo))
    return up(delta+exact_dot(row,errors),Q)

def evaluate(u,p,r,entries,check):
    m=len(p)
    v=[0]*m;den=1;errors=[0]*m;prior=[(0,0)]*m
    data=[]
    for k in range(1,max(TIMES)+1):
        t=T*k
        refs=[count(d,t,u) for d in X]+[count(A,t-H+T*j,u) for j in range(L)]+[(0,0)]
        new=[defect(target,row,a,prior,errors) for target,row,a in zip(refs,p,r,strict=True)]
        vals=[a*den+exact_dot(row,v) for row,a in zip(p,r,strict=True)]
        if k in TIMES:
            for key,row in entries.items():
                d=F(key,100000)
                real=count(d,t,u)
                error=defect(real,row[:-1],row[-1],prior,errors)
                raw=row[-1]*den+exact_dot(row[:-1],v)
                score=F(raw,den*Q)
                dist=max(abs(score-F(x,S)) for x in real)
                must(dist<=F(error,S),'entry certificate')
                w=selector(X,d)
                actual=sum(b*vals[j] for j,b in w)/(den*Q)
                gap=max(abs(actual-F(x,S)) for x in real)
                inter=[sum(b*refs[j][h] for j,b in w) for h in (0,1)]
                init=max(abs(inter[0]-real[1]),abs(inter[1]-real[0]))/S
                chain=sum(b*new[j] for j,b in w)/S
                must(gap<=init+chain,'initialization')
                base=[bound(gap),bound(init+chain),bound(init),bound(chain)]
                if key in OLD:must(check[(int(1000*u),k,key//100)]==base,'baseline mismatch')
                data.append([int(1000*u),key,k,bound(dist),bound(F(error,S)),*base])
        v=vals;errors=new;prior=refs;den*=Q
    return data

def summary(rows):
    def arm(i):
        return dict(passed=sum(t[i+1]*100<=SHIFT for t in rows),sum_abs=sum(t[i] for t in rows),
                    max_abs=max(t[i] for t in rows),max_bound=max(t[i+1] for t in rows))
    a,b=arm(3),arm(5)
    return dict(n=len(rows),entry=a,linear=b,worse=sum(t[3]>t[5] for t in rows),
          ok=a['passed']==len(rows) and all(a[k]<b[k] for k in ('sum_abs','max_abs','max_bound')))

def run(src,out):
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(179,180))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def stop(sig,frame):raise TimeoutError('resource ceiling')
    signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(238)
    out.mkdir(exist_ok=False)
    save(out,'START.json',dict(pins=PINS,source=seal(Path(__file__).read_bytes())))
    start=wall()
    try:
        for f,h in PINS.items():must(seal((src/f).read_bytes())==h,'input '+f)
        meta=json.loads((src/'RESULTS.json').read_bytes())
        for name,h in meta['pins'].items():must(seal((D.parent/name).read_bytes())==h,'code '+name)
        table=json.loads((src/'Q48.json').read_bytes())
        raw=zlib.decompress(base64.b64decode((src/'POINTS.z.b64').read_bytes()))
        must(seal(raw)==meta['points_sha'],'points')
        check={(t[-1],t[0],t[1]):t[2:-1] for t in json.loads(raw)['quadratic'][1]}
        results=[];all_entries={};cost=0
        for i,milli in enumerate(MUS):
            save(out,'start%d.json'%i,counts.copy())
            u=F(milli,1000)
            field=table['quadratic_'+str(i)]
            payload=zlib.decompress(base64.b64decode(field['data']))
            must(seal(payload)==field['sha'],'matrix')
            p,r=unpack(payload,L)
            must(all(sum(row)==Q and min(row)>=0 for row in p),'mass')
            entries={}
            for key in OLD+NEW:
                t=wall()
                v=make(F(key,100000),u)
                cost+=wall()-t
                filename='e%d_%d.row'%(i,key)
                file=out/filename
                keep(file,v)
                a=struct.unpack('<60Q',file.read_bytes())
                must(sum(a[:-1])==Q and not any(a[54:58]) and a[52]+a[53]==a[59] and file.read_bytes()==v,'field')
                entries[key]=a
                all_entries[filename]=dict(sha=seal(v),data=base64.b64encode(v).decode())
            data=evaluate(u,p,r,entries,check)
            results+=data
            print(i,milli,summary(data),flush=True)
        old=[t for t in results if t[1] in OLD]
        new=[t for t in results if t[1] in NEW]
        must(len(old)==360 and len(new)==600 and len(all_entries)==160,'cases')
        save(out,'ROWS.json',all_entries)
        save(out,'POINTS.json',results)
        save(out,'RESULTS.json',dict(old=summary(old),new=summary(new),calls=counts,build_ns=cost,
           elapsed_ns=wall()-start,cpu_seconds=time.process_time(),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    except Exception as ex:
        save(out,'FAILED.json',dict(type=type(ex).__name__,detail=str(ex)[:110],calls=counts))
        raise
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
