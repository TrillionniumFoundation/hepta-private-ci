"""Real six-channel edit plus full image/audio replay on every model size. No optimizer."""
import sys,os,time,json,base64,io
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lexical_full import T,LO,HI,activate,sites,lex,syn
from joint_checkpoint import Stem,ARM,torch,np,digest,fingerprint,check
LOCKS=('9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae',
       '081b89bf53c6b19ee7fb346ff00617b63da4d05a94a51a8f901c619a674811b4',
       '0c4264d93ae6249074f8330f6faec3572d488d9defd7d62c4e99bcc2a106a7b5',
       '4b36f9f8d8db34cb94269eb8187dd42e363e3e806e38035a9cf3ad84ae187ccc',
       'fbfebc4928357905ea931609c50bb1f2196e5fd4e2a35b417d35ec3b9d4eb9bc')
def apply(model,depth,index,pack):
    v=pack['readout'][str(depth)]
    a=base64.b64decode(v['f32'],validate=True)
    check(digest(a)==v['sha'] and len(a)==41*4,'coefficients')
    saved=[]
    for i,b in enumerate(model.blocks):
        for row in [b.out.weight[index],b.out.bias[index:index+1]]:
            saved.append((row,row.clone()));row.zero_()
        if not i:b.out.weight[index,LO:HI]=torch.from_numpy(np.frombuffer(a,dtype='<f4').copy())
    return saved,sum(int((a!=b).sum()) for a,b in saved)
def updates():
    for f,h in zip(('process_readout.json','process_online.json','process_selector.json','process_live.json','process_loc.json'),LOCKS,strict=True):
        p=HERE/f
        if not p.is_file():p=HERE/'weights'/f
        check(digest(p.read_bytes())==h,'assignment')
        yield json.loads(p.read_bytes())
@torch.inference_mode()
def run(src,official,size,patch,data):
    import joint_stem as joint
    from joint_split import stream,read
    tick=time.monotonic()
    m=Stem(src,official/size,size,patch)
    m.switch(True)
    z,_,_=joint.inputs(data)
    aud=stream(z,m.spec['calibration'])
    def identity():return fingerprint(m.model,m.manifest)
    def old():
        h=torch.cat([m.forward(m.model,v)['hidden']for v in aud.split(40)])
        y=read(h)
        scores=torch.stack([m.classify(y,a)for a in ARM])
        chosen=scores.reshape(4,len(z),2,10).argmax(3)
        buf=io.BytesIO()
        np.savez(buf,**{n:chosen[j].numpy()for j,n in enumerate(ARM)})
        return digest(h[:,:,:T].contiguous().numpy().tobytes()),digest(buf.getvalue()),scores
    reference,choices,prior=old()
    check(choices=='b1523605c6fd318c2e48c6553c870f6c6e0ea02aa468ede2289694a1bf7a32c2','old decisions')
    fingerprints=[identity()]
    head=HERE/'lexical_head.json'
    check(digest(head.read_bytes())=='ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781','word')
    keep,first=activate(m.model,head,size)
    fingerprints.append(identity())
    inverse=[]
    writes=[first]
    weights=list(updates())
    depth=len(m.model.blocks)
    for j,v in enumerate(weights):
        undo,n=apply(m.model,depth,T+1+j,v)
        inverse.append(undo);writes.append(n);fingerprints.append(identity())
    obs,after,now=old()
    check(torch.isfinite(now).all(),'not finite')
    x=torch.from_numpy(syn.seq(lex.masks()))
    def read6(x):
        return torch.cat([m.forward(m.model,q)['hidden'][:,-1,T:T+6].clone()for q in x.split(64)]).numpy()
    t=time.monotonic()
    values=read6(x)
    elapsed=time.monotonic()-t
    idx=np.arange(4096)
    phi=(idx[:,None]>>np.arange(12))&1
    ideal=np.stack([idx]+[phi@np.array(v['coefficients'])for v in weights],axis=1)
    err=abs(values-ideal)
    rounded=np.rint(values).astype('<i2')
    check(np.isfinite(values).all()and np.array_equal(rounded,ideal),'grid')
    bias=int(weights[2]['bias'])
    a,b,c,h,u,w=rounded.T
    check(min(abs(u[2048:]))>=1 and min(abs(w[2048:]))>=1,'life margin')
    route=np.where(h+bias>0,c,b)
    flips=np.flatnonzero((b>0)!=(route>0)).tolist()
    check(flips==[2093,2156,2158],'unexpected decisions')
    sampled=np.arange(64)*64+np.arange(64)
    q=x[sampled]
    carry=m.forward(m.model,q[:,:2])['state']
    kept=m.forward(m.model,q[:,2:],carry)['hidden'][:,-1,T:T+6].numpy()
    erased=read6(q[:,2:])
    check(fingerprints[-1]==identity(),'read changed parameters')
    for j in range(4,-1,-1):
        for row,value in inverse[j]:row.copy_(value)
        check(identity()==fingerprints[j+1],'inverse gate')
    for name,row in sites(m.model):row.copy_(keep[name])
    check(identity()==fingerprints[0],'inverse word')
    m.switch(False)
    return dict(size=size,depth=depth,gpu=False,torch=str(torch.__version__),n=len(x),stages=fingerprints,
      edits=writes,restores=6,weights=LOCKS,program=digest(Path(__file__).read_bytes()),
      errors=(ideal!=rounded).sum(0).tolist(),max_error=err.max(0).tolist(),
      carry=(np.rint(kept)!=ideal[sampled]).sum(0).tolist(),reset=(np.rint(erased)!=ideal[sampled]).sum(0).tolist(),
      port_ids=[digest(col.tobytes())for col in rounded.T],eligible=int((h+bias>0).sum()),
      score_changes=int((route!=b).sum()),flips=flips,
      vote_sha=digest(np.packbits(route>0,bitorder='little').tobytes()),
      old_hidden_equal=reference==obs,old_choice_equal=choices==after,
      old_scores_n=now.numel(),old_scores_changed=int((prior!=now).sum()),old_decisions=choices,
      prediction_id=digest(values.tobytes()),forward_s=elapsed,total_s=time.monotonic()-tick)
if __name__=='__main__':
    src,official,size,patch,data=sys.argv[1:]
    print(json.dumps(run(Path(src),Path(official),size,Path(patch),Path(data)),indent=1,sort_keys=True))
