"""Full width official CPU matrices with seven additional HCSN ports, including both selected edits."""
from pathlib import Path
import os,sys,json,time
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from span_isolated import *
NAMES=['subject','place','link','commit','emit','one','two']
def tables():
    path=HERE/'openpi_ports.json'
    if not path.is_file():path=HERE/'results/openpi/openpi_ports.json'
    b=path.read_bytes()
    check(digest(b)=='96f2b4cd874feabc637dba9a5949b63369281fc7f5b64e75d4dd258ffc0884ea','weights')
    a=json.loads(b)
    return [a[n]for n in NAMES]
@torch.inference_mode()
def main(src,official,size,patch,data):
    import joint_stem as joint
    from joint_split import stream,read
    start=time.monotonic()
    m=Stem(src,official/size,size,patch)
    m.switch(True)
    pack=bank()
    identity=lambda:fingerprint(m.model,m.manifest)
    init=identity()
    keep,first=activate(m.model,HERE/'lexical_head.json',size)
    inverse=[]
    weights=list(updates())
    for j,v in enumerate(weights):
        undo,n=apply(m.model,len(m.model.blocks),T+1+j,v)
        inverse.append(undo)
    six=identity()
    saved,_=activate42(m.model,pack)
    phy=identity()
    z,_,_=joint.inputs(data)
    aud=stream(z,m.spec['calibration'])
    def old():
        h=torch.cat([m.forward(m.model,v)['hidden']for v in aud.split(40)])
        y=read(h)
        return digest(h[:,:,:T].contiguous().numpy().tobytes()),torch.stack([m.classify(y,a)for a in ARM])
    hidden,scores=old()
    ports=tables();amount=[];undos=[]
    for i,v in enumerate(ports):
        undo,n=apply(m.model,len(m.model.blocks),T+8+i,v['assignment'])
        undos.append(undo);amount.append(n)
    active=identity()
    after,pred=old()
    check(after==hidden and torch.equal(pred,scores),'av')
    s=check_tails(m,np.tile(np.array([25,26,28,16],dtype='i8'),(42,1)),pack,True)
    check(s['errors']==0 and not any(s['old_errors']),'renewal')
    def model(x,state=None):
        return m.forward(m.model,x,state)['hidden'][:,-1,T:T+15]
    x=torch.from_numpy(syn.seq(lex.masks()))
    clock=time.monotonic()
    arr=torch.cat([model(y)for y in x.split(64)]).numpy()
    elapsed=time.monotonic()-clock
    got=arr[:,list(range(6))+list(range(8,15))]
    idx=np.arange(4096)
    phi=(idx[:,None]>>np.arange(12))&1
    ideal=np.stack([idx]+[phi@np.array(v['coefficients'])for v in weights+[r['assignment']for r in ports]],axis=1)
    rounded=np.rint(got).astype('<i2')
    check(np.isfinite(got).all() and np.array_equal(rounded,ideal),'grid')
    ids=[digest(v.tobytes())for v in rounded.T]
    check(ids[6:]==[v['short_sha']for v in ports],'scan')
    sample=np.arange(64)*65
    y=x[sample]
    state=m.forward(m.model,y[:,:2])['state']
    keep2=model(y[:,2:],state).numpy()[:,8:15]
    erase=model(y[:,2:]).numpy()[:,8:15]
    check(np.array_equal(np.rint(keep2),ideal[sample,6:]),'retention')
    check(identity()==active,'changed in read')
    for group in undos[::-1]:
        for row,v in group:row.copy_(v)
    check(identity()==phy,'undo openpi')
    for row,v in saved:row.copy_(v)
    check(identity()==six,'undo position')
    for undo in inverse[::-1]:
        for row,v in undo:row.copy_(v)
    for key,row in sites(m.model):row.copy_(keep[key])
    check(identity()==init,'undo all')
    m.switch(False)
    return dict(cpu=True,torch=str(torch.__version__),program=digest(Path(__file__).read_bytes()),size=size,
     old_hidden_equal=hidden==after,av=scores.numel(),changes=int((pred!=scores).sum()),
     six=six,phy=phy,active=active,restored=init,names=NAMES,additional_writes=amount,common=s,
     columns=ids,max_abs=abs(got-ideal).max(0).tolist(),errors=(ideal!=rounded).sum(0).tolist(),
     erased=(ideal[sample,6:]!=np.rint(erase)).sum(0).tolist(),n=4096,
     edits=[int(np.sum((a>0)!=(b>0)))for a,b in zip(rounded[2048:,-3:-1].T,rounded[2048:,-2:].T)],
     grid_s=elapsed,total_s=time.monotonic()-start)
if __name__=='__main__':
    a,b,c,d,e=sys.argv[1:]
    print(json.dumps(main(Path(a),Path(b),c,Path(d),Path(e)),sort_keys=True,indent=1))
