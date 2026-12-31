"""Controlled edits of two refractory columns in the fixed Q48 stem."""
import hashlib, time, sys, resource, os, signal, zlib, json, base64
from pathlib import Path
D=Path(__file__).resolve().parent
OLD=D.parent/'joint_renewal'
sys.path.insert(0,str(OLD))
from rational import S,F,must,phi,add,sub,prob,mul,root,PI,unsigned,exponential,counts
from flow import Q,H,VAR,pack,unpack,grid,initial,certificates
from panel import keep,save,seal,wall,SHIFT,evaluate,bound
PIN='842a7e9d7f150384586e08054b1c8e06d765ce8f082726cb6ab140ae75a7bbd6'

def moment(d,T,u,event):
    q=d*d/(2*VAR*T)
    if u:
        direct=phi(-d-u*T,VAR*T)
        y=mul(unsigned(d/(u*T)),sub(event,add(direct,direct)))
    elif q>=48:
        y=(0,event[1])
    else:
        exp=exponential(-q/8)
        for _ in range(3):exp=mul(exp,exp)
        term=mul((root(q/PI[1])[0],root(q/PI[0])[1]),exp)
        y=sub(add(term,term),mul(unsigned(2*q),event))
    y=max(0,y[0]),min(event[1],y[1])
    must(y[0]<=y[1],'moment intersection')
    return y

def edit(u,L,kind,old,rows):
    x,_=grid(L)
    n=len(x)
    p,r=old
    m=[row.copy() for row in p]
    eps=er=0
    log=[]
    for i,d in enumerate(x):
        row=m[i]
        event=rows[i][n]
        must(row[n]==r[i] and not any(row[n+1:-1]),'previous ages')
        if kind=='half':
            y=mul(unsigned(F(1,2)),event)
            other=y
            a=r[i]//2
        else:
            must(kind=='moment','unknown edit')
            y=moment(d,H/L,u,event)
            other=prob(sub(event,y))
            a=min(r[i],y[0]*Q//S)
        row[n:n+2]=[a,r[i]-a]
        ideals=rows[i][:n]+[y,other]+[(0,0)]*(L-2)+[rows[i][-1]]
        must(sum(t[0] for t in ideals)<=S<=sum(t[1] for t in ideals),'exact mass')
        def diff(pair,t):return max(abs(v-t*(S//Q)) for v in pair)
        eps=max(eps,sum(diff(pair,t) for pair,t in zip(ideals,row,strict=True)))
        er=max(er,diff(event,r[i]))
        must(sum(row)==Q and min(row)>=0 and sum(row[n:n+2])==r[i],'stored mass')
        log.append((y,other,a,r[i]-a))
    return (m,r,rows,eps,er),log

def decode(src,case):
    key=case['key']
    def decode_b64(b):return base64.b64decode(b.strip(),validate=True)
    if (src/(key+'.q48')).exists():
        payload=(src/(key+'.q48')).read_bytes()
        compressed=(src/(key+'.proof.z')).read_bytes()
    else:
        payload=zlib.decompress(decode_b64(json.loads((src/'Q48.json').read_bytes())[key]))
        compressed=decode_b64((src/'proofs'/(key+'.z.b64')).read_bytes())
    raw=zlib.decompress(compressed)
    must(seal(payload)==case['field'] and seal(raw)==case['proof'],'source changed')
    old=unpack(payload,case['L'])
    obj=json.loads(raw)
    must(obj['table_width']==S and old==(obj['stored_matrix'],obj['stored_reward']),'proof mismatch')
    return old,obj

def trial(out,case,old,obj,kind):
    key=kind+'_'+case['key']
    u=F(case['mu']);L=case['L']
    t=wall()
    field,delta=edit(u,L,kind,old,obj['transitions'])
    m,r,rows,ep,er=field
    path=out/(key+'.q48')
    keep(path,pack(m,r))
    b=path.read_bytes()
    a,z=unpack(b,L)
    must(a==m and z==r,'physical replay')
    field=(a,z,rows,ep,er)
    build=wall()-t
    tables=obj['reference'],obj['limits']
    proof=certificates(u,L,field,tables)
    runs=[evaluate(u,L,i,start,field,tables,proof) for i,start in enumerate(initial(L))]
    checkpoints=[]
    for i,run in enumerate(runs):
        for row,base in zip(run['rows'],obj['runs'][i]['rows'],strict=True):
            must(row['reference']==base['reference'] and row['k']==base['k'],'target changed')
            if not row['metric']:continue
            signed=F.from_float(row['forward'])*SHIFT
            item={k:row[k] for k in ('k','inside','forward','deviation','total','parts','float_forward')}
            item.update(initial=i,signed=[signed.__floor__()-row['reference'][1],signed.__ceil__()-row['reference'][0]],
                        old_deviation=base['deviation'],old_total=base['total'],old_inside=base['inside'])
            checkpoints.append(item)
    record=dict(delta=delta,proof=proof,runs=runs)
    raw=json.dumps(record,separators=(',',':'),sort_keys=True).encode()
    keep(out/(key+'.proof.z'),zlib.compress(raw))
    return dict(key=key,kind=kind,source=case['field'],field=seal(b),proof=seal(raw),
          bytes=len(b),build_ns=build,storage_l1=bound(F(ep,S)),storage_reward=bound(F(er,S)),
          R0_R1=[row[-2:] for row in delta],metrics=checkpoints,passed=all(t['passed'] for t in runs))

def main(src,out):
    out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(179,180))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def stop(sig,frame):raise TimeoutError('limit')
    signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGALRM,stop)
    signal.alarm(238)
    index=(src/'RESULTS.json').read_bytes()
    pins={v:seal((D/v).read_bytes()) for v in ['split.py','PLAN_ZH.md']}
    save(out,'START.json',dict(source=seal(index),pins=pins))
    start=wall();results=[]
    try:
        must(seal(index)==PIN,'results hash')
        meta=json.loads(index)
        for f,h in meta['pins'].items():must(seal((OLD/f).read_bytes())==h,'old module '+f)
        for case in meta['cases']:
            old,obj=decode(src,case)
            for kind in ['moment','half']:
                name=kind+'_'+case['key']
                save(out,name+'.start',counts.copy())
                x=trial(out,case,old,obj,kind)
                results.append(x)
                save(out,name+'.json',x)
                print(name,x['passed'],max(v['total'] for v in x['metrics'])/SHIFT,flush=True)
        must(len(results)==12 and sum(len(x['metrics']) for x in results)==72,'denominator')
        save(out,'RESULTS.json',dict(cases=results,calls=counts,source=PIN,pins=pins,elapsed_ns=wall()-start,
                unit='bounds and signed integer endpoints per 1e21',cpu_seconds=time.process_time(),
                rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    except Exception as e:
        save(out,'FAILED.json',dict(error=type(e).__name__,detail=str(e)[:128],calls=counts,done=len(results)))
        raise
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
