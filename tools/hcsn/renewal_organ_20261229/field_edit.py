"""Install a factorized spatial field on the same frozen HCSN body.

The first 64 coordinates come from BOTH latent event readouts. The 256 directed
edge coordinates are computed by a local sensory path. Neither uses labels.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
import batched
import forge
import forward
import ink
import ink_alt


def sha(a):
    return sha256(a.tobytes()).hexdigest()


def pool(vectors, bank):
    if not np.isfinite(vectors).all():
        raise ValueError('finite observations required')
    scores = (vectors@bank.T).reshape(len(vectors),10,8,108)
    by_path = np.sort(scores.max(axis=3),axis=2)
    return .8*by_path[:,:,-1]+.2*by_path[:,:,-2]


def edit(root,size,dst,engine='dense'):
    manifest=root/size/'manifest.json'
    m=json.loads(manifest.read_text())
    if m['source']!=forge.pin() or m['preset']!=size:
        raise ValueError('identity mismatch')
    cfg=forge.program.config_for(size)
    if size not in ('0.1B','0.5B','1B','smoke'):
        raise ValueError('unsupported preset')
    field=ink_alt.weights()
    if sha(field)!='e8f415c9fe5c5ad8dbbbdca45458267fbdf5c2a5cba630a694d2b804c79fa3f3':
        raise ValueError('recheck direct spatial compiler and numerical profile')
    used=set()
    def load(n):
        p=root/size/(n+'.npy')
        if forge.sha(p)!=m['tensors'][n]['sha256']:
            raise ValueError('unexpected tensor')
        used.add(n)
        return np.load(p,allow_pickle=False)
    # U has orthogonal columns in the ideal construction. Compile its left inverse.
    u=load('input_projection.weight')
    decoder=(64.0/cfg.width*u.T).copy()
    dst.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(dst/(size+'.field.npz'),field=field,decoder=decoder,
                        parent=np.array(forge.sha(manifest)),generation=np.int64(1))
    # Start the evaluation only after writing the complete new parameter field.
    from sklearn.datasets import load_digits
    dataset=load_digits()
    images=dataset.images/16.
    raw=ink.features(images)
    edges=ink_alt.features(images)[:,64:]
    x=batched.linear(raw,u,load('input_projection.bias'))
    baseline=pool(ink_alt.features(images),field)
    for i in range(cfg.layers):
        if engine=='dense':
            w={s+'.'+t:load(f'blocks.{i}.{s}.{t}') for s in ('drive','time','gate','out')
               for t in ('weight','bias')}
            for j in range(0,len(x),256):
                x[j:j+256]=batched.layer(x[j:j+256],w,cfg)
        elif engine=='dct':
            from fast import fast_step
            cache={s:load(f'blocks.{i}.{s}.bias') for s in ('drive','time','gate','out')}
            for j in range(0,len(x),192):
                x[j:j+192]=fast_step(x[j:j+192],i,lambda n:cache[n.split('.')[2]],cfg)
        else:
            raise ValueError('unknown engine')
        if i%8==7:
            print(size,engine,i+1,flush=True)
    old=forward.readout(x,load('ink.weight'),ink.bank()[1])
    z=(x.reshape(-1,cfg.width)@decoder.T).reshape(-1,64)
    def score(intensity,edge):
        return pool(np.concatenate((np.float32(np.sqrt(.6))*intensity,edge),axis=1),field)
    new=score(z,edges)
    routes={'parent':old,'bypass':baseline,'child':new,
            'no_latent':score(np.zeros_like(z),edges),
            'no_edges':score(z,np.zeros_like(edges))}
    if engine=='dense' and set(m['tensors'])!=used:
        raise ValueError('incomplete read')
    np.savez(dst/(size+'.scores.npz'),**routes)
    y=dataset.target
    results={k:forward.score(a.argmax(1),y) for k,a in routes.items()}
    out=dict(preset=size,engine=engine,parent_sha256=forge.sha(manifest),
             field_sha256=sha(field),decoder_sha256=sha(decoder),parent_tensors_read=len(used),
             generation=1,field_shape=list(field.shape),decoder_shape=list(decoder.shape),
             scores=results,max_deviation_from_bypass=float(abs(new-baseline).max()),
             max_input_reconstruction_error=float(abs(z-raw.reshape(-1,64)).max()))
    for k in ('parent','bypass'):
        same=routes[k].argmax(1)
        child=new.argmax(1)
        out['vs_'+k]=dict(won=int(((child==y)&(same!=y)).sum()),
                          lost=int(((child!=y)&(same==y)).sum()),
                          changed=int((child!=same).sum()))
    (dst/(size+'.json')).write_text(json.dumps(out,indent=1)+'\n')
    print(size,{k:r['correct'] for k,r in results.items()},out['vs_parent'],out['vs_bypass'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('dst',type=Path)
    p.add_argument('sizes',nargs='+')
    p.add_argument('--engine',default='dense',choices=('dense','dct'))
    args=p.parse_args()
    for name in args.sizes:
        edit(args.root,name,args.dst,args.engine)
