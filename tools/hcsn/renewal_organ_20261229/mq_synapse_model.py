"""Add a lexical-schedule role to the published split-clock model, then remove it."""
import sys,os,time,json,io
from pathlib import Path
from hashlib import sha256
os.environ['CUDA_VISIBLE_DEVICES']=''
sys.path.insert(0,str(Path(__file__).resolve().parent))
import joint_checkpoint as j
import joint_stem as paired
import mq_synapse as syn
from joint_checkpoint import np,torch,check,digest,Stem,fingerprint
T=syn.TARGET
LO,HI=syn.BEGIN,syn.END
def site(model):
    # The second layer and later ones have no direct residual path to the role.
    for i,block in enumerate(model.blocks):
        if i==0:
            for name in ('drive','gate','time'):
                module=getattr(block,name)
                yield name+'.weight',module.weight[LO:HI]
                yield name+'.bias',module.bias[LO:HI]
            check(not block.out.weight[:T,LO:HI].count_nonzero(),'old dependence')
        yield f'out_weight_{i}',block.out.weight[T]
        yield f'out_bias_{i}',block.out.bias[T:T+1]
def assign(model):
    saved={};changes=0
    w=syn.rows(model.config.width,len(model.blocks))
    for label,u in site(model):
        saved[label]=u.clone()
        if label in w:u.copy_(torch.from_numpy(w[label]))
        else:
            u.zero_()
            if label=='out_weight_0':u[LO:HI]=torch.from_numpy(w['output'])
        changes+=int((u!=saved[label]).sum())
    return saved,changes
def restore(model,saved):
    for name,u in site(model):u.copy_(saved[name])
def oldtest(s,z):
    h=s.hidden(z)
    logits=[s.classify(h,k).contiguous() for k in j.ARM]
    classes={k:q.reshape(-1,2,10).argmax(2).numpy() for k,q in zip(j.ARM,logits)}
    b=io.BytesIO()
    np.savez(b,**classes)
    return digest(b.getvalue()),digest(torch.stack(logits).numpy().tobytes()),digest(h[:,:195].contiguous().numpy().tobytes())
def score(s,z):
    return torch.cat([s.forward(s.model,x)['hidden'][:,-1,T].clone() for x in z.split(64)]).numpy()
@torch.inference_mode()
def run(src,official,data,size,patch,masks,out):
    t0=time.monotonic()
    s=Stem(src,official/size,size,patch)
    s.switch(True)
    initial=fingerprint(s.model,s.manifest)
    z,_,_=paired.inputs(data)
    before=oldtest(s,z)
    ts=time.monotonic()
    saved,count=assign(s.model)
    edited=fingerprint(s.model,s.manifest)
    after=oldtest(s,z)
    ms=json.loads(masks.read_bytes())
    check(digest(masks.read_bytes())=='269a74be63749d12ebe3da7f4d364a82427955d8a693da1415af0a302dc68c55','schedules')
    x=torch.from_numpy(syn.seq(ms))
    target=syn.ideal(ms)
    tf=time.monotonic()
    observed=score(s,x)
    tr=time.monotonic()
    errors=int(np.count_nonzero(np.rint(observed)!=target))
    error=float(np.max(abs(observed-target)))
    # The first 64 schedules exercise actual state transfer through every block.
    q=x[:64]
    first=s.forward(s.model,q[:,:4])
    carried=s.forward(s.model,q[:,4:],first['state'])['hidden'][:,-1,T].numpy()
    erased=s.forward(s.model,q[:,4:])['hidden'][:,-1,T].numpy()
    gateoff=q.clone()
    gateoff[:,:,31]=0
    off=score(s,gateoff)
    sample_diff=int((np.rint(carried)!=target[:len(q)]).sum())
    check(edited==fingerprint(s.model,s.manifest),'mutation')
    restore(s.model,saved)
    check(initial==fingerprint(s.model,s.manifest),'failed restore')
    s.switch(False)
    packet=dict(masks=digest(masks.read_bytes()),values=observed.tolist())
    with out.open('x') as f:json.dump(packet,f,separators=(',',':'))
    return dict(program=digest(Path(__file__).read_bytes()),generator=digest(Path(syn.__file__).read_bytes()),
        size=size,torch=torch.__version__,threads=torch.get_num_threads(),width=s.model.config.width,
        masks=packet['masks'],scores=digest(out.read_bytes()),n=len(ms),changed=count,
        old=initial,role=edited,restored=True,prior=before,current=after,numeric_differences=errors,
        max_abs=error,probe=len(q),resumed_errors=sample_diff,
        max_resumed_delta=float(abs(carried-observed[:len(q)]).max()),
        erased_errors=int((np.rint(erased)!=target[:len(q)]).sum()),
        disabled_nonzero=int(np.count_nonzero(off)),old_fields=120*2*4,
        load_and_replay_s=ts-t0,edit_and_check_s=tf-ts,full_s=tr-tf,
        total_s=time.monotonic()-t0,gpu=False,
        passes=before==after and before[0]=='b1523605c6fd318c2e48c6553c870f6c6e0ea02aa468ede2289694a1bf7a32c2'
        and errors==0 and sample_diff==0 and not np.count_nonzero(off))
if __name__=='__main__':
    src,official,data,size,patch,masks,out=sys.argv[1:]
    result=run(Path(src),Path(official),Path(data),size,Path(patch),Path(masks),Path(out))
    print(json.dumps(result,sort_keys=True,indent=1))
