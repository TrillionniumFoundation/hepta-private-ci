"""Check a preselected finite policy on the unused official train partition, without training."""
from roles import HERE,Reader,identity,np,need,hashlib,json
from author import write
from decide import choose
import sys,tarfile,io
from pathlib import Path
import wikisql as W


def selected():
    obj=json.loads((HERE/'SELECTION.json').read_bytes())
    need(obj==choose())
    plan=json.loads((HERE/'WRITES.json').read_bytes())
    need(plan==json.loads(json.dumps(write())))
    w=np.asarray(plan['weights'],dtype='i1')
    opts={'parent':np.zeros_like(w),'all':w}
    for key in ('zero_any_loss','joint'):
        u=np.zeros_like(w)
        s=obj['options'][key]['best']['active']
        for i in s:
            r=plan['edits'][i]['row']
            u[r]=w[r]
        opts[key]=u
    need(np.flatnonzero(opts['zero_any_loss'].any(1)).tolist()==[2])
    need(np.flatnonzero(opts['joint'].any(1)).tolist()==[1,2])
    return opts


def run(path):
    settings=selected()
    b=Path(path).read_bytes()
    need(hashlib.sha256(b).hexdigest()==W.PIN)
    sizes={'data/train.jsonl':10511763,'data/train.tables.jsonl':33179166}
    raw={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:bz2') as ar:
        for entry in ar:
            if entry.name not in sizes:continue
            need(entry.size==sizes[entry.name] and entry.name not in raw and entry.isfile())
            raw[entry.name]=ar.extractfile(entry).read()
    heads={}
    for line in raw['data/train.tables.jsonl'].splitlines():
        t=json.loads(line)
        heads[t['id']]=(t['header'],t['types'])
    target=raw['data/train.jsonl'].splitlines()
    m=Reader()
    results={k:[] for k in settings}
    roles=[]
    for line in target:
        record=json.loads(line)
        try: item=m.code(record['question'],*heads[record['table_id']])
        except ValueError:
            for dest in results.values():dest.append((-1,-1))
            roles.append(-1)
            continue
        j,a,r,i=item
        roles.append(r)
        base=m.base.read(a,'hia48'),j
        for k,w in settings.items():
            results[k].append(base if r<0 or not w[r].any() else m.run(item,w))
    results={k:np.asarray(v,dtype='i8') for k,v in results.items()}
    stamps={k:hashlib.sha256(v.astype('<i4').tobytes()).hexdigest() for k,v in results.items()}
    print(json.dumps(stamps,sort_keys=True),file=sys.stderr,flush=True)
    def answer(line):
        x=json.loads(line)['sql']
        return x['agg'],x['sel'],len(x['conds'])
    y=np.asarray([answer(row) for row in target],dtype='i8')
    def per_mode(key,act):
        p=results['parent']
        ok=(act==y[:,:2]).all(1)
        was=(p==y[:,:2]).all(1)
        gain=np.bincount(y[ok&~was,0],minlength=6)
        loss=np.bincount(y[~ok&was,0],minlength=6)
        changed=act[:,0]!=p[:,0]
        got=changed&(act[:,0]==y[:,0])
        lost=changed&(p[:,0]==y[:,0])
        allowed=np.flatnonzero(settings[key].any(1))
        need(np.all(np.isin(np.asarray(roles)[changed],allowed)))
        return dict(summary=W.score(act,y,p),weights=identity(settings[key]),
                    touched=int(np.isin(roles,allowed).sum()),by_class=[gain.tolist(),loss.tolist()],
                    op_gain=int(got.sum()),op_loss=int(lost.sum()),
                    primary=bool(gain.sum()>0 and not loss.sum() and not lost.sum()),
                    secondary=bool(gain.sum()>loss.sum() and (gain>=loss).all()))
    return dict(source=W.PIN,split='official_train_no_fitting',n=len(target),headers=len(heads),
                main='zero_any_loss',authority='DENY_ALL',external_actions=0,calls=m.base.calls,
                results={k:per_mode(k,v) for k,v in results.items()})


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
