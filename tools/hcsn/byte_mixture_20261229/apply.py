"""Materialize the negative fast-minus-slow PRED correction and use it inside the seven-head forward pass."""
import ctypes,resource,json,time,os,tempfile,subprocess,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from .issue import need,load,lock,fingerprint,dump
from ..learn_sizes_20261229.sizes import cache,PINS,HERE
from ..standalone_20261228.hcsn import dct_modes

LANES=6
PATCH=('heads.PRED.weight','heads.PRED.bias')

def prepare(model,path):
    n=model.width
    L=np.sqrt(n)/8
    U=model.tensor('input_projection.weight')[:,4:8].astype(float)
    D=dct_modes(n,range(32,40))
    G=np.vstack([U.T/L,D])
    gram=float(np.max(abs(G@G.T-np.eye(12))))
    need(gram<1.e-6,'planes')
    credit=(8*U.T/(L*L)).astype('<f4')
    old=(8*U.T/(L*L)+(D[:4]+D[4:])/(8*L)).astype('<f4')
    new=(8*U.T/(L*L)-(D[:4]-D[4:])/(16*L)).astype('<f4')
    b=np.zeros(4,dtype='<f4')
    buf=new.tobytes()+b.tobytes()
    if not path.exists():
        with path.open('xb') as out:
            need(out.write(buf)==len(buf),'short')
            out.flush()
            os.fsync(out.fileno())
    disk=path.read_bytes()
    need(buf==disk,'row mismatch')
    arr=np.frombuffer(disk,dtype='<f4')
    actual={PATCH[0]:arr[:-4].reshape(4,n),PATCH[1]:arr[-4:]}
    edits={k:int((model.tensor(k).view('<u4')!=v.view('<u4')).sum()) for k,v in actual.items()}
    need(edits[PATCH[0]]>=4*n-16,'empty edit')
    wrapped=model.tensor
    stream=[None]
    def read(name):
        old=wrapped(name)
        value=actual.get(name,old)
        if stream[0] is not None:stream[0].update(value.data)
        return value
    model.tensor=read
    return stream,actual,credit,old,dict(width=n,gram=gram,edits=edits,patch=fingerprint(disk),bytes=len(buf))

def run(weights,root,size):
    started=time.monotonic()
    lock()
    x,_=load(root)
    need(x.shape==(60,384,32) and x.dtype==np.float32,'frames')
    folder=root/size
    folder.mkdir(exist_ok=True)
    n,layers,pin=PINS[size]
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'roll.so'
        source=HERE/'roll.cpp'
        need(fingerprint(source.read_bytes())=='f25dd0861f179d2dc29b80d78bf3651b8234a11da4ad96eaf30e4e1e87484e15','kernel')
        subprocess.run(['g++','-O3','-fPIC','-shared',str(source),'-o',str(path)],check=True)
        model=cache(weights,size,ctypes.CDLL(str(path)))
        need(model.expected==pin and model.layers==layers and model.width==n,'model')
        stream,params,credit,old,meta=prepare(model,folder/'prediction.f32')
        altered=None
        parts=[]
        for start in range(0,len(x),LANES):
            file=folder/f'block_{start}.npy'
            report=file.with_suffix('.json')
            if report.exists():
                r=json.loads(report.read_bytes())
                need(r['output']==fingerprint(file.read_bytes()) and r['patch']==meta['patch']
                     and r['source']==pin and r['start']==start and r['inputs']==fingerprint(x[start:start+LANES].tobytes()),'resume')
            else:
                t=time.monotonic()
                stream[0]=sha256()
                a=x[start:start+LANES]
                hidden,heads,state=model.forward(a)
                need(len(model.used)==len(model.checked)==8*layers+16 and model.last_digest==pin,'full stream')
                need(state.shape==(layers,2,LANES,n) and len(heads)==7,'outputs')
                digest=stream[0].hexdigest()
                need(digest!=pin,'no edit')
                pred=heads['PRED']
                cut=hidden@credit.T
                positive=hidden@old.T
                full=np.stack([cut,positive,pred],axis=0)
                errors=[]
                for result,weight in [(cut,credit),(positive,old),(pred,params[PATCH[0]])]:
                    # f64 contraction with a different reduction order
                    cross=np.einsum('btd,kd->btk',hidden,weight,dtype=float,optimize=False)
                    errors.append(float(np.max(abs(cross-result))))
                need(max(errors)<5.e-5 and np.isfinite(full).all(),'arithmetic')
                np.save(file,full,allow_pickle=False)
                r=dict(start=start,inputs=fingerprint(a.tobytes()),source=pin,edited=digest,patch=meta['patch'],
                       output=fingerprint(file.read_bytes()),state=fingerprint(state.data),
                       untouched={k:fingerprint(v.data) for k,v in heads.items() if k!='PRED'},
                       dot_max=errors,tensors=len(model.used),parameters=model.counts['parameter_scalars'],
                       seconds=time.monotonic()-t)
                dump(report,r)
                del hidden,heads,state
            need(altered in (None,r['edited']),'patch drift')
            altered=r['edited']
            parts.append(r)
            print(size,start,round(r['seconds'],2),r['dot_max'],resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    evidence=folder/'RUN.json'
    if not evidence.exists():
        dump(evidence,dict(**meta,size=size,blocks=parts,seconds=time.monotonic()-started,
            maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
