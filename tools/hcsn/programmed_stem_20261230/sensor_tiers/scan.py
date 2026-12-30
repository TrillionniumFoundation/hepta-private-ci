"""Full unpruned F32 scan, three nested sizes and the identity bank."""
from pathlib import Path
import sys,json
from types import FunctionType
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_stem.compare import SPEAKERS,D,Record,tag,source,opt,check,panel,reserve as second
from orbit_field import verify as third
from orbit_field import select_child as S
from sensor_tiers import bank
import time

def groups():
    result={}
    for s in SPEAKERS:
        names=[]
        for d in range(10):
            key=lambda n:tag(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode())
            names.extend(sorted((f'{d}_{s}_{i}.wav' for i in range(50)),key=key)[20:26])
        result[s]=names
    check(set(sum(result.values(),[])).isdisjoint(D.audio_cell.names_for('fit')))
    return result


def reserve(root,used):
    pen,yp=D.pen_cell.read_rows(root,'test')
    a=(root/'optdigits.tes').read_bytes()
    check(tag(a)=='6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')
    grid,yi=opt.sensor(a,1797),opt.labels(a,1797)
    def bins(labels,k):
        rank=lambda i:tag(f'digit-pipeline-v1:{k}:{i}'.encode())
        return [sorted(map(int,np.flatnonzero(labels==d)),key=rank)[146:170] for d in range(10)]
    p,g=bins(yp,'pen'),bins(yi,'optical')
    load=FunctionType(source.load.__code__,{**source.load.__globals__,'groups':groups})
    audio=load(root/'fourthraw',root/'fsdd/FSDD_RECORDING_PINS.json')
    rows=[]
    meta=[]
    for s,(pcm,lengths,y) in audio.items():
        for w,n,d in zip(pcm,lengths,map(int,y),strict=True):
            ip,ii=p[d].pop(0),g[d].pop(0)
            rows.append(Record(np.rint(50*(pen[ip]+1)),grid[ii],np.rint(w[:n]*32768).astype('<i2')))
            meta.append((d,s,ip,ii))
    check(len(rows)==240 and all(len({r[j] for r in used+meta})==1700 for j in (2,3)))
    names=sorted(sum(groups().values(),[]))
    return rows,meta,tag(b''.join((root/'fourthraw'/n).read_bytes() for n in names))




def data_panels(folder):
    a,m=panel(folder)
    b,n,bid=second(folder,m)
    c,p,cid=third.reserve(folder,m+n)
    d,q,did=reserve(folder,m+n+p)
    check(set(groups())==set(third.groups()))
    for s in groups():
        check(set(groups()[s]).isdisjoint(third.groups()[s]+S.C.groups()[s]))
    return [(a,m),(b,n),(c,p),(d,q)],dict(second=bid,third=cid,fourth=did)


def score(top,records,gold,op):
    results=[]
    ranks=[]
    offset=0
    for rows,meta in records:
        n=len(rows)
        views={k:[list(S.ranked(r)) for r in a[offset:offset+n]] for k,a in zip(D.MODES,top,strict=True)}
        check(len(views['pen'])==n)
        out=S.measure({k+'_base':a for k,a in views.items()},meta,S.PARENT,op)
        results.append(out)
        ranks.append(np.array([[S.unique(row) if S.unique(row) is not None else -1 for row in views[k]]
                              for k in D.MODES],dtype=int))
        offset+=n
    check(offset==len(gold))
    return results,ranks


def compare(results,ranks,previous,gold):
    r0,p0=previous
    out=[]
    i=0
    for r,p,b,u in zip(results,ranks,r0,p0,strict=True):
        y=gold[i:i+r['n']]
        ch=S.delta(r,b)
        ch['by_sensor']={k:dict(gains=int(np.sum((x==y)&(old!=y))),
                                losses=int(np.sum((x!=y)&(old==y))),
                                changed=int(np.sum(x!=old)))
                         for k,x,old in zip(D.MODES,p,u,strict=True)}
        out.append(ch)
        i+=r['n']
    return dict(panels=out,passed=all(a['passed'] for a in out))


def inspect_table(scores,row,classes,base,keys):
    start=0
    for d,count in enumerate(classes):
        part=scores[:,start:start+count]
        j=np.argmax(part,axis=1)
        v=part[np.arange(len(j)),j]
        win=v>row[:,d]
        row[win,d]=v[win]
        keys[win,d]=base+start+j[win]
        start+=count
    check(start==scores.shape[1])


def scan(folder,weights):
    raw=(HERE/'BANK.json').read_bytes()
    check(tag(raw)=='dfdffc15c1cecb07df6a7a4e93cc2619d9b28aa49b892cdb43c03555322cdf6c')
    config=json.loads(raw)
    check(config['source']==tag(Path(bank.__file__).read_bytes()) and
          config['shape']==list(bank.SHAPE) and len(config['shards'])==190)
    panels,pins=data_panels(folder)
    rows=[r for group,_ in panels for r in group]
    gold=np.array([m[0] for _,meta in panels for m in meta])
    size=len(rows)
    check(size==1700)
    x=(bank.pen_features(np.stack([r.pen for r in rows])/50.-1),
       D.optical(np.stack([r.optical for r in rows])),D.voice([r.voice for r in rows]))
    queries=[bank.kernel(v) for v in x]
    qerr=[float(np.max(abs(D.field(v,'full')-q))) for v,q in zip(x,queries,strict=True)]
    check(max(qerr)<=2**-22)
    op=S.PulseGate()
    out={}
    nrows=np.array(bank.ROWS)*bank.GROUP
    offsets=np.r_[0,np.cumsum(nrows)]
    def buffers():
        return (np.full((3,size,10),-np.inf,dtype='<f4'),np.full((3,size,10),-1,dtype='i8'))
    top,ids=buffers()
    baseline,baseline_ids=buffers()
    used=total_ns=0
    last=None
    for i,pin in enumerate(config['shards']):
        t=time.perf_counter_ns()
        b=(weights/bank.name(i)).read_bytes()
        check(pin['id']==i and tag(b)==pin['sha256'])
        w=np.frombuffer(b,'<f4').reshape(bank.SHAPE)
        check(np.isfinite(w).all())
        for m,q in enumerate(queries):
            s,e=offsets[m:m+2]
            values=q@w[s:e].T
            check(np.isfinite(values).all())
            used+=values.size
            counts=np.array(config['classes'][m])
            if i==0:
                inspect_table(values[:,::bank.GROUP],baseline[m],counts,0,baseline_ids[m])
            inspect_table(values,top[m],counts*bank.GROUP,i*bank.SHAPE[0]+s,ids[m])
            del values
        total_ns+=time.perf_counter_ns()-t
        if i==0:
            origin=score(baseline,panels,gold,op)
            out['identity']=dict(panels=origin[0],rows=sum(bank.ROWS),
                                 digest=tag(baseline.tobytes()),gaps=(np.diff(np.sort(baseline)[:,:,-2:]).min(1).ravel()).tolist())
            last=origin
        if i+1 in bank.SIZES:
            tier=bank.SIZES[i+1]
            check(used*384==config['tiers'][tier]['scalars']*size)
            check(ids.min()>=0 and np.all(top>=baseline))
            r,p=score(top,panels,gold,op)
            winners=np.take_along_axis(ids,np.argmax(top,axis=2)[:,:,None],axis=2)
            out[tier]=dict(rows=(i+1)*bank.SHAPE[0],dot_products=used,mac=used*384,
                selected_class_keys=len(np.unique(ids)),selected_leader_keys=len(np.unique(winners)),
                gaps=np.diff(np.sort(top)[:,:,-2:]).min(1).ravel().tolist(),
                score_digest=tag(top.tobytes()),key_digest=tag(ids.tobytes()),panels=r,
                vs_identity=compare(r,p,origin,gold),vs_previous=compare(r,p,last,gold),
                cumulative_wall_ns=total_ns)
            last=r,p
            print(tier,used,total_ns,flush=True,file=sys.stderr)
    return dict(versions=out,sources=pins,query_max_errors=qerr,hia=op.op.calls,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(scan(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
