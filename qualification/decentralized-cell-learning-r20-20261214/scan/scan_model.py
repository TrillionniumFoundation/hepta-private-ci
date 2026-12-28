"""Independent float64 attention and canonical public SCAN split. Never import archived Python."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
from archive import *
import argparse,time,sys
import numpy as np

TOK=('PAD','BOS','SEP','OUT','walk','look','run','jump','turn','left','right','opposite','around',
     'twice','thrice','and','after')
ACT=('I_WALK','I_LOOK','I_RUN','I_JUMP','I_TURN_LEFT','I_TURN_RIGHT','END')
EMB='tok_emb.weight'
HEAD='head.weight'
BIAS='head.bias'
PARENT='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
CHILD='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
TEST='32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a'
PRED_PARENT='7e6baf9b891f397e04fdf010619921ce6ceb95bd46f74033f0b09313003eace3'
PRED_CHILD='a967da86d5b3234166780504e8201141a3d2bd977da5e48b8961608e1c7c2f83'
SIZE=16
def canonical(arrays):
    h=hashlib.sha256()
    for k,a in sorted(arrays.items()):
        for part in (k,a.dtype.str,','.join(map(str,a.shape))):
            h.update(part.encode()+b'\0')
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()

def npz(b):
    with np.load(io.BytesIO(b),allow_pickle=False) as z:return {k:z[k] for k in z.files}

def lines(b):
    out={}
    for line in b.decode().splitlines():
        assert line.startswith('IN: ')
        command,acts=line[4:].split(' OUT: ')
        target=tuple(ACT.index(a) for a in acts.split())
        if command in out:assert out[command]==target
        out[command]=target
    return out

def encode(commands,targets,idx):
    n=len(commands)
    x=np.zeros((n,59),dtype='i8')
    y=np.full_like(x,-1)
    sizes=[]
    for i,c in enumerate(commands):
        words=c.split()
        a=targets[c]
        start=2+len(words)
        x[i,:start]=[1]+[TOK.index(w) for w in words]+[2]
        x[i,start:start+48]=3
        y[i,start:start+48]=list(a)+[6]*(48-len(a))
        sizes.append((idx[c],1 if 'jump' in words else 2,len(words),len(a)))
    j,part,ncmd,nact=np.array(sizes,dtype='i8').T
    return dict(x=x,y=y,idx=j,part=part,n_cmd=ncmd,n_act=nact)

def splits(files):
    source=lines(files.get(SCAN+'tasks.txt'))
    train=lines(files.get(SCAN+'add_prim_split/tasks_train_addprim_jump.txt'))
    test=lines(files.get(SCAN+'add_prim_split/tasks_test_addprim_jump.txt'))
    assert len(source)==20910 and not test.keys()&train.keys() and {**test,**train}==source
    old=sorted(train.keys()-{'jump'})
    new=sorted(test)
    rng=np.random.default_rng([100,1301])
    a=rng.permutation(len(old))
    b=np.array_split(rng.permutation(len(new)),3)
    old_parts=[sorted(old[k] for k in a[t*1000:(t+1)*1000]) for t in range(3)]
    new_parts=[sorted(new[k] for k in row) for row in b]
    idx={name:i for i,name in enumerate(sorted(source))}
    def materialize(seq):return encode(seq,source,idx)
    info=json.loads(files.get(BASE+'private.json'))
    select=materialize(new_parts[1])
    assert canonical(select)==info['vselect_content_sha256']
    assert canonical(materialize(old_parts[1]))==info['oldselect_content_sha256']
    final=materialize(new_parts[2]+old_parts[2])
    assert canonical(final)==TEST and len(final['x'])==3568
    return materialize(new_parts[0]),select,final

def load(archive,index):
    f=Files(archive,index)
    assert sha(f.get(BASE+'forward.py'))=='ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0'
    parent=npz(f.get(BASE+'model.npz'))
    assert canonical(parent)==PARENT and sum(v.size for v in parent.values())==803975
    assert all(v.dtype==np.float32 and np.isfinite(v).all() for v in parent.values())
    child=dict(parent)
    deltas=npz(f.get('bounded64-v1/execution/replay/run/out/deltas.npz'))
    assert set(deltas)=={EMB,HEAD,BIAS}
    for k,d in deltas.items():
        child[k]=(parent[k].astype('f8')+d).astype('f4')
    assert canonical(child)==CHILD and support(parent,child)==257
    evidence=npz(f.get(BASE+'evidence.npz'))
    check,select,test=splits(f)
    return parent,child,evidence,check,select,test

def support(a,b):
    assert set(a)==set(b)
    return int(sum(np.count_nonzero(v!=b[k]) for k,v in a.items() if v is not b[k]))

def norm(h,p,key):
    z=h-h.mean(2,keepdims=True)
    return z/np.sqrt((z*z).mean(2,keepdims=True)+1e-5)*p[key+'.weight']+p[key+'.bias']

def affine(x,p,key):return x@p[key+'.weight'].T+p[key+'.bias']

def hidden(x,p):
    n=len(x)
    assert 0<n<=SIZE and x.shape==(n,59) and x.min()>=0 and x.max()<=16
    h=p[EMB][x]+p['pos_emb.weight']
    for i in range(1,5):
        k=f'b{i}.'
        z=norm(h,p,k+'ln1')
        q,r,v=[affine(z,p,k+'attn.'+letter).reshape(n,59,4,32).swapaxes(1,2) for letter in 'qkv']
        scores=q@r.swapaxes(-1,-2)/np.sqrt(32.)
        scores=np.where(x[:,None,None,:]==0,-np.inf,scores)
        a=np.exp(scores-scores.max(-1,keepdims=True))
        a/=a.sum(-1,keepdims=True)
        mixed=(a@v).swapaxes(1,2).reshape(n,59,128)
        h+=affine(mixed,p,k+'attn.o')
        z=norm(h,p,k+'ln2')
        h+=affine(np.maximum(affine(z,p,k+'mlp.fc1'),0.),p,k+'mlp.fc2')
    return norm(h,p,'ln_f')

def batches(x,p):
    params={k:a.astype('f8') for k,a in p.items()}
    for start in range(0,len(x),SIZE):
        rows=x[start:start+SIZE]
        yield hidden(rows,params)

def logits(h,p):
    return (h@p[HEAD].astype('f8').T+p[BIAS].astype('f8')).astype('f4')

def predict(x,p):
    return np.vstack([logits(h,p).argmax(-1) for h in batches(x,p)])

def accuracy(y,p):
    assert p.shape==y.shape and ((y!=-1).sum(1)==48).all()
    fail=(y!=-1)&(p!=y)
    return dict(n=len(p),exact=int((~fail.any(1)).sum()),wrong_slots=int(fail.sum()))

def metrics(test,pred):
    out={}
    for i,k in enumerate(('new','old'),1):
        j=test['part']==i
        out[k]=accuracy(test['y'][j],pred[j])
    out['sha']=canonical(dict(new=pred[:2568],old=pred[2568:]))
    return out

def options():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--index',type=Path)
    parser.add_argument('--verify',action='store_true')
    return parser.parse_args()

def check_reference(archive,index):
    parent,child,evidence,_,_,test=load(archive,index)
    proof={}
    for group in ('prim','old'):
        x=evidence['x_'+group]
        p=predict(x,parent)
        spot=x==3
        assert np.array_equal(p[spot],evidence['pred_'+group][spot])
    for name,model,expected in [('parent',parent,PRED_PARENT),('child',child,PRED_CHILD)]:
        start=time.process_time()
        row=metrics(test,predict(test['x'],model))
        assert row['sha']==expected,row
        proof[name]=dict(model=canonical(model),**row,cpu_seconds=round(time.process_time()-start,6))
        print(name,row,file=sys.stderr,flush=True)
    return proof

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    proof=check_reference(args.archive,args.index)
    if args.verify:
        old=json.loads((ROOT/'reference.json').read_text())
        for z in (old,proof):
            for row in z.values():row.pop('cpu_seconds')
        assert old==proof
        print('verified public parent and child')
    else:print(json.dumps(proof,sort_keys=True,indent=2))
