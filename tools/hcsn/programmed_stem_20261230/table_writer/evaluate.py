"""Bounded evaluation of role-local, sequential, shuffled and unscoped writes."""
import sys,json,io,tarfile,hashlib
from collections import Counter
from pathlib import Path
from author import write
from roles import HERE,N,ROLES,Reader,identity,np,need,project
import wikisql as W

def data(file,part):
    if part=='test':return W.members(file)
    need(part=='dev')
    b=Path(file).read_bytes()
    need(hashlib.sha256(b).hexdigest()==W.PIN)
    sizes={'data/dev.jsonl':1570387,'data/dev.tables.jsonl':4652052}
    found={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:bz2') as ar:
        for item in ar:
            if item.name not in sizes: continue
            need(item.isfile() and item.name not in found and sizes[item.name]==item.size)
            f=ar.extractfile(item)
            found[item.name]=f.read()
            need(len(found[item.name])==item.size)
    need(set(sizes)==set(found))
    return found


def score(file,part):
    raw=(HERE/'WRITES.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest()=='5c6b4fefb5c691aeddef1b46207de334f975c5c3d3c4f7e1e4ef0c5f5384b80d')
    plan=json.loads(raw)
    need(raw==(json.dumps(write(),indent=1,sort_keys=True)+'\n').encode())
    w=np.asarray(plan['weights'],dtype=np.int8)
    rotated=np.roll(w,1,axis=0)
    pooled=np.tile(w.max(axis=0),(N,1))
    idx={s['row']:k for k,s in enumerate(plan['edits'])}
    m=Reader()
    out={k:[] for k in ('parent','edited','no_theta','static','rotated','pooled')}
    which=[]
    buf=data(file,part)
    headers={}
    for row in buf['data/'+part+'.tables.jsonl'].splitlines():
        obj=json.loads(row)
        headers[obj['id']]=(obj['header'],obj['types'])
    lines=buf['data/'+part+'.jsonl'].splitlines()
    for row in lines:
        obj=json.loads(row)
        try: item=m.code(obj['question'],*headers[obj['table_id']])
        except ValueError:
            for dest in out.values():dest.append((-1,-1))
            which.append(-1)
            continue
        col,a,r,i=item
        which.append(r)
        out['parent'].append((m.base.read(a,'hia48'),col))
        for k,b,mode in (('edited',w,'hia48'),('rotated',rotated,'hia48'),('pooled',pooled,'hia48'),
                         ('no_theta',w,'no_theta'),('static',w,'static')):
            out[k].append(m.run(item,b,mode))
    out={k:np.asarray(v,dtype='i8') for k,v in out.items()}
    base,final=out['parent'],out['edited']
    roles=np.array(which)
    changed=base[:,0]!=final[:,0]
    need(np.all(base[:,1]==final[:,1]) and np.all(np.isin(roles[changed],list(idx))))
    pins={k:hashlib.sha256(v.astype('<i4').tobytes()).hexdigest() for k,v in out.items()}
    if part=='test':
        original=json.loads((W.HERE/'TEST.json').read_bytes())
        need(pins['parent']==original['results']['hia48']['digest'])
    print(json.dumps(pins,sort_keys=True),file=sys.stderr,flush=True)
    def gold(line):
        row=json.loads(line)['sql']
        return row['agg'],row['sel'],len(row['conds'])
    labels=np.asarray([gold(x) for x in lines],dtype='i8')
    stats={k:W.score(v,labels,base) for k,v in out.items()}
    old,new=[np.all(x==labels[:,:2],axis=1) for x in (base,final)]
    steps=[]
    temp=base.copy()
    for edit in plan['edits']:
        r=edit['row']
        mask=roles==r
        temp[mask]=final[mask]
        a=(mask&new&~old)
        b=(mask&old&~new)
        steps.append(dict(role=ROLES[r],n=int(mask.sum()),changes=int((mask&changed).sum()),
                          gain=int(a.sum()),loss=int(b.sum()),pair=int((temp==labels[:,:2]).all(1).sum()),
                          op_gain=int((mask&(final[:,0]==labels[:,0])&changed).sum()),
                          op_loss=int((mask&(base[:,0]==labels[:,0])&changed).sum())))
    need(np.array_equal(temp,final))
    for edit in reversed(plan['edits']):
        mask=roles==edit['row']
        temp[mask]=base[mask]
    need(np.array_equal(temp,base))
    net=np.bincount(labels[new&~old,0],minlength=6)-np.bincount(labels[old&~new,0],minlength=6)
    return dict(part=part,scope='operator and column only',n=len(lines),weights=identity(w),
                hia_calls=m.base.calls,steps=steps,results=stats,delta_by_reference=net.tolist(),
                strict_class=bool(net.min()>=0 and net.sum()>0),strict_item=bool(np.all(new[old]) and new.sum()>old.sum()),
                source=W.PIN,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(score(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1))
