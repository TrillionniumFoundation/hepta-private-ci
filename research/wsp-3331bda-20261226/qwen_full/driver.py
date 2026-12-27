"""Read a fixed local Qwen snapshot, verify a published sparse edit and revert."""
import contextlib,hashlib,io,json,os,sys,time
from pathlib import Path
from acquire import ROOT,FILES,REV,WEIGHT,validate
from tasks import probes,digest
import numpy as np
for k in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY'):
    os.environ[k]='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'reproduction'))
from verify_sparks import BASE_REVISION,load_release,P,BUNDLE,audit_patch,require

PIN='b3600878290c6cf07c929fd76ac381e4214b9949aeaf92bf0dd4e785c0d5226b'
END=[248044,248046]
THINK_END=248069
SMOKE='Respond only with the final numerical result of six plus one.'
ARMS=('base','both','lower','upper')
sha=lambda b:hashlib.sha256(b).hexdigest()
pack=lambda d:json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def store(p,d):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    raw=pack(d)
    part=p.with_suffix('.part')
    if p.exists():
        require(p.read_bytes()==raw,'object differs')
        return
    with part.open('wb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(part,p)
    part.unlink()

def headroom(initial=False):
    start=time.monotonic()
    while True:
        m=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
        p=float(Path('/proc/pressure/memory').read_text().split('full avg10=')[1].split()[0])
        if m<(8000000 if initial else 3900000):
            raise MemoryError('headroom')
        if p<3.:return
        if time.monotonic()-start>540:
            raise MemoryError('pressure')
        time.sleep(6)

def verify_assets():
    require(__debug__ and REV==BASE_REVISION and digest(probes())==PIN,'version')
    for n,t in FILES.items():validate(ROOT/n,*t)
    data=load_release(Path('replay'))
    audit_patch(data,None)
    return data

def boot():
    headroom(True)
    data=verify_assets()
    import torch,transformers
    from transformers import AutoTokenizer,Qwen3_5ForConditionalGeneration
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    tok=AutoTokenizer.from_pretrained(str(ROOT),local_files_only=True,trust_remote_code=False,padding_side='left')
    require((tok.pad_token_id,tok.eos_token_id)==tuple(END),'terminators')
    require(tok.encode('</think>',add_special_tokens=False)==[THINK_END],'think marker')
    require(all(tok.encode(str(i),add_special_tokens=False)==[i+15] for i in range(10)),'digits')
    headroom(True)
    model,info=Qwen3_5ForConditionalGeneration.from_pretrained(str(ROOT),local_files_only=True,dtype=torch.bfloat16,
         attn_implementation='eager',output_loading_info=True)
    model.requires_grad_(False).eval()
    errors={k:len(t) for k,t in info.items() if t}
    if errors:print('load diagnostics',errors,[str(k)[:95] for t in info.values() if t for k in list(t)[:2]],flush=True)
    require(not any(info.get(k) for k in ['missing_keys','mismatched_keys','error_msgs']),'incomplete load')
    require(all(x.startswith('mtp.') for x in info.get('unexpected_keys',[])),'unexpected')
    meta=dict(revision=REV,weight=FILES[WEIGHT][1],bundle=BUNDLE,tasks=PIN,torch=str(torch.__version__),
              transformers=str(transformers.__version__),numpy=np.__version__,layers=24,attn='eager',device='cpu',
              code=sha(Path(__file__).read_bytes()),unique_parameters=sum(v.numel() for v in model.parameters()),
              trainable=sum(t.numel() for t in model.parameters() if t.requires_grad),diagnostics=errors)
    require(len(model.model.language_model.layers)==24 and meta['trainable']==0,'architecture')
    tensors=[]
    desc=json.loads(data[P+'edit/manifest.json'])
    with np.load(io.BytesIO(data[P+'edit/edit.npz']),allow_pickle=False) as f:
        for j,m in enumerate(desc['tensors']):
            t=model.get_parameter(m['name'])
            require(t.device.type=='cpu' and t.dtype==torch.bfloat16 and tuple(t.shape)==(1024,3584),'dtype')
            require(t.is_contiguous(),'layout')
            # Detach these two parameters from any mmap by allocating new storage.
            t.set_(t.detach().clone())
            words=t.view(torch.uint16).numpy().ravel()
            require(sha(words.tobytes())==m['base_sha256'],'loaded tensor')
            idx=f[f't{j}_idx'].copy()
            tensors.append((words,idx,f[f't{j}_val'].copy(),m))
    return model,tok,tensors,meta

@contextlib.contextmanager
def change(tensors,k):
    require(k in ARMS and len(tensors)==2,'arm')
    applied=[]
    try:
        for j,(words,idx,val,m) in enumerate(tensors):
            require(sha(words.tobytes())==m['base_sha256'],'prior')
            if k in ('both',('lower','upper')[j]):
                applied.append((words,idx,words[idx].copy(),m))
                words[idx]=val
                require(sha(words.tobytes())==m['edited_sha256'],'patch')
        yield [sha(t[0].tobytes()) for t in tensors]
    finally:
        for words,idx,old,m in reversed(applied):
            words[idx]=old
        for words,_,_,m in tensors:
            require(sha(words.tobytes())==m['base_sha256'],'rollback')

def batch(tok,texts,thinking):
    src=[tok.apply_chat_template([dict(role='user',content=x)],tokenize=False,add_generation_prompt=True,
             enable_thinking=thinking) for x in texts]
    require(all(s.endswith('<think>\n' if thinking else '</think>\n\n') for s in src),'format')
    y=tok(src,add_special_tokens=False,padding=True,return_tensors='pt')
    out={k:y[k] for k in ('input_ids','attention_mask')}
    require((out['attention_mask'][:,-1]==1).all(),'padding')
    return out

def next_token(model,x):
    import torch
    with torch.inference_mode():
        z=model(**x,logits_to_keep=1,use_cache=False).logits[:,-1,:].float()
    require(torch.isfinite(z).all(),'logits')
    return z
def greedy(model,x,budget):
    import torch
    from transformers import GenerationConfig
    cfg=GenerationConfig(max_new_tokens=budget,do_sample=False,num_beams=1,pad_token_id=END[0],
                         eos_token_id=END,use_cache=True)
    with torch.inference_mode():
        ids=model.generate(**x,generation_config=cfg)
    out=ids[:,x['input_ids'].shape[1]:].tolist()
    return [row[:next((j+1 for j,v in enumerate(row) if v in END),len(row))] for row in out]

def smoke():
    model,tok,tensors,meta=boot()
    print('boot',json.dumps(meta),flush=True)
    x=batch(tok,[SMOKE],False)
    output=[]
    for k in ['base','both','lower','upper','base']:
        headroom()
        with change(tensors,k) as h:
            t=time.monotonic()
            u=next_token(model,x)
            s=sha(u.numpy().tobytes())
            g=greedy(model,x,4)
            require(int(u[0].argmax())==g[0][0],'greedy starts')
        output.append(s)
        print(json.dumps(dict(k=k,hash=s,elapsed=round(time.monotonic()-t,3),length=len(g[0]))),flush=True)
    require(output[0]==output[-1] and len(set(output))==4,'readback')
    verify_assets()
    print('smoke verified',flush=True)
if __name__=='__main__':
    smoke()
