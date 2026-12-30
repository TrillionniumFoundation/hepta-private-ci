"""Test the exact 9-significand-bit table and a BF16 negative control on real checkpoints."""
from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_synapse_load as load
from mq_synapse_model import torch,check,np,digest,fingerprint,syn,Stem,LO,HI
@torch.inference_mode()
def evaluate(src,official,data,size,patch,masks,weights,cert,out):
    tic=time.monotonic()
    s=Stem(src,official/size,size,patch)
    s.switch(True)
    base=fingerprint(s.model,s.manifest)
    release=load.apply(s,weights)
    role=fingerprint(s.model,s.manifest)
    width=s.model.config.width
    precision=json.loads(cert.read_bytes())['precision'][str(width)]
    q=torch.tensor(precision['weights'],dtype=torch.float32)
    check(q.shape==(41,),'shape')
    for v in q.tolist():
        n=abs(v.as_integer_ratio()[0])
        while n and n%2==0:n//=2
        check(n.bit_length()<=9,'significand')
    layer=s.model.blocks[0].out
    before=layer.weight[195,LO:HI].clone()
    negative=before.to(torch.bfloat16).float()
    # Two extra observables from the same gate outputs. Clear their other residuals.
    saved=[]
    for block in s.model.blocks:
        for u in (block.out.weight[196:198],block.out.bias[196:198]):
            saved.append((u,u.clone()))
            u.zero_()
    layer.weight[196,LO:HI].copy_(q)
    layer.weight[197,LO:HI].copy_(negative)
    identity=fingerprint(s.model,s.manifest)
    schedule=json.loads(masks.read_bytes())
    check(digest(masks.read_bytes())=='269a74be63749d12ebe3da7f4d364a82427955d8a693da1415af0a302dc68c55','input')
    x=torch.from_numpy(syn.seq(schedule))
    z=syn.ideal(schedule)
    start=time.monotonic()
    y=torch.cat([s.forward(s.model,b)['hidden'][:,-1,195:198].clone() for b in x.split(64)]).numpy()
    elapsed=time.monotonic()-start
    checks={}
    for j,key in enumerate(('original','corrected9','bf16')):
        loss=np.abs(y[:,j]-z)
        checks[key]=dict(peak=float(loss.max()),errors=int(np.count_nonzero(np.rint(y[:,j])!=z)),
                         outside=int(np.count_nonzero(loss>=.5)))
    for a,b in saved:a.copy_(b)
    check(fingerprint(s.model,s.manifest)==role,'restore extra')
    release()
    check(fingerprint(s.model,s.manifest)==base,'restore sensory')
    s.switch(False)
    b=json.dumps(dict(masks=digest(masks.read_bytes()),original=y[:,0].tolist(),values=y[:,1].tolist(),
                      bf16=y[:,2].tolist()),sort_keys=True,separators=(',',':')).encode()
    with out.open('xb') as f:f.write(b)
    return dict(size=size,program=digest(Path(__file__).read_bytes()),weights=digest(weights.read_bytes()),
        precision=digest(cert.read_bytes()),n=len(z),original_role=role,all_roles=identity,
        overlay_changes=int((q!=before).sum()),precision_checks=checks,cpu_forward_seconds=elapsed,
        seconds=time.monotonic()-tic,restored=True,output=digest(b),gpu=False,
        passes=checks['corrected9']['outside']==checks['original']['outside']==0 and checks['bf16']['errors']>0)
if __name__=='__main__':
    src,official,data,size,patch,masks,w,c,out=sys.argv[1:]
    print(json.dumps(evaluate(Path(src),Path(official),Path(data),size,Path(patch),
        Path(masks),Path(w),Path(c),Path(out)),sort_keys=True,indent=1))
