"""Remove a spurious precondition using an explicit simulator-only intervention, holding slots fixed."""
from pathlib import Path
import sys,json,hashlib,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'native'))
from runtime import compiler,head,affine,env_step,source,DOMAINS
from compose import hia,collect,fit,merge

def run(base,hepta):
    catalog=json.loads((HERE.parent/'compose'/'operators.json').read_bytes())
    table={}
    edits=[]
    probes=accepted=words=outside=0
    with tempfile.TemporaryDirectory() as wd:
        wd=Path(wd)
        compile_one=compiler(hepta,wd)
        for d in DOMAINS:
            files,env,m,logs=source(base,d)
            traces=[log[:16] for log in logs]
            initial=[collect(t) for t in traces]
            extra=[]
            for op,r in sorted(m.items()):
                assert not r.forbid and env[op].pre<=r.pre
                args=tuple(range(r.n))
                for term in sorted(r.pre):
                    probes+=1
                    x=r.pre-{term}
                    try:
                        dst=env_step(env[op],x)
                    except ValueError:continue
                    extra.append(((op,args),x,dst))
                    accepted+=1
            fixed=fit(merge(initial+[collect(extra)]))
            assert fixed==env
            assert fit(merge(initial))==m
            for op,r in sorted(m.items()):
                key=d+'/'+op
                atoms=[tuple(t) for t in catalog[key]['slots']]
                _,original,_=hia(r)
                assert original==catalog[key]['source']
                new=fixed[op]
                _,lines,_=hia(new,layout=atoms)
                raw=head(atoms,new)
                pred=affine(raw,len(atoms))
                old=affine(head(atoms,r),len(atoms))
                prog=('\n'.join(lines)+'\n').encode()
                fn,digest=compile_one(wd/f'kernel{len(table)}.so',prog)
                changes=[]
                for i in range(len(pred)):
                    words+=1
                    x=frozenset(a for j,a in enumerate(atoms) if i>>j&1)
                    if env[op].pre<=x:
                        t=env_step(env[op],x)
                        val=sum(1<<j for j,a in enumerate(atoms) if a in t)
                    else:val=65535
                    assert val==fn(i)==pred[i]
                    if old[i]!=val:changes.append([i,int(old[i]),val])
                for i in (len(pred),2**32-1):
                    assert fn(i)==65535
                    outside+=1
                if changes:
                    edits.append(dict(key=key,changes=changes,slots=atoms,source=lines,
                         removed=sorted(r.pre-new.pre)))
                table[key]=dict(machine=digest,q24=hashlib.sha256(raw).hexdigest(),count=len(pred))
    assert len(table)==14 and words==720 and accepted==1 and len(edits)==1
    assert edits[0]['changes']==[[29,65535,30],[31,65535,30]]
    return dict(all_slots=words,boundaries=outside,probes=probes,accepted=accepted,edits=edits,summary=table)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2))
