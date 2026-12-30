"""64-way home routing. Both domain and action responses are written by hand.
Evaluation labels are taken from the input filenames, not passed to the models.
"""
from pathlib import Path
from hashlib import sha1,sha256
import argparse
import json
import os
import numpy as np
from hia_q38 import CarryNative, S, Q
import home_field
import forge
import batched

HERE=Path(__file__).resolve().parent
SIZE='0.1B'
PARENT=HERE/'weights'/(SIZE+'.json')
ROWS=tuple((j,j+16,S//2,S//2,0) for j in range(16))+((0,)*5,)*4
Z=(0,)*20


def compile_weights(path):
    names,vocab,field,default=home_field.build()
    basis=forge.Body(SIZE).basis
    decoder=np.asarray((8./np.sqrt(1024))*basis[:,:32].T,dtype='<f4')
    with path.open('xb') as f:
        np.savez_compressed(f,names=np.array(names),vocab=np.array(vocab),field=field,
                            default=default,decoder=decoder,rows=np.array(ROWS,dtype='<i8'),
                            parent=np.array(forge.sha(PARENT)))


def restore(path):
    with np.load(path,allow_pickle=False) as z:
        if z['parent'].item()!=forge.sha(PARENT) or not np.array_equal(z['rows'],ROWS):
            raise ValueError('wrong parent or aggregation')
        return z['names'].tolist(),z['vocab'].tolist(),z['field'],z['default'],z['decoder']


def load_fixture(source,names):
    fixtures=json.loads((HERE/'home_index.json').read_text())['files']
    if set(fixtures)!={name+'.txt' for name in names}:
        raise ValueError('unexpected domain')
    lines=[]
    truth=[]
    for i,n in enumerate(names):
        path=source/(n+'.txt')
        raw=path.read_bytes()
        if sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=fixtures[path.name]:
            raise ValueError('source mismatch '+path.name)
        for item in raw.decode('utf-8-sig').splitlines():
            if item.strip():
                lines.append(item.strip())
                truth.append(i)
    order=np.random.default_rng(290642).permutation(len(lines))
    return [lines[i] for i in order],np.array(truth)[order]


def body(root,events,decoder):
    folder=root/SIZE
    if forge.sha(folder/'manifest.json')!=forge.sha(PARENT):
        raise ValueError('parent')
    manifest=json.loads(PARENT.read_text())
    if manifest['source']!=forge.pin():
        raise ValueError('pin')
    cfg=forge.program.config_for(SIZE)
    seen=set()
    def read(k):
        p=folder/(k+'.npy')
        if forge.sha(p)!=manifest['tensors'][k]['sha256']:
            raise ValueError('unverified weights')
        seen.add(k)
        return np.load(p,allow_pickle=False)
    projection=read('input_projection.weight')
    if not np.array_equal(decoder,64./cfg.width*projection.T):
        raise ValueError('decoding matrix')
    x=batched.linear(events.reshape(-1,2,32),projection,read('input_projection.bias'))
    for layer in range(cfg.layers):
        w={k+'.'+t:read(f'blocks.{layer}.{k}.{t}') for k in ('drive','time','gate','out')
           for t in ('weight','bias')}
        for j in range(0,len(x),256):
            x[j:j+256]=batched.layer(x[j:j+256],w,cfg)
    if seen!=set(manifest['tensors'])-{'ink.weight'}:
        raise ValueError('coverage')
    decoded=(x.reshape(-1,cfg.width)@decoder.T).reshape(events.shape)
    error=float(abs(decoded-events).max())
    if not np.isfinite(decoded).all() or error>=1/64:
        raise ArithmeticError('exceeds symbol half-gap')
    return decoded,error


def aggregate(events,engine):
    raw=np.rint(events*32).astype('i8')
    if raw.min()<0 or raw.max()>31:
        raise ValueError('lattice')
    x=(raw.transpose(0,1,3,2).reshape(-1,16,2).transpose(0,2,1).reshape(-1,32))*(Q//32)
    out=[]
    for v in x.tolist():
        y,c=engine.step(v,ROWS,Z)
        if any(c):
            raise ArithmeticError('nonzero residual')
        out.append(y[:16])
    scores=np.array(out).reshape(-1,64)
    if not np.array_equal(scores,raw.sum(2).reshape(-1,64)*(Q//64)):
        raise ArithmeticError('native mismatch')
    return scores//(Q//64)


def choose(lines,weights,root):
    import hwu_reference
    names,vocab,field,default,decoder=weights
    x=home_field.encode(lines,vocab,field,default)
    decoded,error=body(root,x,decoder)
    engine=CarryNative()
    full=aggregate(decoded,engine)
    domain,action=(x*32).transpose(2,0,1,3).reshape(2,-1,64)
    if not np.array_equal(full,domain+action):
        raise ArithmeticError('reference change')
    independent=np.array([names.index(k) for k in hwu_reference.predict(list(lines))])
    native=full.argmax(1)
    top=np.sort(full,axis=1)
    margin=top[:,-1]-top[:,-2]
    confident=(top[:,-1]>=24)&(margin>=5)
    agree=native==independent
    arms=dict(domain=domain.argmax(1),verb=action.argmax(1),direct=(domain+action).argmax(1),
              native=native,reference=independent,hybrid=np.where(confident,native,independent))
    masks=dict(confident=confident,agreement=agree,both=confident&agree)
    return arms,masks,dict(native_calls=engine.calls,max_error=error,exact_lattice=True,
                            all_zero=int((top[:,-1]==0).sum()),ties=int((margin==0).sum()),
                            input_sha256=sha256(x.tobytes()).hexdigest())


def metric(y,pred,names):
    cm=np.zeros((len(names),len(names)),dtype=int)
    np.add.at(cm,(y,pred),1)
    f1=2*cm.diagonal()/np.maximum(1,cm.sum(0)+cm.sum(1))
    return dict(correct=int((y==pred).sum()),macro_f1=float(f1.mean()),
                classes_correct=cm.diagonal().tolist(),
                off_diagonal=[[int(i),int(j),int(cm[i,j])] for i,j in zip(*np.nonzero(cm)) if i!=j])


def evaluate(root,source,out):
    out.mkdir(parents=True,exist_ok=False)
    target=out/'home.npz'
    compile_weights(target)
    weights=restore(target)
    names,vocab,field,default,decoder=weights
    lines,y=load_fixture(source,names)
    preds,masks,audit=choose(lines,weights,root)
    sealed=out/'predictions.json'
    with sealed.open('x') as f:
        json.dump(dict(predictions={k:v.tolist() for k,v in preds.items()},
                       selected={k:np.flatnonzero(v).tolist() for k,v in masks.items()}),
                  f,separators=(',',':'))
        f.flush()
        os.fsync(f.fileno())
    labels=np.bincount(y,minlength=64)
    res=dict(input_index=forge.sha(HERE/'home_index.json'),identity=forge.sha(target),
        programs={k:forge.sha(HERE/k) for k in ('home_field.py','home_eval.py','hwu_reference.py')},
        field=dict(shape=list(field.shape),nonzero=int(field.sum()),
                   field_sha256=sha256(field.tobytes()).hexdigest(),parent=forge.sha(PARENT),
                   decoder_sha256=sha256(decoder.tobytes()).hexdigest()),
        n=len(lines),unique_lines=len(set(lines)),permuted=True,seed=290642,
        label_names=names,class_totals=labels.tolist(),audit=audit,predictions_sha256=forge.sha(sealed),
        arms={k:metric(y,v,names) for k,v in preds.items()},
        selective={k:dict(accepted=int(m.sum()),wrong=int((m&(preds['native']!=y)).sum()))
                   for k,m in masks.items()},actions_issued=0)
    (out/'result.json').write_text(json.dumps(res,indent=1)+'\n')
    print(res['n'],{k:(v['correct'],round(v['macro_f1'],5)) for k,v in res['arms'].items()},res['selective'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','source','out'):
        p.add_argument(k,type=Path)
    evaluate(**vars(p.parse_args()))
