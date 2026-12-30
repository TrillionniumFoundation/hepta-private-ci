"""CPU-only full checkpoint replay of a two-token readout on the shared split stem."""
from pathlib import Path
import sys,json,time,os
os.environ['CUDA_VISIBLE_DEVICES']=''
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import joint_checkpoint as jc
from joint_checkpoint import Stem,torch,np,check,fingerprint,digest
import lexical_projection as lex
from lexical_projection import syn
T,LO,HI=syn.TARGET,syn.BEGIN,syn.END
def sites(model):
    for j,b in enumerate(model.blocks):
        if not j:
            check(not b.out.weight[:T,LO:HI].count_nonzero(),'old dependency')
            for k in ('drive','gate','time'):
                x=getattr(b,k)
                yield k+'.weight',x.weight[LO:HI]
                yield k+'.bias',x.bias[LO:HI]
        yield 'output'+str(j),b.out.weight[T]
        yield 'offset'+str(j),b.out.bias[T:T+1]
def activate(model,head,size):
    saved={};changes=0
    width,layers=lex.SPECS[size]
    check((model.config.width,len(model.blocks))==(width,layers),'shape')
    table=syn.rows(width,layers)
    for name,row in sites(model):
        saved[name]=row.clone()
        if name in table:row.copy_(torch.from_numpy(table[name]))
        else:
            row.zero_()
            if name=='output0':row[LO:HI]=torch.from_numpy(lex.load(head,size))
        changes+=int((saved[name]!=row).sum())
    return saved,changes
def previous(m,x):
    act=m.forward(m.model,x)['hidden'][:,:,:T].contiguous()
    return digest(act.numpy().tobytes())
@torch.inference_mode()
def run(src,official,size,patch,head):
    start=time.monotonic()
    check(digest(head.read_bytes())=='ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781','head')
    m=Stem(src,official/size,size,patch)
    m.switch(True)
    initial=fingerprint(m.model,m.manifest)
    z=torch.from_numpy(syn.seq(lex.masks()))
    inactive=z[::64].clone()
    inactive[:,:,31]=0.
    old=previous(m,inactive)
    saved,count=activate(m.model,head,size)
    active=fingerprint(m.model,m.manifest)
    keep=previous(m,inactive)
    tic=time.monotonic()
    def read(x):
        return torch.cat([m.forward(m.model,q)['hidden'][:,-1,T].clone()for q in x.split(64)]).numpy()
    predictions=read(z)
    elapsed=time.monotonic()-tic
    errs=np.abs(predictions-np.arange(4096))
    codes=np.rint(predictions).astype('<u2')
    # Preserve both state coordinates across a two-clock boundary.
    xx=z[::64]
    cut=m.forward(m.model,xx[:,:2])
    carry=m.forward(m.model,xx[:,2:],cut['state'])['hidden'][:,-1,T].numpy()
    erase=read(xx[:,2:])
    gateoff=read(inactive)
    check(active==fingerprint(m.model,m.manifest),'inference')
    for name,row in sites(m.model):row.copy_(saved[name])
    check(initial==fingerprint(m.model,m.manifest),'inverse')
    m.switch(False)
    target=np.arange(4096)[::64]
    return dict(program=digest(Path(__file__).read_bytes()),head=digest(head.read_bytes()),
       jc=digest(Path(jc.__file__).read_bytes()),lex=digest(Path(lex.__file__).read_bytes()),
       torch=str(torch.__version__),size=size,threads=torch.get_num_threads(),n=len(z),gpu=False,
       changed=count,initial=initial,active=active,rollback=True,before=old,after=keep,old_equal=old==keep,
       maximum_error=float(errs.max()),errors=int((codes!=np.arange(4096)).sum()),
       finite=bool(np.isfinite(predictions).all()),code_sha=digest(codes.tobytes()),
       prediction_sha=digest(predictions.tobytes()),cut=64,carry_errors=int((np.rint(carry)!=target).sum()),
       reset_errors=int((np.rint(erase)!=target).sum()),off_errors=int((np.rint(gateoff)!=target).sum()),
       forward_seconds=elapsed,seconds=time.monotonic()-start)
if __name__=='__main__':
    src,official,size,patch,head=sys.argv[1:]
    print(json.dumps(run(Path(src),Path(official),size,Path(patch),Path(head)),sort_keys=True,indent=1))
