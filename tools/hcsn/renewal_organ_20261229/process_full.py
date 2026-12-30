"""Simultaneous lexical and process readout weights in a complete CPU checkpoint."""
import sys,time,os,json,base64
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lexical_full import sites,activate,T,LO,HI,lex,syn
from joint_checkpoint import Stem,torch,np,check,fingerprint,digest
READ=T+1
@torch.inference_mode()
def run(src,official,size,patch,lexical,policy):
    start=time.monotonic()
    check(digest(lexical.read_bytes())=='ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781','word')
    check(digest(policy.read_bytes())=='9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae','gate')
    g=json.loads(policy.read_bytes())
    m=Stem(src,official/size,size,patch)
    m.switch(True)
    initial=fingerprint(m.model,m.manifest)
    z=torch.from_numpy(syn.seq(lex.masks()))
    probe=z[::64].clone()
    probe[:,:,31]=0.
    def baseline():
        return digest(m.forward(m.model,probe)['hidden'][:,:,:T].contiguous().numpy().tobytes())
    old=baseline()
    saved,count=activate(m.model,lexical,size)
    parent=fingerprint(m.model,m.manifest)
    def slots():
        for i,block in enumerate(m.model.blocks):
            yield block.out.weight[READ]
            yield block.out.bias[READ:READ+1]
    r=g['readout'][str(len(m.model.blocks))]
    raw=base64.b64decode(r['f32'],validate=True)
    check(digest(raw)==r['sha'],'gate id')
    prior=[];additional=0
    for j,row in enumerate(slots()):
        prior.append(row.clone())
        row.zero_()
        if not j:row[LO:HI]=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy())
        additional+=int((prior[-1]!=row).sum())
    active=fingerprint(m.model,m.manifest)
    keep=baseline()
    def read(x):
        return torch.cat([m.forward(m.model,q)['hidden'][:,-1,T:READ+1].clone() for q in x.split(64)]).numpy()
    tic=time.monotonic()
    y=read(z)
    elapsed=time.monotonic()-tic
    idx=np.arange(4096)
    score=((idx[:,None]>>np.arange(12))&1)@np.asarray(g['coefficients'])
    ideal=np.stack([idx,score],axis=1)
    delta=np.abs(y-ideal)
    # Include inactive and active feature bit 11, at 64 distinct within-stratum positions.
    at=np.arange(64)*64+np.arange(64)
    x=z[at]
    carry=m.forward(m.model,x[:,:2])['state']
    carried=m.forward(m.model,x[:,2:],carry)['hidden'][:,-1,T:READ+1].numpy()
    reset=read(x[:,2:])
    off=read(probe)
    check(active==fingerprint(m.model,m.manifest),'inference write')
    for row,v in zip(slots(),prior,strict=True):row.copy_(v)
    check(parent==fingerprint(m.model,m.manifest),'policy rollback')
    for name,row in sites(m.model):row.copy_(saved[name])
    check(initial==fingerprint(m.model,m.manifest),'word rollback')
    m.switch(False)
    def errors(arr,goal):return (np.rint(arr)!=goal).sum(0).tolist()
    return dict(program=digest(Path(__file__).read_bytes()),source=digest(Path(__file__).with_name('lexical_full.py').read_bytes()),
        size=size,torch=str(torch.__version__),gpu=False,n=len(y),initial=initial,lexical_parent=parent,
        child=active,rollback=[True,True],initial_changed=count,additional=additional,
        max_error=delta.max(0).tolist(),errors=errors(y,ideal),finite=bool(np.isfinite(y).all()),
        binary_margin=float(np.min(abs(y[2048:,1]))),active_gate_errors=int(((y[2048:,1]>0)!=(score[2048:]>0)).sum()),
        old_equal=old==keep,before=old,after=keep,cut=64,carry_errors=errors(carried,ideal[at]),
        reset_errors=errors(reset,ideal[at]),off_errors=errors(off,ideal[::64]),
        lexical_sha=digest(np.rint(y[:,0]).astype('<u2').tobytes()),
        gate_sha=digest(np.rint(y[:,1]).astype('<i2').tobytes()),
        prediction_sha=digest(y.tobytes()),forward_seconds=elapsed,seconds=time.monotonic()-start)
if __name__=='__main__':
    src,official,size,patch,word,head=sys.argv[1:]
    print(json.dumps(run(Path(src),Path(official),size,Path(patch),Path(word),Path(head)),indent=1,sort_keys=True))
