"""Three processes: dev edit, sealed evaluation, and post-only scoring of an already used second source."""
from pathlib import Path
import sys,base64,json,hashlib,zlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import write as E
import head as H
import numpy as np
from collections import Counter,defaultdict
from panel import public,receipts,pack,sha,old,cues_for,words,events,old_hints,support
import signals as S
from consume import models as old_model
def save(name,buf):
    f=D/name
    if type(buf)!=bytes:buf=pack(buf)+b'\n'
    if f.exists():assert f.read_bytes()==buf,name
    else:f.write_bytes(buf)
def load(name):return json.loads((D/name).read_bytes())
def encode(address,result,question):
    """Frozen agree candidate and old two-event coordinates -> the exact observation required by head.allow."""
    if address is None:
        if result['bound'][0]['agree'] is not None:raise ValueError('missing address')
        return None
    i,j=address
    if not (type(i)==type(j)==int and 0<=i<16 and 0<=j<128):raise ValueError('domain')
    if not result['bound'][0]['agree']:raise ValueError('no candidate')
    return H.observation((i+16*j,old_hints(result),events(result),*cues_for(words(question),support(result,'bound'))))
def data(root,tag):
    return [H.observation((*u,*t)) for u,t in public(root,tag)]
def labels(root,tag,x):
    return 2*np.asarray(receipts(root,tag,[(item[0],None) for item in x]),np.int64)-1
def compiler(root):
    S.os.environ['HEPTA_REPO_ROOT']=str(root)
    S.tempfile.tempdir=str(D)
    signs=sum((1<<i) for i,val in enumerate(S.baseline(root)) if val>0)
    example=[]
    for d in (2,3,4):
        for z in range(1<<d):
            t=tuple(((z>>j)&1)*((1<<20)-1) for j in range(d))
            example.append((0,0,t))
    live,_,_,trace=S.physical(example)
    assert np.array_equal(live,np.repeat(live[:,:,:1],20,axis=2))
    basis=H.quant(live[:,:,0]).astype('<i4').tobytes()
    table=old_model()[0]
    blob=H.HEADER.pack(H.MAGIC,0,76,len(table)//H.BASE.size,0)+signs.to_bytes(256,'little')+basis+table
    return H.parse(blob),trace
def checksum(rule):
    return sha(pack(sorted(rule.items())))
def write_models(models):
    save('FUSED.base64',base64.b64encode(models['continuous'].binary())+b'\n')
    # Other heads stored as exact integer delta bytes against a common parent.
    tail=len(models['parent'].binary())
    changes={key:base64.b64encode(zlib.compress(model.binary()[tail:],9)).decode() for key,model in models.items()}
    save('PATCHES.json',changes)
def recover():
    main=H.load()
    ref=main.prefix(0).binary()[16:]
    out={}
    for name,s in load('PATCHES.json').items():
        b=zlib.decompress(base64.b64decode(s,validate=True))
        d=H.DIM[name]
        header=H.HEADER.pack(H.MAGIC,H.FAMILY.index(name),d,len(main.old),len(b)//(2+4*d))
        out[name]=H.parse(header+ref+b)
    assert main.binary()==out['continuous'].binary()
    return out
def checks(X,models,rule):
    y=E.evaluate(X,models)
    y['exact']=np.asarray([rule.get(item,int(np.sign(p)))*H.UNIT for item,p in zip(X,y['parent'])],dtype=np.int64)
    ids={}
    for k,s in y.items():
        ids[k]=dict(logits=sha(s.astype('<i8').tobytes()),zero=int((s==0).sum()),minimum=float(abs(s).min()/H.UNIT))
    return y,ids
def outcomes(X,models,scores):
    signs=models['parent'].signs
    tie=np.asarray([2*((signs>>x[0])&1)-1 for x in X])
    return {k:np.where(v==0,tie,np.sign(v)) for k,v in scores.items()}
def performance(y,values):
    before=values['parent']
    result={}
    for name,t in values.items():
        good=int(sum((y>0)&(t>0)))
        bad=int(sum((y<0)&(t>0)))
        result[name]=dict(correct=good,wrong=bad,blocked=int(sum((y<0)&(t<0))),missed=int(sum((y>0)&(t<0))),
            added=int(sum((y>0)&(t>0)&(before<0))),lost=int(sum((y>0)&(t<0)&(before>0))),
            avoided=int(sum((y<0)&(t<0)&(before>0))),reopened=int(sum((y<0)&(t>0)&(before<0))),utility=good-4*bad)
    return result
def limits(X,y,values,dev=None):
    test={};tables={}
    specifications={'coarse':lambda x:x[:3],'order':lambda x:x[:4],'span':lambda x:(*x[:4],sum(x[4])),'full':lambda x:x}
    for k,fn in specifications.items():
        groups=defaultdict(Counter)
        for x,v in zip(X,y):groups[fn(x)][int(v)]+=1
        mixed=[i for i,x in enumerate(X) if len(groups[fn(x)])>1]
        tables[k]=dict(classes=len(groups),loss_floor=sum(min(v[-1],v[1]) for v in groups.values()),mixed=len(mixed))
        if k in ('coarse','span','full'):test[k+'_mixed']=mixed
    if dev is not None:
        known=set(dev)
        old=set(v[:3] for v in dev)
        test['novel_full']=[i for i,x in enumerate(X) if x not in known]
        test['novel_coarse']=[i for i,x in enumerate(X) if x[:3] not in old]
    subsets={k:dict(n=len(r),metrics=performance(y[r],{u:z[r] for u,z in values.items()})) for k,r in test.items()}
    return dict(arms=performance(y,values),information=tables,subsets=subsets)
def validate():
    s=load('LOCK.json')
    for name,h in s.items():assert sha((D/name).read_bytes())==h,name
    return sha(pack(s))
def edit(root):
    code=validate()
    X=data(root,'dev')
    parent,trace=compiler(root)
    y=labels(root,'dev',X)
    models,logs=E.build(X,y,parent)
    rule=E.exact_rule(X,y)
    v=E.evaluate(X,models,y,logs)
    scored,readings=checks(X,models,rule)
    assert all(np.array_equal(s,scored[k]) for k,s in v.items())
    assert readings['parent']['logits']==S.js(S.D/'DEV.json')['checks']['field']['raw']
    result=limits(X,y,outcomes(X,models,scored))
    assert all(row['lost']==row['reopened']==0 for row in result['arms'].values())
    weights={k:dict(bytes=len(m.binary()),digest=sha(m.binary()),patches=len(m.patches),
        locations=len({a for a,w in m.patches})) for k,m in models.items()}
    release=dict(code=code,tag='dev',data=sha(pack(X)),models=weights,exact=checksum(rule),table=trace,
                readings=readings,stats=result)
    write_models(models)
    save('EDITS.json',logs)
    save('DEV.json',release)
    print('closed',sha(pack(release)),weights['continuous'])
def transfer(root,score):
    assert validate()==load('DEV.json')['code']
    dev=load('DEV.json')
    prior=data(root,'dev')
    assert sha(pack(prior))==dev['data']
    rule=E.exact_rule(prior,labels(root,'dev',prior))
    assert checksum(rule)==dev['exact']
    models=recover()
    assert all(sha(m.binary())==dev['models'][k]['digest'] for k,m in models.items())
    X=data(root,'new')
    values,receipts=checks(X,models,rule)
    assert receipts['parent']['logits']==S.js(S.D/'BLIND.json')['checks']['field']['raw']
    frozen=dict(dev=sha(pack(dev)),inputs=sha(pack(X)),tag='new',readings=receipts)
    if not score:
        save('BLIND.json',frozen)
        print('blind',sha(pack(frozen)))
        return
    assert load('BLIND.json')==frozen
    y=labels(root,'new',X)
    result=limits(X,y,outcomes(X,models,values),prior)
    save('TRANSFER.json',dict(sealed=sha(pack(frozen)),stats=result))
    print('score',sha(pack(result)))
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise ValueError('mode and source root required with assertions')
    mode=sys.argv[1]
    root=Path(sys.argv[2]).resolve()
    if mode=='dev':edit(root)
    elif mode in ('blind','score'):transfer(root,mode=='score')
    else:raise ValueError('unsupported operation')
