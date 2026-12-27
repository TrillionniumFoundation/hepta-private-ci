"""Complete BF16 replication with independent gradient, answer and hash controls."""
import csv,hashlib,json,os,sys,time
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'loop_native_precision'))
import probe
import geometry_bp
import numpy as np
BATCH=4
TEST='5120d52088fb3f8036e62e90103808a79ba58847d8601f9451f40991b0903a62'
PROBE='f2701ceaa0b2f51308390d31951015f7ce6f97096783aeb4e681a24e328d275a'
PRE='ae764be1c02d1bf247f7732d2b9052b02182a68af7eb617d8413b26aec6d967d'
MATRIX={'direct':'4ee8985c45782b5920a19602158315b5500e2671509ba0e5a25a9f0c60cae80f',
        'shift':'a5bcbce98cee7e1770052f14889a1976487302f074bff5e7a9dbb948a9f74084'}

def pack(x):
    return json.dumps(x,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
def seal(x):
    return hashlib.sha256(x).hexdigest()
def headroom():
    until=time.monotonic()+480
    while True:
        mem=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
        psi=float(Path('/proc/pressure/memory').read_text().split('full avg10=')[1].split()[0])
        if mem<8200000:raise MemoryError('headroom')
        if psi<2.8:return
        if time.monotonic()>until:raise MemoryError('pressure')
        time.sleep(6)

def bind(root):
    code=probe.hashfile(Path(probe.__file__))
    assert code==PROBE and probe.hashfile(HERE/'PROTOCOL.md')==PRE
    assert probe.hashfile(root/'test.csv')==TEST
    return dict(probe=code,protocol=PRE,benchmark=TEST,model=probe.WEIGHTS,
                execute=probe.hashfile(Path(__file__)),fit=probe.hashfile(Path(geometry_bp.__file__)))
def write(path,value):
    body=pack(value)
    t=path.with_name(path.name+'.tmp'+str(os.getpid()))
    t.write_bytes(pack(dict(value=value,seal=seal(body))))
    os.link(t,path)
    t.unlink()
def read(path):
    x=json.loads(path.read_bytes())
    assert x['seal']==seal(pack(x['value']))
    return x['value']
def identical(x,y):
    return all(x[k].tobytes()==y[k].tobytes() for k in x)
def storage(op,model):
    return {k:op.tensor(t).view(probe.torch.int16).numpy() for k,t in model.items()}
def load_data(root):
    with (root/'test.csv').open(newline='') as f:
        data=[(r['question'],r['answer']) for r in csv.DictReader(f)]
    assert len(data)==1000 and all(len(q)==len(a)==900 for q,a in data)
    return data
def study(root,folder):
    headroom()
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    probe.np=np;probe.torch=torch;probe.BATCH=BATCH
    pins=bind(root)
    # probe.read only needs three training rows. Reset its batch contract.
    probe.BATCH=3
    w,_,_=probe.read(root)
    probe.BATCH=BATCH
    grad,meta=geometry_bp.train(w,'torch')
    before=time.process_time_ns()
    direct=probe.edit(w,'common36')
    dt=time.process_time_ns()-before
    models=dict(direct=direct,shift=probe.edit(w,'shift'),bp=grad)
    op=probe.Ops('bf16',True)
    master=storage(op,w)
    saved={k:storage(op,v) for k,v in models.items()}
    line=dict(pins=pins,torch=str(torch.__version__),numpy=np.__version__,threads=torch.get_num_threads(),
              interop=torch.get_num_interop_threads(),mkldnn=bool(torch.backends.mkldnn.enabled),
              base_to_edited={k:sum(int((s[j]!=master[j]).sum()) for j in s) for k,s in saved.items()},
              model_hashes={k:seal(b''.join(s[j].tobytes() for j in sorted(s))) for k,s in saved.items()},
              equal_float32=identical(grad,direct),equal_bf16=identical(saved['direct'],saved['bp']))
    if line['equal_bf16']:del models['bp']
    folder.mkdir(mode=0o700,exist_ok=True)
    start=folder/'config.json'
    if not start.exists():write(start,dict(config=line,train=meta,direct_once_ns=dt))
    assert read(start)['config']==line
    data=load_data(root)
    with torch.inference_mode():
        for n in range(0,len(data),BATCH):
            batch=data[n:n+BATCH]
            ref=seal(''.join(a for q,a in batch).encode())
            for name,weights in models.items():
                path=folder/f'{name}-{n}.json'
                link=dict(n=n,arm=name,version=seal(pack(line)),target_sha=ref)
                if not path.exists():
                    headroom()
                    cpu=time.process_time()
                    # All arms supplied as final arrays. "original" simply copies them.
                    ans=probe.run_case(weights,batch,'bf16','original','raw',True)
                    if name in MATRIX:assert ans['geo']['prob_sha']==MATRIX[name]
                    write(path,dict(link=link,answer=ans,cpu=time.process_time()-cpu))
                assert read(path)['link']==link
            if n%40==0:print('through',n+BATCH,flush=True)
    print('finished',len(data),flush=True)

def report(root,folder):
    out=read(folder/'config.json')
    line=out['config']
    assert line['pins']==bind(root)
    info=out['runs']={}
    data=load_data(root)
    out.update(n=len(data),batch=BATCH,precision='bf16',sequence='raw',cap=probe.LIMIT)
    for name in ('direct','shift','bp'):
        if name=='bp' and line['equal_bf16']:
            assert line['model_hashes']['bp']==line['model_hashes']['direct']
            info[name]=dict(reuse='direct')
            continue
        c=Counter()
        loops=[];codes=[];wall=[];cpu=[];geo=None
        for n in range(0,len(data),BATCH):
            x=read(folder/f'{name}-{n}.json')
            r=x['answer']
            ref=seal(''.join(a for q,a in data[n:n+BATCH]).encode())
            assert x['link']==dict(n=n,arm=name,version=seal(pack(line)),target_sha=ref)
            if geo is None:geo=r['geo']
            assert r['geo']==geo
            if name in MATRIX:assert geo['prob_sha']==MATRIX[name]
            cpu.append(x['cpu'])
            if r['status'] not in ('fixed','cap'):
                c[r['status']]+=BATCH
                continue
            assert len(r['loops'])==BATCH and max(r['loops'])<=probe.LIMIT
            assert (r['answer_sha']==ref)==(r['exact']==BATCH)
            assert (r['status']=='fixed')==all(r['loops'])
            if r['status']=='fixed':assert r['fixed_replay']
            c['fixed']+=sum(t>0 for t in r['loops'])
            c['cap']+=r['loops'].count(0)
            wall.append(r['seconds'])
            for k in ('exact','valid','shortest','tie_rule'):c[k]+=r[k]
            loops+=r['loops']
            codes.append(r['answer_sha'])
        info[name]=dict(geo=geo,counts=dict(c),steps_hash=seal(pack(loops)),answers=seal(pack(codes)),
                        steps=sum(loops),max_steps=max(loops,default=0),cpu=sum(cpu),batch_seconds=sum(wall))
    print(pack(out).decode())

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    task,base,folder=sys.argv[1:]
    {'study':study,'report':report}[task](Path(base),Path(folder))
