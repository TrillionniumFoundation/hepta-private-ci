"""Certify a complete interval via entrance rows and a curvature bound."""
import sys,os,json,base64,hashlib,struct,signal,resource,zlib,time
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_entry'))
from entry import (T,H,X,A,L,F,S,Q,VAR,NEW,OLD,MUS,make,defect,interval_dot_scaled,exact_dot,count,
                   bound,wall,seal,keep,save,must,counts,up,unpack,SHIFT)
from rational import root
B=128
WIDTH=60
INDEX='b6429bd31e68f800704e1348fe74bc5440706477ca1d5cc34b97276ee66434cd'

def curve(k,u):
    terms=F(0)
    c=abs(2*u/VAR)
    for m in range(k,0,-L):
        v=VAR*T*m
        inv=F(root(1/v)[1],S)
        terms+=1/(2*v)+5*c*inv/12+c*c
    return terms

def anchors(u,out,i):
    blob=bytearray()
    start=wall()
    for j in range(B+1):
        if j==0:raw=struct.pack('<60Q',*([0]*53+[Q]+[0]*5+[Q]))
        else:raw=make(F(j,32),u)
        blob.extend(raw)
    elapsed=wall()-start
    p=out/('m%d.bank'%i)
    keep(p,blob)
    payload=p.read_bytes()
    must(payload==blob and len(payload)==(B+1)*WIDTH*8,'bank')
    rows=list(struct.iter_unpack('<60Q',payload))
    for a in rows:
        must(sum(a[:59])==Q and a[59]==a[52]+a[53] and not any(a[54:58]),'mass')
    return rows,dict(sha=seal(payload),bytes=len(payload),build_ns=elapsed,
              data=base64.b64encode(zlib.compress(payload)).decode())

def references(k,u):
    t=T*k
    return [count(d,t,u) for d in X]+[count(A,t-H+T*j,u) for j in range(L)]+[(0,0)]

def step(k,u,rows,p,r,prior,errors,v,den):
    refs=references(k,u)
    new=[defect(target,a,b,prior,errors) for target,a,b in zip(refs,p,r,strict=True)]
    vals=[a*den+exact_dot(row,v) for row,a in zip(p,r,strict=True)]
    ee=[];deviations=[]
    for j,a in enumerate(rows):
        target=count(F(j,32),T*k,u)
        score=a[-1]*den+exact_dot(a[:-1],v)
        radius=defect(target,a[:-1],a[-1],prior,errors)
        mismatch=max(abs(score*S-t*den*Q) for t in target)
        must(mismatch<=radius*den*Q,'entrance bound')
        ee.append(radius)
        deviations.append(up(mismatch*SHIFT,S*den*Q))
    c=curve(k,u)
    metrics={}
    for n in (32,64,128):
        interval=F(4,n)
        selected=ee[::B//n]
        node=F(max(selected),S)
        residual=interval**2*c/8
        distance=k/(interval*(1<<32))
        rounding=F(59*(k+k*(k-1)//2),Q)
        value=node+residual+distance+rounding
        metrics[n]=dict(worst=selected.index(max(selected)),node=bound(node),curve=bound(c),
                        residual=bound(residual),distance=bound(distance),rounding=bound(rounding),
                        certificate=bound(value),passed=value<=F(1,100))
    return refs,new,vals,den*Q,dict(k=k,metrics=metrics,defect=ee,abs_upper=deviations)

def run(out,inp):
    out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(179,180))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def timeout(sig,frame):raise TimeoutError('limit')
    signal.signal(signal.SIGXCPU,timeout);signal.signal(signal.SIGALRM,timeout);signal.alarm(238)
    names=['joint_uniform/verify.py','joint_uniform/PLAN_ZH.md','joint_entry/entry.py','joint_space_transfer/transfer.py',
           'joint_space/basis.py','joint_age_split/split.py','joint_renewal/flow.py','joint_renewal/rational.py','joint_renewal/panel.py']
    pins={k:seal((D.parent/k).read_bytes()) for k in names}
    save(out,'START.json',dict(pins=pins,fields=INDEX))
    t=wall()
    result=[];banks={}
    try:
        b=inp.read_bytes()
        must(seal(b)==INDEX,'matrix identity')
        table=json.loads(b)
        for i,mu in enumerate(MUS):
            u=F(mu,1000)
            save(out,'start%d.json'%i,counts.copy())
            field=table['quadratic_'+str(i)]
            data=zlib.decompress(base64.b64decode(field['data']))
            must(seal(data)==field['sha'],'parent field')
            p,r=unpack(data,L)
            must(len(r)==59 and all(sum(a)==Q and min(a)>=0 and 0<=b<=Q for a,b in zip(p,r,strict=True)),'stochastic')
            rows,bank=anchors(u,out,i)
            banks['m%d'%i]=bank
            prior=[(0,0)]*59;errors=[0]*59;v=[0]*59;den=1
            steps=[]
            for k in range(1,37):
                prior,errors,v,den,g=step(k,u,rows,p,r,prior,errors,v,den)
                steps.append(g)
            raw=json.dumps(steps,separators=(',',':'),sort_keys=True).encode()
            keep(out/('m%d.z.b64'%i),base64.b64encode(zlib.compress(raw))+b'\n')
            summary={}
            for n in (32,64,128):
                recs=[g['metrics'][n] for g in steps]
                top=max(range(36),key=lambda j:recs[j]['certificate'])
                summary[n]=dict(passed=sum(v['passed'] for v in recs),worst_time=top+1,
                        worst=recs[top],node_max=max(v['node'] for v in recs),curve_max=max(v['curve'] for v in recs))
            result.append(dict(mu=mu,summary=summary,rows=bank['sha'],proof=seal(raw),
                largest_actual=max(max(g['abs_upper']) for g in steps),parent=field['sha']))
            print(i,summary[128]['passed'],summary[128]['worst']['certificate']/SHIFT,counts,flush=True)
        save(out,'BANKS.json',banks)
        save(out,'RESULTS.json',dict(cases=result,calls=counts,pins=pins,all_ok=all(t['summary'][128]['passed']==36 for t in result),
             elapsed_ns=wall()-t,cpu_seconds=time.process_time(),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    except Exception as ex:
        save(out,'FAILED.json',dict(error=type(ex).__name__,detail=str(ex)[:100],calls=counts,done=len(result)))
        raise
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
