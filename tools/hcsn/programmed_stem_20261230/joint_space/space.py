"""One-shot accuracy and enclosure comparison for a spatial edit."""
import hashlib,os,signal,base64,resource,sys,json,zlib,time
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from basis import compile_pair,mag,S,F,Q,must,up,pack
from rational import counts
from flow import exact_dot,certificates,initial,unpack
from panel import evaluate,save,keep,seal,wall,bound,SHIFT
from split import decode,PIN,OLD
AGE=D.parent/'joint_age_split'

def measure(out,item,old,obj,rec,r,trans,er,kind):
    L=item['L'];u=F(item['mu'])
    key=kind+'_'+item['key']
    path=out/(key+'.q48')
    keep(path,pack(rec['matrix'],r))
    raw=path.read_bytes()
    matrix,reward=unpack(raw,L)
    must((matrix,reward)==(rec['matrix'],r),'physical')
    field=(matrix,reward,trans,rec['ep'],er)
    tables=(obj['reference'],obj['limits'])
    bounds=certificates(u,L,field,tables)
    n=len(trans)
    charge=0
    for k,step in enumerate(bounds):
        v=[b for a,b in tables[0][k][:n]]
        charge+=up(max(exact_dot(row,v) for row in rec['diffs']),S)
        step['cells']+=charge
    runs=[evaluate(u,L,i,a,field,tables,bounds) for i,a in enumerate(initial(L))]
    metrics=[]
    for i,run in enumerate(runs):
        for row in run['rows']:
            if not row['metric']:continue
            g=F.from_float(row['forward'])*SHIFT
            t={k:row[k] for k in ('k','inside','forward','deviation','total','parts','float_forward')}
            t.update(initial=i,signed=[g.__floor__()-row['reference'][1],g.__ceil__()-row['reference'][0]])
            metrics.append(t)
    diag=rec['diag']
    detail=dict(proof=bounds,runs=runs,diag=diag,spatial=rec['diffs'])
    data=json.dumps(detail,sort_keys=True,separators=(',',':')).encode()
    keep(out/(key+'.proof.z'),zlib.compress(data))
    return dict(key=key,kind=kind,L=L,source=item['field'],field=seal(raw),proof=seal(data),bytes=len(raw),
          negative_mass=bound(F(max(t['negative'][1] for t in diag),S)),storage_l1=bound(F(rec['ep'],S)),
          stored_moments=[bound(F(max(t['moments'][k] for t in diag),S)) for k in (0,1)],
          balance=[min(t['balance'] for t in diag),max(t['balance'] for t in diag)],
          metrics=metrics,passed=all(t['passed'] for t in runs))

def summarize(sets):
    def rank(table):
        cells=[(t['L'],row) for t in table for row in t['metrics']]
        must(len(cells)==36,'denominator')
        return [sum(r['deviation'] for _,r in cells),max(r['deviation'] for _,r in cells),
                *[max(r['total'] for j,r in cells if j==k) for k in (4,8)]]
    vals={name:rank(table) for name,table in sets.items()}
    q=sets['quadratic']
    versus={}
    for k,other in sets.items():
        if k=='quadratic':continue
        worse=[]
        for a,b in zip(q,other,strict=True):
            for x,y in zip(a['metrics'],b['metrics'],strict=True):
                must((a['L'],x['k'],x['initial'])==(b['L'],y['k'],y['initial']),'identity')
                if x['deviation']>y['deviation']:worse.append([a['key'],x['initial'],x['k']])
        versus[k]=dict(worse=worse,improved=[a<b for a,b in zip(vals['quadratic'],vals[k],strict=True)])
    ok=all(t['passed'] for t in q)
    return dict(sum_max_coarse_fine=vals,versus=versus,all_points=ok,
                passed=ok and all(all(versus[k]['improved']) for k in ['original','moment']))

def main(src,out):
    out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(179,180))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def stop(sig,frame):raise TimeoutError('resource limit')
    signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(238)
    pins={v:seal((D/v).read_bytes()) for v in ('basis.py','space.py','PLAN_ZH.md')}
    start=wall()
    index=(src/'RESULTS.json').read_bytes()
    prior=(AGE/'RESULTS.json').read_bytes()
    save(out,'START.json',dict(source=seal(index),prior=seal(prior),pins=pins))
    results=[];weights={}
    try:
        must(seal(index)==PIN and seal(prior)=='9d32c0083f2f228423ddaf9304034e762ac901e48332592cf8c27d12807a9f25','prior results')
        parent=json.loads(index)
        first=json.loads(prior)
        for d,v in [(OLD,parent),(AGE,first)]:
            for f,h in v['pins'].items():must(seal((d/f).read_bytes())==h,'pinned source')
        moment=[t for t in first['cases'] if t['kind']=='moment']
        original=[]
        for item,prev in zip(parent['cases'],moment,strict=True):
            key=item['key'];L=item['L']
            save(out,key+'.start',counts.copy())
            old,obj=decode(src,item)
            pair,r,rows,er,matched=compile_pair(F(item['mu']),L,old,obj)
            must(seal(matched)==prev['field'],'held age split')
            prev['L']=L
            original.append(dict(L=L,metrics=[dict(row,initial=t['initial']) for t in item['evaluations'] for row in t['metrics']]))
            for kind,rec in pair.items():
                t=measure(out,item,old,obj,rec,r,rows,er,kind)
                save(out,t['key']+'.json',t)
                results.append(t)
                weights[t['key']]=base64.b64encode(zlib.compress((out/(t['key']+'.q48')).read_bytes())).decode()
                print(t['key'],t['passed'],t['negative_mass']/SHIFT,max(x['deviation'] for x in t['metrics'])/SHIFT,flush=True)
        summary=summarize(dict(original=original,moment=moment,quadratic=results[::2],center=results[1::2]))
        save(out,'Q48.json',weights)
        save(out,'RESULTS.json',dict(cases=results,calls=counts,pins=pins,summary=summary,
             elapsed_ns=wall()-start,cpu_seconds=time.process_time(),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             unit='integer bounds, signed endpoints and sums per 1e21, balance in Q48 units'))
        print(summary['passed'],counts,flush=True)
    except Exception as e:
        save(out,'FAILED.json',dict(error=type(e).__name__,detail=str(e)[:120],done=len(results),calls=counts))
        raise
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
