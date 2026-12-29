"""Prospective protocol. Only existing public workflow flags are consumed."""
from pathlib import Path
import json
import os
import shutil
from hashlib import sha256
from time import monotonic
import numpy as np

if __package__:
    from .trial import run_process
    from ..rust_consume_20261228.exercise import (oracle,write_weights,quant,UNIT,dig,prepare,panel_input,basis,SIZES)


def customize(files):
    # Only the research shim changes. Neither the owner nor the pinned crates are patched.
    src=dict(files)
    def replace(path,old,new):
        if src[path].count(old)!=1:
            raise ValueError(path)
        src[path]=src[path].replace(old,new)
    replace('host.rs','fn main()', 'include!("handoff.rs");\nfn main()')
    replace('host.rs','    let journal=directory.join', '''    transfer(&mut store,&a,generation)?;
    let prefix0=store.frozen.prefix;
    let journal=directory.join''')
    replace('host.rs','fold(Digest32::ZERO','fold(prefix0')
    replace('control.rs','        Ok(receipt)','        println!("latent {:?}",h);\n        Ok(receipt)')
    return src


def edit(pair,y):
    if len(y)!=4 or not set(y)<=set((0,1)):
        raise ValueError('prefix')
    w,b=(a.copy() for a in pair)
    p=(1+sum(y))/6
    w[0]*=np.float32(0.5)
    b[0]=np.float32(float(b[0])/2+p/2)
    return (w,b),p


def metric(pred,y):
    p=np.clip(np.array(pred,dtype=float),0.,1.)
    loss=(p-np.array(y))**2
    return [float(loss.mean()),float(np.log(np.exp(2*loss).mean())/2)]


def decide(base,child,y):
    if len(y)!=4 or len(base)!=4 or len(child)!=4:
        raise ValueError('expected four qualification steps')
    a,b=metric(base,y),metric(child,y)
    return all(x<z for x,z in zip(b,a)),[a,b]


def patched(src,dst,parent,child,d):
    pos=src.stat().st_size-(20*d+20)*4
    start=monotonic()
    shutil.copyfile(src,dst)
    changed=0
    with dst.open('r+b') as stream:
        for offset,i in [(pos,0),(pos+16*d,1)]:
            old=parent[i][0:1]
            new=child[i][0:1]
            stream.seek(offset)
            if stream.read(old.nbytes)!=old.tobytes():
                raise ValueError('head offset')
            stream.seek(offset)
            stream.write(new.tobytes())
            changed+=int(np.count_nonzero(old.view('<u4')!=new.view('<u4')))
        stream.flush()
        os.fsync(stream.fileno())
    proof=sha256()
    with src.open('rb') as f:
        for off,length,replacement in ((0,pos,None),(pos,4*d,child[0][0]),(pos+4*d,12*d,None),
                                      (pos+16*d,4,child[1][:1]),(pos+16*d+4,src.stat().st_size-pos-16*d-4,None)):
            f.seek(off)
            if replacement is None:
                while length:
                    block=f.read(min(length,1<<20))
                    if not block:
                        raise EOFError
                    proof.update(block)
                    length-=len(block)
            else:
                proof.update(replacement.tobytes())
    with dst.open('rb') as f:
        actual=__import__('hashlib').file_digest(f,'sha256').hexdigest()
    if actual!=proof.hexdigest():
        raise AssertionError('unexpected changes')
    return actual,changed,monotonic()-start


def summarize_pre(rows):
    h=np.asarray([r['h'] for r in rows],dtype='<i8')
    p=np.asarray([r['logits'] for r in rows],dtype='<i8')
    past=np.asarray([r['previous'] for r in rows],dtype='<i8')
    return h,p,past


def rolling(q):
    cur=bytes(32)
    for row in q:
        cur=sha256(cur+row.tobytes()).digest()
    return cur.hex()


def run_one(binary,root,w,digest,base,task,d=1024,n=24):
    origin=root/'a'
    successor=root/'b'
    origin.mkdir(parents=True)
    successor.mkdir()
    os.link(w,origin/'weight.f32')
    y=task['y']
    if len(y)!=16 or not set(y)<=set((0,1)):
        raise ValueError('test sequence')
    x,_=panel_input([y]*8)
    q=quant(x[0])
    child,p=edit(base,y[:4])
    a=run_process(binary,d,n,origin,digest,q,0,8,'new')
    h,old,_=summarize_pre(a['rows'])
    if not np.array_equal(oracle(h,*base),old[:,8:12]):
        raise ValueError('wrong generation')
    calc=oracle(h[3:7],*child)[:,0]
    take,qualification=decide(old[3:7,8]/UNIT,calc/UNIT,y[4:8])
    proposed=root/'child.f32'
    updated,changed,seconds=patched(w,proposed,base,child,d)
    active=updated if take else digest
    os.link(proposed if take else w,successor/'weight.f32')
    (successor/'parent').mkdir()
    os.link(origin/'8.frame',successor/'parent/8.frame')
    seeds=(a['identity'],rolling(q[:8]),a['rows'][-1]['pin'])
    b=run_process(binary,d,n,successor,active,q[8:],0,4,'new',2,seeds=seeds)
    c=run_process(binary,d,n,successor,active,q[8:],4,8,b['rows'][-1]['pin'],2,seeds=seeds)
    if b['identity']!=c['identity'] or b['identity']==a['identity']:
        raise AssertionError('identity')
    rows=a['rows']+b['rows']+c['rows']
    h,observed,prev=summarize_pre(rows)
    if (np.any(prev[0]) or np.any(prev[1:,:4]!=2*observed[:-1,8:12]-UNIT)
        or np.any(prev[1:,4:]!=observed[:-1,4:8])):
        raise AssertionError('predictor handoff')
    original=oracle(h,*base)
    edited=oracle(h,*child)
    wanted=original.copy()
    if take:
        wanted[8:]=edited[8:]
    if not np.array_equal(wanted,observed[:,8:12]):
        raise AssertionError('edit not consumed')
    t=slice(8,15)
    last=y[8:15]
    rates=[(1+sum(y[:j]))/(2+j) for j in range(9,16)]
    estimates=dict(admit=observed[t,8]/UNIT,never=original[t,0]/UNIT,always=edited[t,0]/UNIT,
                   constant=[p]*7,laplace=rates,readonly=(original[t,0]/UNIT+p)/2,last=last)
    result=dict(repo=task['repo'],take=take,prior=p,qualify=qualification,active=active,
                candidate=updated,changed=changed,write_seconds=seconds,inputs=dig(q),
                split=[8,12],parent_pin=seeds[2],first_successor_pin=b['rows'][0]['pin'],
                first_active_q24=int(observed[8,8]),first_parent_q24=int(original[8,0]),
                first_prediction_q24=int(prev[8,0]),last_parent_q24=int(observed[7,8]),
                seq12=b['rows'][-1]['pin'],last=c['rows'][-1]['pin'],
                logits=dig(observed),hidden=dig(h),binary=a['code'],timing=[r['seconds'] for r in [a,b,c]],
                estimates={k:list(map(float,values)) for k,values in estimates.items()},
                test={k:metric(values,y[9:16]) for k,values in estimates.items()})
    shutil.rmtree(root)
    return result


def run_panel(binary,folder,record,tasks):
    folder.mkdir()
    size=record['size']
    if size!='0.1B':
        raise ValueError(size)
    params,facts=prepare(size,record,basis(1024))
    w=folder/'base.f32'
    digest=write_weights(params,w)
    if digest!='d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66':
        raise ValueError('base identity')
    base=params['heads.PRED']
    del params
    for j,task in enumerate(tasks):
        if not task.get('missing'):
            row=run_one(binary,folder/str(j),w,digest,base,task)
            print(json.dumps(row,separators=(',',':'),allow_nan=False),flush=True)
    w.unlink()
