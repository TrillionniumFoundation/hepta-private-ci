"""Offline CPU replay on an authorized private host. CLI python -IB hot488.py . /pg11.txt /books"""
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256
import base64
import contextlib
import io
import json
import math
import os
import resource
import runpy
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE=Path(__file__).resolve()
PINS={'PLAN488.md':'9f1d001a89a92a84b7bf5825f06846b02cf7d10fdfa5ddfc4d4a1f9225639a6f',
      'same471.py':'03d0f4cd2acdc19bfa59fce8d7a514ca16d1b421bebc6ad28aced50e69519f72',
      'PLAN467.md':'e3ce718d2e9538346142971f0b3a210b0bc43cfdeb52f2e4f9175d7742476fda',
      'run442.py':'21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b',
      'editions458.json':'7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a'}
REF='ff8b07986339d10afdeefb98d63b1ae7ecad9951efb602f570e0c73fe08f3319'
EXPECTED='7bcd29c227e7c5ce35df93548271c255be4b7b2064ed642ef3ba593188e34cc4'
WIDTH=4096
HEADER=struct.Struct('>BBBH')
PUT,GET,END=1,2,3
now=time.perf_counter_ns

def need(v):
    if not v:
        raise ValueError()

def sha(data):
    return sha256(data).hexdigest()

def compact(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

def ports(i):
    return (i%3,(i+1)%3)

def take(f,n):
    x=f.read(n)
    need(len(x)==n)
    return x

def child(role):
    inp,out=sys.stdin.buffer,sys.stdout.buffer
    need(role in (0,1,2) and (Path.cwd().stat().st_mode&0o777)==0o700)
    stored={}
    while True:
        h=take(inp,HEADER.size)
        op,v,i,n=HEADER.unpack(h)
        if op==END:
            need(v==i==n==0)
            out.write(h+struct.pack('>Q',peak())+sha256(b''.join(stored.values())).digest())
            out.flush()
            return
        need(v in (1,2) and role in ports(i) and 0<n<=WIDTH)
        key=(v,i)
        f=Path('%d-%d.raw'%key)
        if op==PUT:
            claim=take(inp,32)
            b=take(inp,n)
            need(key not in stored and sha256(b).digest()==claim)
            with f.open('xb') as fd:
                need(fd.write(b)==n)
            need(f.read_bytes()==b)
            stored[key]=claim
            out.write(h+claim)
        else:
            need(op==GET and key in stored)
            b=f.read_bytes()
            claim=sha256(b).digest()
            need(len(b)==n and stored[key]==claim)
            out.write(h+claim+b)
        out.flush()

class Provider:
    def __init__(self,root,i):
        d=root/str(i)
        d.mkdir(mode=0o700)
        self.process=subprocess.Popen([sys.executable,'-ISB',str(HERE),'--private-store',str(i)],
                                      stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                      cwd=d,close_fds=True)
        self.stats=dict(role=i,put=0,get=0,stored_B=0,fetched_B=0,sent_to_store_B=0,reply_B=0)
        self.saved=[]
        self.done=False
    def exchange(self,op,v,i,n,extra,reply_size):
        need(not self.done)
        h=HEADER.pack(op,v,i,n)
        req=h+extra
        pin=self.process.stdin
        need(pin.write(req)==len(req))
        pin.flush()
        rep=take(self.process.stdout,len(h)+reply_size)
        self.stats['sent_to_store_B']+=len(req)
        self.stats['reply_B']+=len(rep)
        need(rep[:len(h)]==h)
        return rep[len(h):]
    def put(self,v,i,body,claim):
        raw=bytes.fromhex(claim)
        need(self.exchange(PUT,v,i,len(body),raw+body,32)==raw)
        self.saved.append(raw)
        self.stats['put']+=1
        self.stats['stored_B']+=len(body)
    def get(self,v,i,n,claim):
        rep=self.exchange(GET,v,i,n,b'',32+n)
        need(rep[:32].hex()==sha(rep[32:])==claim)
        self.stats['get']+=1
        self.stats['fetched_B']+=n
        return rep[32:]
    def close(self):
        if self.done:
            return
        try:
            msg=self.exchange(END,0,0,0,b'',40)
        finally:
            self.done=True
            self.process.stdin.close()
            self.process.stdout.close()
            self.stats['status']=self.process.wait(timeout=10)
        need(self.stats['status']==0 and sha(b''.join(self.saved))==msg[8:].hex())
        self.stats.update(rss_KiB=struct.unpack('>Q',msg[:8])[0],inventory=msg[8:].hex())

def layout(model,torch):
    result=[]
    for k,t in model.state_dict().items():
        need(t.device.type=='cpu' and t.dtype==torch.float32)
        result.append([k,list(t.shape)])
    need([k for k,_ in model.named_parameters()]==[x[0] for x in result])
    return result

def snapshot(model,torch,identity):
    spec=layout(model,torch)
    body=b''.join(x.detach().cpu().numpy().astype('<f4').tobytes() for x in model.state_dict().values())
    need(sha(body)==identity(model) and len(body)==25088*4)
    return spec,body

def predict(m,prompt,torch):
    with torch.no_grad():
        logits=m(prompt)['logits']
        need(tuple(logits.shape)==(8,256,256) and logits.dtype==torch.float32)
        return logits.detach().numpy().astype('<f4').tobytes()

def publish(blobs,version,prev,spec,cfg,pins,servers):
    start=now()
    body=blobs.pop(version)
    parts=[]
    for i,off in enumerate(range(0,len(body),WIDTH)):
        block=body[off:off+WIDTH]
        code=sha(block)
        for j in ports(i):
            servers[j].put(version,i,block,code)
        parts.append(code)
    man=dict(schema='H488-v1',version=version,previous=prev,configuration=cfg,sources=pins,
             shape=sha(compact(spec)),representation='little-f32',size=len(body),unit=WIDTH,
             tensor_sha=sha(body),chunks=parts)
    wire=compact(man)
    return dict(manifest=man,bytes=len(wire),pin=sha(wire),put_ns=now()-start)

def fetch(entry,servers):
    man=entry['manifest']
    need(sha(compact(man))==entry['pin'])
    got=bytearray()
    routes=[]
    for i,digest in enumerate(man['chunks']):
        route=next(j for j in ports(i) if not servers[j].done)
        n=min(WIDTH,man['size']-len(got))
        got.extend(servers[route].get(man['version'],i,n,digest))
        routes.append(route)
    need(len(got)==man['size'] and sha(got)==man['tensor_sha'])
    return got,routes

def restore(raw,man,cfg,classes,np,torch,identity):
    need(sha(compact(cfg))==man['configuration'])
    t1,t2=classes
    model=t2(t1(**cfg['hcsn_config']))
    spec=layout(model,torch)
    need(sha(compact(spec))==man['shape'] and man['representation']=='little-f32')
    pos=0
    state={}
    for name,shape in spec:
        n=math.prod(shape)
        a=np.frombuffer(raw,dtype='<f4',count=n,offset=pos).reshape(shape).copy()
        need(np.isfinite(a).all())
        state[name]=torch.from_numpy(a)
        pos+=4*n
    need(pos==len(raw))
    keys=model.load_state_dict(state,strict=True)
    model.eval()
    need(not keys.missing_keys and not keys.unexpected_keys and identity(model)==man['tensor_sha'])
    return model

def operate(s,root,tmp,pg11,books):
    deps={n:HERE.with_name(n).read_bytes() for n in PINS}
    need(all(sha(data)==PINS[k] for k,data in deps.items()))
    base=runpy.run_path(str(HERE.with_name('run442.py')))
    fit=runpy.run_path(str(HERE.with_name('same471.py')))
    pre={}
    base['main'](pre,[str(root),str(pg11)],True)
    s['pre']={k:pre[k] for k in ('pins','source_count','book','chapters','numpy','torch','threads','deterministic')}
    need(s['pre']['pins']=='67e787934726adf739c514074730deefaaa73a44ddb5061878f874acce39bcd3')
    import numpy as np,torch
    repo=tmp/'src'
    for name,blob in base['sources'](root).items():
        file=repo/name
        file.parent.mkdir(parents=True,exist_ok=True)
        with file.open('xb') as dst:
            dst.write(blob)
    src=repo/base['NATURAL']
    sys.path.insert(0,str(src))
    import train_text as tt,text_models as tm,memory_profiles as profiles,corpus
    sys.path.pop(0)
    for k in ('corpus','decode','memory_profiles','train_text','text_models'):
        f=Path(sys.modules[k].__file__)
        need(f==src/(k+'.py') and sha(f.read_bytes())==base['PINS'][f.name][1])
    chapters,meta=corpus.load_book(pg11,base['BOOK'])
    need(sha(b''.join(bytes.fromhex(x['sha256']) for x in meta['chapters']))==pre['chapters'])
    for x in chapters.values():
        x.setflags(write=False)
    classes=tm.hcsn_types(repo)
    prompt=torch.from_numpy(chapters[9][:2048].astype(np.int64).reshape(8,256))
    s['prompt']=sha(prompt.numpy().astype('<i8').tobytes())
    ids=fit['identity']
    snapshots={}
    refs={}
    seen=[]
    recorded=[]
    layouts=[]
    def make(*args):
        m,c=profiles.create_profile(*args)
        need(sha(compact(c['identity']))==c['configuration_sha256'])
        recorded.append(c)
        return m,c
    def observe(m,d,where,*args):
        result=tt.evaluate(m,d,where,*args)
        if list(where)==[9,10]:
            k=len(seen)
            seen.append(result['nll_nats_per_byte'])
            if k in (3,4):
                v=k-2
                spec,snapshots[v]=snapshot(m,torch,ids)
                layouts.append(spec)
                refs[v]=predict(m,prompt,torch)
        return result
    s['phase']=1
    obs=SimpleNamespace(evaluate=observe,tensor_batch=tt.tensor_batch,token_losses=tt.token_losses)
    model,row=fit['fit'](base,obs,tm,SimpleNamespace(create_profile=make),classes,corpus,chapters,
                         torch,np,'default',2963,'C')
    need(len(recorded)==1 and len(layouts)==2 and layouts[0]==layouts[1])
    need(seen==[x[1] for x in row['validation']] and len(seen)==5 and row['selected']==100)
    s['phase']=2
    whole={'runs':[row]}
    fit['external_score'](whole,books,json.loads(deps['editions458.json'])[0],[model],corpus,tt,np,chapters)
    s['fit_wall_ns']=row.pop('wall_ns')
    s['fit_cpu_ns']=row.pop('cpu_ns')
    s['observed']=row
    s['same_trajectory']=sha(compact(row))==REF
    s['same_selected']=row['final']==EXPECTED
    need(len(refs[1])==len(refs[2])==2097152 and refs[1]!=refs[2] and refs[2]==predict(model,prompt,torch))
    need(sha(snapshots[2])==row['final'])
    del model
    config=recorded[0]['identity']
    cfg=recorded[0]['configuration_sha256']
    need(config['seed']==2963 and config['profile']=='default' and config['every_parameter_trainable'])
    spec=layouts[0]
    s.update(configuration=cfg,configuration_B=len(compact(config)),shape=sha(compact(spec)),
             tensors=len(spec),layout_B=len(compact(spec)),versions=[],reads=[],retained=[],
             controls=[sha(refs[i]) for i in (1,2)],fit_peak_KiB=peak())
    s['phase']=3
    with contextlib.ExitStack() as cleanup:
        stores=[]
        for i in range(3):
            p=Provider(tmp,i)
            stores.append(p)
            cleanup.callback(p.close)
        s['stores']=[p.stats for p in stores]
        first=None
        active=None
        for stage,v in enumerate((1,2,1)):
            s['phase']=4+stage
            if stage<2:
                prev=None if v==1 else s['versions'][0]['pin']
                version=publish(snapshots,v,prev,spec,cfg,pre['pins'],stores)
                s['versions'].append(version)
            if stage==1:
                stores[0].close()
            version=s['versions'][v-1]
            man=version['manifest']
            need(man['version']==v and man['sources']==pre['pins'])
            t0=now()
            payload,route=fetch(version,stores)
            t1=now()
            trial=restore(payload,man,config,classes,np,torch,ids)
            del payload
            t2=now()
            response=predict(trial,prompt,torch)
            t3=now()
            need(response==refs[v] and trial is not active and trial is not first)
            validation=fit['measure'](tt,trial,chapters,[9,10],26149)['nll_nats_per_byte']
            need(validation==seen[v+2] and ids(trial)==man['tensor_sha'])
            active=trial
            t4=now()
            s['reads'].append(dict(version=v,route=route,fetch_ns=t1-t0,strict_load_ns=t2-t1,
                                   first_output_ns=t3-t2,from_request_ns=t3-t0,checked_switch_ns=t4-t0,
                                   validation=validation,peak_KiB=peak(),prediction=sha(response),
                                   loaded=ids(active),read_bytes=man['size']))
            if stage==0:
                first=active
            else:
                old=predict(first,prompt,torch)
                need(first is not active and old==refs[1] and ids(first)==s['versions'][0]['manifest']['tensor_sha'])
                s['retained'].append(sha(old))
    need(not snapshots and all(p.done and p.stats['status']==0 for p in stores))
    s['phase']=7

def main():
    start=now()
    state={'schema':'P488-v1','program':sha(HERE.read_bytes()),'dependencies':PINS,'reference':REF,'phase':0}
    try:
        need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==4)
        os.umask(0o077)
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            with tempfile.TemporaryDirectory(dir='/tmp',prefix='trial488-') as directory:
                root,book,books=map(lambda x:Path(x).resolve(),sys.argv[1:])
                tmp=Path(directory)
                need((tmp.stat().st_mode&0o777)==0o700 and root not in tmp.parents)
                operate(state,root,tmp,book,books)
            need(not tmp.exists())
        state.update(removed=True,total_wall_ns=now()-start,peak_KiB=peak(),complete=True)
        report=base64.b64encode(zlib.compress(compact(state),9))
        need(len(report)+1<16000)
        print(report.decode('ascii'))
        return 0
    except Exception as e:
        trace=e.__traceback__
        lines=[]
        while trace is not None:
            if Path(trace.tb_frame.f_code.co_filename)==HERE:
                lines.append(trace.tb_lineno)
            trace=trace.tb_next
        failure=dict(schema='P488-v1',program=state['program'],phase=state['phase'],complete=False,
                     kind=type(e).__name__,lines=lines)
        print(base64.b64encode(zlib.compress(compact(failure),9)).decode('ascii'))
        return 1

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--private-store':
        child(int(sys.argv[2]))
    else:
        raise SystemExit(main())
