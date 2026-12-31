"""Fresh-grid transfer of the distance operator. No parameter search."""
from pathlib import Path
import os,sys,signal,resource,time,hashlib,json,zlib,base64
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_space'))
from basis import compile_pair,edit,pack,must,S,Q,F
from rational import counts
from flow import references,compile_grid,unpack,grid,certificates,count,exact_dot,H
from panel import save,keep,seal,bound,SHIFT,wall
L=6
MUS=(-290,-117,31,163,287)
OFF=(3,19,71,143,317,521,765,1117,1753,2457,3733,3993)
TIMES=(1,4,8,17,25,35)
ARMS=('original','moment','center','quadratic')
def selector(x,d):
    if d<x[0]:return [(0,F(1))]
    if d>x[-1]:return [(len(x)-1,F(1))]
    b=next(k for k,y in enumerate(x) if y>=d)
    must(b>0 and x[b]!=d,'off grid')
    w=(d-x[b-1])/(x[b]-x[b-1])
    return [(b-1,1-w),(b,w)]

def metrics(u,field,table):
    # cells/parts are not used for the new spatial rows.
    proof=certificates(u,L,field,table)
    x,_=grid(L)
    matrix,reward=field[:2]
    v=[0]*len(matrix)
    den=1
    score=[];stress=[]
    for k in range(1,max(TIMES)+1):
        v=[t*den+exact_dot(a,v) for a,t in zip(matrix,reward,strict=True)]
        den*=Q
        if k not in TIMES:continue
        a=table[0][k];e=proof[k-1]['defect']
        for j in range(len(v)-1):
            err=max(abs(F(v[j],den)-F(z,S)) for z in a[j])
            must(err<=F(e[j],S),'node certificate')
            score.append((k,j,bound(err),bound(F(e[j],S))))
        for key in OFF:
            d=F(key,1000)
            w=selector(x,d)
            real=count(d,k*H/L,u)
            true=[sum(b*a[j][h] for j,b in w) for h in (0,1)]
            interp=max(abs(true[0]-real[1]),abs(true[1]-real[0]))/S
            chain=sum(b*e[j] for j,b in w)/S
            stored=sum(b*v[j] for j,b in w)/den
            err=max(abs(stored-F(t,S)) for t in real)
            must(err<=interp+chain,'off grid certificate')
            stress.append((k,key,bound(err),bound(interp+chain),bound(interp),bound(chain)))
    must(len(score)==348 and len(stress)==72,'rows')
    return score,stress

def agg(values):
    worst=max(values,key=lambda t:t[2])
    largest=max(values,key=lambda t:t[3])
    return dict(n=len(values),passed=sum(z[3]*100<=SHIFT for z in values),
        sum_abs=sum(z[2] for z in values),max_abs=worst[2],max_defect=largest[3],
        worst=worst,largest=largest)

def process(out):
    records={name:[[],[]] for name in ARMS}
    fields={}
    for i,milli in enumerate(MUS):
        u=F(milli,1000)
        save(out,'start%d.json'%i,counts.copy())
        initial=compile_grid(u,L)
        p,r,rows,_,_=initial
        moment,_=edit(u,L,'moment',(p,r),rows)
        pair,rr,rs,er,parent=compile_pair(u,L,(p,r),dict(transitions=rows))
        must(parent==pack(*moment[:2]) and rr==r and rs==rows,'age split')
        blocks=dict(original=initial,moment=moment)
        for name,v in pair.items():blocks[name]=(v['matrix'],r,rows,v['ep'],er)
        # No future reference values are instantiated until all four matrices exist.
        recovered={}
        for name in ARMS:
            group=blocks[name]
            label='%s_%d'%(name,i)
            file=out/(label+'.q48')
            keep(file,pack(*group[:2]))
            z=file.read_bytes()
            a,b=unpack(z,L)
            must((a,b)==group[:2],'storage')
            fields[label]=dict(sha=seal(z),data=base64.b64encode(zlib.compress(z)).decode())
            recovered[name]=(a,b,*group[2:])
        tables=references(u,L)
        for name in ARMS:
            node,off=metrics(u,recovered[name],tables)
            for j,part in enumerate([node,off]):records[name][j].extend([list(row)+[milli] for row in part])
            print(milli,name,agg(node)['max_defect']/SHIFT,agg(off)['max_defect']/SHIFT,flush=True)
    save(out,'Q48.json',fields)
    result={}
    for i,split in enumerate(['nodes','off']):
        rows={name:v[i] for name,v in records.items()}
        stats={name:agg(v) for name,v in rows.items()}
        comparisons={}
        for name in ARMS[:3]:
            vs=rows[name];q=rows['quadratic']
            must(all(x[:2]==y[:2] and x[-1]==y[-1] for x,y in zip(vs,q,strict=True)),'pairs')
            comparisons[name]=dict(worse=sum(b[2]>a[2] for a,b in zip(vs,q,strict=True)),
                improved=all(stats['quadratic'][f]<stats[name][f] for f in ('sum_abs','max_abs','max_defect')))
        if i==1:
            for name,rows1 in rows.items():
                stats[name]['details']={str(d):agg([z for z in rows1 if z[1]==d]) for d in OFF}
        result[split]=dict(stats=stats,vs=comparisons)
    info=result['nodes']
    result['pass_nodes']=info['stats']['quadratic']['passed']==1740 and all(info['vs'][k]['improved'] for k in ARMS[:2])
    payload=json.dumps(records,separators=(',',':'),sort_keys=True).encode()
    keep(out/'POINTS.z.b64',base64.b64encode(zlib.compress(payload))+b'\n')
    result['points_sha']=seal(payload)
    return result

def run(out):
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(179,180))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def stop(sig,frame):raise TimeoutError('limit')
    signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(238)
    out.mkdir(exist_ok=False)
    names=['joint_space/basis.py','joint_age_split/split.py','joint_renewal/flow.py','joint_renewal/rational.py',
           'joint_renewal/panel.py','joint_space_transfer/transfer.py','joint_space_transfer/PLAN_ZH.md']
    pins={name:seal((D.parent/name).read_bytes()) for name in names}
    save(out,'START.json',pins)
    t=wall()
    try:
        result=process(out)
        result.update(calls=counts,pins=pins,elapsed_ns=wall()-t,cpu_seconds=time.process_time(),
                      rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(out,'RESULTS.json',result)
        print(result['pass_nodes'],counts,flush=True)
    except Exception as ex:
        save(out,'FAILED.json',dict(error=type(ex).__name__,detail=str(ex)[:128],calls=counts))
        raise
if __name__=='__main__':run(Path(sys.argv[1]))
