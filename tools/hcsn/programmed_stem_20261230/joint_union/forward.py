"""Sequential replay with both editable matrices read from disk and both answer pages cleared."""
from pathlib import Path
import sys,types,json,time
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_join'),str(D.parent/'joint_emit')]
from network import remodel,CLOCK,K,np,check,dense
from arithmetic import tensor
PIN={'versions':[json.loads((D/'MERGE.json').read_bytes())['versions']['both']]}
def install(p,x):
    if p.exists():check(p.read_bytes()==x,'existing')
    else:
        with p.open('xb') as f:f.write(x)

def check_child(folder,out,tag,active):
    obj,hashes=remodel(folder)
    m,b,q,inv,c=obj
    check(active==0,'merged index')
    pin=PIN['versions'][active]
    check(tag in (34,37),'tag')
    files={'blocks.34.out.weight':(folder/'34.f32',CLOCK),'blocks.37.out.weight':(out/'both.f32',pin)}
    seen={}
    digests={}
    check(len(hashes)==6 and files.keys()<=hashes.keys(),'overlay manifest')
    b[34].fill(0);b[37].fill(0)
    def stream(weights,prod):
        for name,shape,i,series in K.tensors(weights,prod):
            if name in files:
                file,identity=files[name]
                a=np.fromfile(file,'<f4').reshape(shape)
                check(K.sha(a)==identity['matrix'],name)
            else:
                a=tensor(series,shape)
                if name in hashes:check(K.sha(a)==hashes[name],name)
            digests[name]=K.sha(a)
            seen[name]=a.size
            yield name,shape,i,(a,)
    source=types.SimpleNamespace(tensors=stream,Portable=K.Portable)
    forward=types.FunctionType(dense.__code__,dict(dense.__globals__,K=source))
    rows=np.arange(64*20)
    group=rows//20
    sample=128*rows+(53*group+31*(rows%20)+97)%128
    add=(group!=34)&(group!=37)&(rows%2==int(tag==37))
    ids=np.r_[tag*2560+np.arange(2560),sample[add]].astype('<i8')
    check(len(ids)==len(np.unique(ids))==3180,'sample')
    start=time.monotonic()
    y=forward(obj,None,ids)
    seconds=time.monotonic()-start
    check(len(seen)==320 and sum(seen.values())==996692508,'tensor count')
    install(out/('TENSORS'+str(active)+'.json'),(json.dumps(digests,sort_keys=True,indent=1)+'\n').encode())
    field=(y[:2560]>0).astype('u1')
    expect=CLOCK if tag==34 else pin
    check(K.sha(field)==expect['page'],'complete recovered page')
    ok=ids<38*2560
    control=ok & (ids//2560!=tag)
    errors=int(((y[control]>0)!=b.reshape(-1,28)[ids[control]]).sum())
    lo=float(abs(y[ok]).min())
    hi=float(abs(y[~ok]).max())
    check(lo>.9 and hi<.01 and errors==0,'controls')
    r=dict(tag=tag,active=active,seconds=seconds,tensors=len(seen),scalars=sum(seen.values()),control_errors=errors,
           ids=K.sha(ids),read=K.sha(field),matrix=expect['matrix'],scores=K.sha(y),valid=int(ok.sum()),invalid=int((~ok).sum()),minimum=lo,peak=hi)
    dest=out/(str(active)+'_'+str(tag))
    install(dest.with_suffix('.dense'),field.tobytes())
    if not dest.with_suffix('.json').exists():
        install(dest.with_suffix('.json'),(json.dumps(r,indent=1,sort_keys=True)+'\n').encode())
    print(json.dumps(r),flush=True)
if __name__=='__main__':check_child(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))
