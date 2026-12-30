"""Mode-conditioned reference with zero output offset. Run continuous bounded microticks without swapping hidden state."""
import sys,json,os,time
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from process_six import *
def bank():
    p=HERE/'process_span.json'
    if not p.is_file():p=HERE/'weights'/p.name
    b=p.read_bytes()
    check(digest(b)=='d4e1d77627732b813e1f8bf7170feaf358252a8d661f9d1fa1f26221aaecb43e','assignment')
    return json.loads(b)
def sites42(model):
    a=model.blocks[0]
    check(not a.out.weight[:T+6,HI].count_nonzero(),'old overlap')
    yield a.drive.weight[LO:HI,15:18]
    for x in (a.drive,a.time,a.gate):
        yield x.weight[HI];yield x.bias[HI:HI+1]
    for b in model.blocks:
        yield b.out.weight[T+6:T+8]
        yield b.out.bias[T+6:T+8]
def activate42(model,pack):
    before=[]
    a=model.blocks[0]
    u,v,w,j,k=pack['width'][str(a.drive.weight.shape[0])]
    for p in sites42(model):
        before.append((p,p.clone()))
        p.zero_()
    a.drive.weight[LO:HI,15:18]=torch.tensor([u,v,w])
    a.drive.weight[HI,19:21]=torch.tensor([j,k])
    a.drive.bias[HI]=-32
    a.gate.weight[HI].copy_(a.gate.weight[LO])
    a.gate.bias[HI]=a.gate.bias[LO]
    a.out.weight[T+6:T+8,HI]=torch.tensor([1.,-1.])
    ref=float(syn.pulses()[4])
    a.out.weight[T+6,HI-1]=6*(.375-pack['high'])/ref
    a.out.weight[T+7,HI-1]=6*(pack['low']-.375)/ref
    return before,sum(int((x!=y).sum())for x,y in before)
def batch(pack,masks,prepare=True):
    # 42 histories. One identical tail per group of three classes, including two expiry ages.
    p=np.zeros((42,115,32),dtype='f4')
    p[:,:,[14,18]]=1
    p[:,:,21:31]=1
    goal=[]
    for i in range(42):
        delay=i//3;op=1+i%3
        stop=115-delay
        start=stop-pack['clock'][op]
        check(start>=pack['clock'][0] or op==3,'reset')
        if op!=3:
            p[i,start:stop,18]=0
            p[i,start:stop,18+op]=1
        goal.append(op if op<3 and delay+5<=pack['age']else 0)
    if prepare:
        p[:,-3:,14]=0
        for t in range(3):p[:,t-3,15+t]=1
    check(np.all((p*p).sum(-1)==12),'norm')
    suffix=syn.seq(masks)
    x=torch.from_numpy(np.concatenate([p,suffix],axis=1))
    return x,np.asarray(goal)
def check_tails(m,q,pack,prepare):
    x,truth=batch(pack,q,prepare)
    z=m.forward(m.model,x,return_edit_cache=True,cache_blocks=[0])
    c=z['cache']['blocks'][0]
    b=c['b'][:,-1,HI].numpy()
    h=z['hidden'][:,-1,T:T+8].numpy()
    check(np.isfinite(h).all(),'finite')
    ideal=q[:,0]+64*q[:,1]
    phi=(ideal[:,None]>>np.arange(12))&1
    prior=np.stack([ideal]+[phi@np.array(v['coefficients'])for v in updates()],axis=1)
    choose=(h[:,6]>0).astype('i8')+2*(h[:,7]>0).astype('i8')
    direct=(b>pack['high']).astype('i8')+2*(b<pack['low']).astype('i8')
    check(np.array_equal(choose,direct),'output threshold')
    dt=c['dt'][:,:,HI]
    energy=c['events'][:,:,HI]
    pre=c['drive_pre'][:,:115,HI]
    return dict(n=len(x),n_common=36,decision=choose.tolist(),expected=truth.tolist(),
       errors=int((choose!=truth).sum()),common_errors=int((choose[:36]!=truth[:36]).sum()),
       expiry_errors=int((choose[36:]!=truth[36:]).sum()),distinguishable=len(set(choose[:36].tolist())),
       ref0=np.unique(c['drive_pre'][0,112:115,LO:HI].numpy()).tolist(),
       drive=np.unique(pre.numpy()).tolist(),clock=[float(dt.min()),float(dt.max())],
       events=float(energy.double().sum()),ticks=int(energy.numel()),
       init_error=[float(abs(c[k][:,114,LO:HI]-.5).max())for k in ('b','ready')],
       margin=float(abs(h[:,6:]).min()),max_error=abs(h[:,:6]-prior).max(0).tolist(),
       old_errors=(np.rint(h[:,:6])!=prior).sum(0).tolist(),
       tail_sha=digest(x[:,-5:].numpy().tobytes()),outputs=digest(h.tobytes()),
       state_minima=[float(b[truth==i].min())for i in range(3)],
       state_maxima=[float(b[truth==i].max())for i in range(3)])

@torch.inference_mode()
def run(src,official,size,patch,data):
    import joint_stem as joint
    from joint_split import stream,read
    t=time.monotonic()
    m=Stem(src,official/size,size,patch)
    m.switch(True)
    pack=bank()
    identity=lambda:fingerprint(m.model,m.manifest)
    prior=identity()
    keep,first=activate(m.model,HERE/'lexical_head.json',size)
    inverse=[]
    for j,v in enumerate(updates()):
        undo,n=apply(m.model,len(m.model.blocks),T+1+j,v)
        inverse.append(undo)
    six=identity()
    z,_,_=joint.inputs(data)
    aud=stream(z,m.spec['calibration'])
    def old():
        h=torch.cat([m.forward(m.model,v)['hidden']for v in aud.split(40)])
        y=read(h)
        return digest(h[:,:,:T].contiguous().numpy().tobytes()),torch.stack([m.classify(y,a)for a in ARM])
    ref,scores=old()
    saved,writes=activate42(m.model,pack)
    active=identity()
    actual,after=old()
    def observed():
        hidden,val=old()
        return dict(hidden=hidden==ref,changed=int((val!=scores).sum()),choices=int((val.argmax(-1)!=scores.argmax(-1)).sum()),peak=float((val-scores).abs().max()))
    a=m.model.blocks[0]
    diag={}
    safe=[(p,p.clone())for p in (a.out.weight[T+6:T+8,HI-1],a.out.bias[T+6:T+8],a.gate.weight[HI],a.gate.bias[HI:HI+1])]
    diag['gated_reference']=observed()
    a.out.weight[T+6:T+8,HI-1].zero_()
    diag['gated_raw']=observed()
    a.out.bias[T+6]=6*(.375-pack['high'])
    a.out.bias[T+7]=6*(pack['low']-.375)
    diag['gated_bias']=observed()
    a.gate.weight[HI].zero_()
    a.gate.bias[HI]=128.
    diag['open_bias']=observed()
    a.out.bias[T+6:T+8].zero_()
    diag['open_raw']=observed()
    for row,u in safe:row.copy_(u)
    check(identity()==active,'controls')
    check(ref==actual and torch.equal(after,scores),'old regression')
    common=np.tile(np.array([25,26,28,16],dtype='i8'),(42,1))
    varied=lex.masks()[np.arange(42)*97]
    check(len(set(map(tuple,common)))==1,'identical observations')
    tick=time.monotonic()
    results={}
    for name,q,prep in [('common',common,True),('varied',varied,True)]:
        results[name]=check_tails(m,q,pack,prep)
    seconds=time.monotonic()-tick
    check(identity()==active,'cold read')
    for row,u in saved:row.copy_(u)
    check(identity()==six,'first undo')
    for undo in inverse[::-1]:
        for row,u in undo:row.copy_(u)
    for name,row in sites(m.model):row.copy_(keep[name])
    check(identity()==prior,'all undo')
    m.switch(False)
    return dict(size=size,cpu=True,torch=str(torch.__version__),program=digest(Path(__file__).read_bytes()),
         start=prior,six=six,active=active,writes=writes,results=results,restored=True,
         controls=diag,old_hidden_equal=ref==actual,old_scores_changed=int((scores!=after).sum()),
         n_scores=scores.numel(),seconds=seconds,total=time.monotonic()-t)
if __name__=='__main__':
    src,official,size,patch,data=sys.argv[1:]
    print(json.dumps(run(Path(src),Path(official),size,Path(patch),Path(data)),indent=1,sort_keys=True))
