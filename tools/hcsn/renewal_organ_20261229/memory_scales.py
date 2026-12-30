"""Write and evaluate a terminal-only renewal memory at each physical width."""
from pathlib import Path
import json
import argparse
import time
import numpy as np
import internal_memory as m
import batched
import forge
import hia_joint
from hia_q38 import CarryNative, S
from language_cell import fixture,lexicon,encode,hia,argmax,NAMES
from internal_memory import check,N,FEATURES


def prepare(size,projection,path):
    cfg=forge.program.config_for(size)
    width=cfg.width
    check(all(getattr(cfg,k)==getattr(m.CFG,k) for k in ('dt_min','dt_max','initial_boundary','initial_ready')),
          'recalibration required')
    d=projection.T.astype('f8')*(64./width)
    basis=forge.Body(size).basis[:,32:32+FEATURES]*(np.sqrt(width)/8)
    ch=np.repeat(np.arange(FEATURES),31)
    levels=np.tile((np.arange(31)+.5)/32,FEATURES)
    w=m.SCALE*(d[ch]-levels[:,None]*d[31]+2*d[30])
    a=m.calibration()
    c=1/(96*a['contrast']*cfg.effective_residual_scale)
    b=-93*(a['second_low_history']-.375)*c
    data=dict(drive=w,columns=basis[:,ch]*c,bias=b*basis.sum(1),
              readout=(64./width)*basis.T,direct=d[:FEATURES])
    with path.open('xb') as f:
        np.savez_compressed(f,parent=np.array(forge.sha(m.HERE/'weights'/(size+'.json'))),
                            **{k:v.astype('<f4') for k,v in data.items()},sites=np.arange(N,dtype='<i4'))


def apply(original,path,ident):
    with np.load(path,allow_pickle=False) as z:
        check(z['parent'].item()==ident and np.array_equal(z['sites'],np.arange(N)),'coordinates')
        v={k:a.copy() for k,a in original.items()}
        for site in ('drive','gate','time'):
            v[site+'.bias'][:N]=0
            v[site+'.weight'][:N]=z['drive'] if site=='drive' else 0
        v['out.weight'][:,:N]=z['columns']
        v['out.bias'][:]=z['bias']
        return v,z['readout'],z['direct']


def evaluate(size,root,source,dst):
    tick=time.perf_counter()
    cfg=forge.program.config_for(size)
    stem=root/size
    manifest=stem/'manifest.json'
    ident=forge.sha(manifest)
    metadata=json.loads(manifest.read_text())
    check(ident==forge.sha(m.HERE/'weights'/(size+'.json')) and metadata['source']==forge.pin(),'identity')
    used=set()
    def read(name):
        f=stem/(name+'.npy')
        check(forge.sha(f)==metadata['tensors'][name]['sha256'],'parent '+name)
        used.add(name)
        return np.load(f,allow_pickle=False)
    u=read('input_projection.weight')
    patch=dst/(size+'.memory.npz')
    prepare(size,u,patch)
    old=m.block(read,cfg.layers-1)
    v,l,r=apply(old,patch,ident)
    changes={k:int(np.count_nonzero(a!=old[k])) for k,a in v.items()}
    if size=='0.1B':
        original=json.loads((m.HERE/'results/terminal.json').read_text())
        check(forge.sha(patch)==original['patch_sha256'],'0.1B patch regression')
    # Only now read the observations. All models see the same 700 original rows.
    x0,_=encode(fixture(source/'seq.in'),*lexicon())
    x=batched.linear(m.instrument(x0),u,read('input_projection.bias'))
    for i in range(cfg.layers-1):
        w=m.block(read,i)
        for j in range(0,len(x),192):
            x[j:j+192]=batched.layer(x[j:j+192],w,cfg)
        if (i+1)%8==0:
            print(size,'finished',i+1,round(time.perf_counter()-tick,2),flush=True)
    check(used==set(metadata['tensors'])-{'ink.weight'},'coverage')
    # step64 expects FP64 inputs and weights, including the normalization and bias path.
    v={k:a.astype("<f8") for k,a in v.items()}
    eng=CarryNative()
    states=[]
    coef_changes=0
    a=m.calibration()
    coeff=np.rint(np.stack((a['low'],a['high']))*S).astype('<i8')
    for j in range(0,len(x),64):
        y,_,trace=hia_joint.step64(x[j:j+64].astype("<f8"),v,cfg,engine=eng)
        first=(x0[j:j+64,0,:14,None]*32>np.arange(31)).reshape(-1,N)
        expected=coeff[np.stack((first,np.ones_like(first)),axis=1).astype('i4')].transpose(0,1,3,2)
        coef_changes+=int(np.count_nonzero(trace[:,:,:5,:N]!=expected))
        states.append(y[:,1].copy())
    terminal=np.concatenate(states)
    decoded=m.terminal(terminal,l,r)
    stats,p=m.measure(decoded,x0[:,:,:14])
    check(coef_changes==0 and stats['max_deviation']<1/64 and stats['rows_correct']==len(p),'reconstruction')
    scores,calls=hia(decoded)
    check(np.array_equal(argmax(scores),p),'HIA sum')
    # A hand-coded 70-bit register is both sufficient and smaller.
    y=np.array([NAMES.index(s) for s in fixture(source/'label')])
    check(p.tolist()==json.loads((m.HERE/'results/language_blind.json').read_text())['predictions']['native'],
          'not equivalent')
    result=dict(size=size,width=cfg.width,layers=cfg.layers,preset_manifest_sha256=ident,
        tensors_read=len(used),patch_sha256=forge.sha(patch),patch_bytes=patch.stat().st_size,
        changed=changes,coef_changes=coef_changes,coefficients_checked=len(p)*2*N*5,
        language_calls=calls,terminal_calls=eng.calls,last_integer_words=len(p)*2*cfg.width*4,
        metrics=stats,correct=int((p==y).sum()),prediction_sha256=m.digest(p.astype('u1')),
        host_elapsed_s=time.perf_counter()-tick,active=False)
    (dst/(size+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(size,stats,result['correct'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('root','source','dst'):
        p.add_argument(key,type=Path)
    p.add_argument('sizes',nargs='+',choices=('0.1B','0.5B','1B'))
    a=p.parse_args()
    a.dst.mkdir(parents=True,exist_ok=True)
    for size in a.sizes:
        evaluate(size,a.root,a.source,a.dst)
