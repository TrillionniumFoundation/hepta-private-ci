"""Offline CPU replay on an authorized private host. CLI python -IB integrated528.py . /pg11.txt /books owner524.json"""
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
    need(s['same_trajectory'] and s['same_selected'])
    sh=HERE.with_name('exchange520.py')
    need(sha(sh.read_bytes())=='e556e1500709903927b91bc351ee4587c9bf635afff79cac2559b8126c13a5f7')
    ex=runpy.run_path(str(sh))
    family=b'hepta-hcsn-offline'
    h=ex['h'];u16=ex['u16'];u32=ex['u32'];u64=ex['u64'];frame=ex['frame']
    def ctx(*args):
        need(len(args)==5 and all(len(x)==32 for x in args))
        return bytes([len(family)])+family+b''.join(args)
    def closure(context,gen,profile,rows):
        cells={k:ex['cell'](context,b)for k,r,b,ds in rows}
        need(list(cells)==sorted(cells) and len(cells)==len(rows))
        rel=b'TCR1'+context+u32(len(rows))+b''.join(sorted(c['id']for c in cells.values()))
        m=b'TCD1'+u64(gen)+profile+frame(rel)+u16(1)+u16(0)+u16(len(rows))
        for name,role,b,indices in rows:
            f=cells[name];a=name.encode('ascii')
            m+=u16(len(a))+a+bytes([role])+f['id']+f['payload']+u64(len(b))
            m+=u16(len(indices))+b''.join(u16(i)for i in indices)
        return m,cells
    tok=compact(dict(kind='identity-utf8-bytes',tokens=list(range(256))))
    sources=compact(dict(hepta_source_set=pre['pins'],dependencies=PINS))
    metadata=compact(dict(scope='observed CPU versions only',python=sys.version.split()[0],
        numpy=pre['numpy'],torch=pre['torch'],threads=pre['threads'],order=sys.byteorder))
    layout_bytes=compact(spec)
    cfg_bytes=compact(config)
    origin=h(compact(dict(family=family.decode(),ancestry='no-earlier-release',version=1)))
    envctx=ctx(h(sources),origin,h(tok),h(layout_bytes),h(metadata))
    env,envcells=closure(envctx,1,h(b'cpu-metadata-v1'),[
        ('runtime.json',6,metadata,[1]),('sources.json',6,sources,[])])
    envroot=h(b'trnm.cell-dependency-closure.v1\0'+env)
    base_digest=h(snapshots[1])
    parent=origin
    plans=[]
    for v in (1,2):
        modctx=ctx(base_digest,parent,h(tok),h(layout_bytes),envroot)
        graph,cells=closure(modctx,v,h(b'hepta-hcsn-f32-le-v1'+h(cfg_bytes)+h(layout_bytes)),[
           ('base.bin',1,snapshots[v],[1,2,3]),('config.json',6,cfg_bytes,[]),
           ('layout.json',6,layout_bytes,[]),('tokenizer.json',2,tok,[])])
        roster=h(b'trnm.cell-model-router-roster.v1\0'+u16(0))
        modelroot=b'TMR1'+frame(graph)+roster+(b'\0'if v==1 else b'\1'+parent)
        plan=ex['pack'](modelroot,env,{**envcells,**cells})
        plans.append(plan)
        parent=bytes.fromhex(plan['ids'][1])
        s['versions'].append(dict(generation=v,step=200+100*v,ids=plan['ids'],wire=sha(plan['wire']),
            payload=sha(snapshots[v]),sizes={k:r['size']for k,r in plan['cells'].items()}))
    del snapshots
    pins=json.loads(Path(sys.argv[4]).read_bytes())
    need(pins['schema']=='P524-pins-v1' and pins['program']=='1f0a9c4e3cd9038e32b69ae166a41403136b04af816679beef4c3a8e79cab91a')
    need(pins['versions']==s['versions']and pins['sources']==pre['pins']and pins['layout']==s['shape'])
    need(pins['prompt']==s['prompt']and pins['refs']==s['controls']and pins['cfg']==s['configuration'])
    s.update(owner=pins,phase=4,mode='integrated')
    stages=('transport528.py','codec497.py','choose525.py')
    s['code']={k:sha(HERE.with_name(k).read_bytes())for k in stages}
    tp=runpy.run_path(str(HERE.with_name('transport528.py')))
    cd=runpy.run_path(str(HERE.with_name('codec497.py')))
    exe=Path('/bridge520')
    s['bridge_sha']=sha(exe.read_bytes())
    cache=ex['counters']()
    active=first=None
    for stage,(v,tag,mode)in enumerate(((1,'A','fill'),(2,'B','fill'),(1,'C','read'))):
        s['phase']=5+stage
        vpin=pins['versions'][v-1]
        if stage==1:
            # Sender hands packet bytes to new receiver processes. Only A was materialized.
            bank=[got['base.bin']]
            need(sha(bank[0])==pins['versions'][0]['payload'])
            cell=plans[1]['cells']['base.bin']
            send=b''.join(cell.pop('parts'))
            need(sha(send)==vpin['payload'])
            opts=tp['prepare'](bank,send,cd)
            s['transfers']=[]
            for profile in ('cold','full'):
                dest=tmp/('receive-'+profile)
                dest.mkdir()
                entry=tp['dispatch'](bank,send,opts,profile,16384,dest)
                s['transfers'].append(entry)
            need(s['transfers'][0]['mask']==0 and s['transfers'][1]['mask']==1)
            del opts,send,bank
            # Material to upload is now read from the warm receiver's seven files.
            bodies=[(dest/('received'+str(i))).read_bytes()for i in range(7)]
            need(sha(b''.join(bodies))==vpin['payload'] and list(map(len,bodies))==[16384]*6+[2048])
            cell['parts']=bodies
            s['received_parts']=list(map(sha,bodies))
        event,got=ex['exchange'](exe,tmp,tag,plans[v-1],vpin['ids'],mode,cache,'A'if v==2 else None)
        need(event['wire_sha']==vpin['wire'] and event['restored']['base.bin']==vpin['payload'])
        need(got['tokenizer.json']==tok and got['runtime.json']==metadata and got['sources.json']==sources)
        need(got['config.json']==cfg_bytes and got['layout.json']==layout_bytes)
        meta=dict(configuration=pins['cfg'],shape=pins['layout'],representation='little-f32',tensor_sha=vpin['payload'])
        trial=restore(got['base.bin'],meta,json.loads(got['config.json']),classes,np,torch,ids)
        need(layout(trial,torch)==json.loads(got['layout.json']))
        out=predict(trial,prompt,torch)
        need(out==refs[v] and sha(out)==pins['refs'][v-1] and trial is not first and trial is not active)
        val=fit['measure'](tt,trial,chapters,[9,10],26149)['nll_nats_per_byte']
        need(val==seen[v+2] and ids(trial)==vpin['payload'])
        event.update(version=v,prediction=sha(out),validation=val,output_bytes=len(out))
        s['reads'].append(event)
        active=trial
        if stage==0:first=active
        else:
            old=predict(first,prompt,torch)
            need(old==refs[1] and first is not active and ids(first)==pins['versions'][0]['payload'])
            s['retained'].append(sha(old))
    need(s['reads'][1]['counts'][6:]==[4,7,100352] and s['reads'][2]['counts'][6:]==[0,0,0])
    s['phase']=8

def main():
    start=now()
    state={'schema':'P528-v1','program':sha(HERE.read_bytes()),'dependencies':PINS,'reference':REF,'phase':0}
    try:
        need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==5)
        os.umask(0o077)
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            with tempfile.TemporaryDirectory(dir='/tmp',prefix='trial528-') as directory:
                root,book,books=map(lambda x:Path(x).resolve(),sys.argv[1:4])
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
        failure=dict(schema='P528-v1',program=state['program'],phase=state['phase'],complete=False,
                     kind=type(e).__name__,lines=lines)
        print(json.dumps(failure))
        return 1

if __name__=='__main__':raise SystemExit(main())
