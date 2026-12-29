"""Three motion innovations then three unobserved steps through the speech stem."""
import ctypes, json, resource, subprocess, tempfile, time, zipfile
from hashlib import sha256
from pathlib import Path
import numpy as np
from ..spoken_digits_20261229 import edit
from ..spoken_digits_20261229.front import need,digest,save,Q,smoothing
from ..spoken_digits_20261229.native import Reader
from ..spoken_digits_20261229.edit import HERE,KERNEL,Edit,PINS,cache

ARCHIVE='411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb'
ANCHORS={"original":"d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66","0.1B":"a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca","0.5B":"e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4","1B":"460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878"}
OFFSET=np.array([(0,0),(-1,0),(0,-1),(1,0),(0,1),(-1,-1),(-1,1),(1,-1),(1,1),(-2,0),(2,0),(0,-2),(0,2)])
CLOCK=1-np.exp(-.75*3*np.array([.91,.135]))
M=34


def video(path):
    need(digest(path.read_bytes())==ARCHIVE,'subset')
    with zipfile.ZipFile(path) as f:
        info=json.loads(f.read('manifest.json'))
        def obtain(key,count):
            rec=info['splits'][key]
            raw=f.read(key+'.rgb8')
            need(len(raw)==count*24*3072 and digest(raw)==rec['files'][key+'.rgb8']['sha256'],'pixels')
            need(all(digest(raw[i*3072:(i+1)*3072])==v['decoded_rgb8_sha256']
                     for i,v in enumerate(rec['records'])),'frame')
            return np.frombuffer(raw,'u1').reshape(count,24,32,32,3).astype('<f4')/255
        need(info['splits']['test']['captures']==['camel','goat'],'held captures')
        te=obtain('test',2)
        tr=obtain('train',4)
    ctx=np.stack([v[i:i+4] for v in te for i in range(17)])
    base=np.stack([v[i+4:i+8] for v in tr for i in range(17)]).mean(0,dtype=float).astype('<f4')
    return ctx,base


def evidence(ctx):
    u=ctx.astype(float)
    ahead=u[:,1:]
    pad=np.pad(u[:,:-1],((0,0),(0,0),(2,2),(2,2),(0,0)),mode='edge')
    values=[]
    for dy,dx in OFFSET:
        diff=ahead-pad[:,:,2+dy:34+dy,2+dx:34+dx]
        values.append((diff*diff).reshape(len(u),3,8,4,8,4,3).mean((3,5,6)))
    err=np.stack(values,axis=-1)
    a=np.zeros((len(u),6,8,8,16),dtype='<f4')
    z=err[...,0:1]
    a[:,:3,:,:,:13]=np.tanh(3*(z-err)/(.003+z+err))
    return np.ascontiguousarray(a.transpose(0,2,3,1,4).reshape(-1,6,16))


def clock_read(z):
    fast,slow=np.split(z.astype(float),2,axis=-1)
    return np.clip(.5*(fast[:,2:,:13]/CLOCK[0]+slow[:,2:,:13]/CLOCK[1]),-1,1)


def run_model(so,weights,label,x):
    start=time.monotonic()
    size='0.1B' if label=='original' else label
    n,layers,pin=PINS[size]
    m=cache(weights,size,ctypes.CDLL(str(so)))
    win=Edit(m)
    if label!='original':
        m.tensor=win.get
    result=[]
    trace=[]
    for i in range(0,len(x),544):
        win.count=0
        win.hash=sha256()
        a=x[i:i+544]
        h,heads,state=m.forward(np.concatenate([a,np.sqrt(1.-a*a)],axis=-1))
        actual=win.hash.hexdigest() if label!='original' else pin
        need(m.last_digest==pin and len(m.used)==len(m.checked)==8*layers+16,'restore')
        need(actual==ANCHORS[label] and len(heads)==7,'weights')
        y=h@win.probe.T
        need(np.isfinite(y).all(),'finite')
        result.append(clock_read(y))
        trace.append(dict(state=digest(state.data),projected=digest(y.data),
                          outputs={k:digest(t.data) for k,t in heads.items()}))
        del h,heads,state
    return np.concatenate(result),dict(seconds=time.monotonic()-start,tensors=len(m.used),
        actual=actual,parent=pin,trace=trace,readout=digest(win.probe.data),parameters=m.counts['parameter_scalars'],
        peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def interpolate(a,y,x):
    batch,height,width,_=a.shape
    y=np.clip(y,0,height-1)
    x=np.clip(x,0,width-1)
    i,j=y.astype(int),x.astype(int)
    u,v=np.minimum(i+1,height-1),np.minimum(j+1,width-1)
    fy,fx=(y-i)[...,None],(x-j)[...,None]
    k=np.arange(batch)[:,None,None]
    return (1-fy)*((1-fx)*a[k,i,j]+fx*a[k,i,v])+fy*((1-fx)*a[k,u,j]+fx*a[k,u,v])


def field(states,reader):
    need(states.shape==(M*64,4,13) and abs(states).max()<=1,'state')
    X=np.full((M*64*4,256),Q,dtype='<i8')
    X[:,:13]+=np.rint(states.reshape(-1,13)*Q).astype('<i8')
    table=Q*(1+np.eye(13,256,dtype='<i8'))
    d=np.stack([reader.distances(x,table) for x in X])
    logits=-2*d.astype(float)/(Q*Q)-1.5*(OFFSET*OFFSET).sum(-1)
    z=np.exp(logits-logits.max(1,keepdims=True))
    motion=(z/z.sum(axis=1,keepdims=True))@OFFSET
    return motion.reshape(M,8,8,4,2).transpose(0,3,1,2,4)


def rollout(last,flow):
    frame=last.astype(float)
    y,x=np.indices((32,32)).astype(float)
    frames=[]
    for horizon in range(4):
        delta=interpolate(flow[:,horizon],(y-1.5)/4,(x-1.5)/4)
        frame=interpolate(frame,y+delta[...,0],x+delta[...,1])
        frames.append(frame.astype('<f4'))
    return np.stack(frames,axis=1)


def issue(path,weights,folder):
    start=time.monotonic()
    folder.mkdir()
    ctx,base=video(path)
    x=evidence(ctx)
    obs=ctx[:,-1]
    need(x.shape==(2176,6,16),'geometry')
    catalog={}
    def emit(k,value):
        a=np.ascontiguousarray(value,dtype='<f4')
        need(a.shape==(M,4,32,32,3) and a.min()>=0 and a.max()<=1,'RGB')
        file=folder/(k+'.npy')
        need(not file.exists(),'already issued')
        np.save(file,a,allow_pickle=False)
        need(np.array_equal(np.load(file,allow_pickle=False),a),'readback')
        catalog[k]=digest(a.data)

    emit('persist',np.repeat(obs[:,None],4,axis=1))
    emit('mean',np.broadcast_to(base,(M,*base.shape)))
    source=HERE/'roll.cpp'
    need(digest(source.read_bytes())==KERNEL,'source')
    reports={}
    with tempfile.TemporaryDirectory() as td:
        reader=Reader(td)
        so=Path(td)/'roll.so'
        subprocess.run(['g++','-O3','-shared','-fPIC',str(source),'-o',str(so)],check=True)
        rules=dict(last=x[:,2:3,:13]*(.65**np.arange(4))[:,None],smooth=clock_read(smoothing(x)),
                   zero=np.zeros((M*64,4,13)))
        for k in [*rules,*ANCHORS]:
            if k in rules:
                z=rules[k]
            else:
                z,reports[k]=run_model(so,weights,k,x)
            flow=field(z,reader)
            emit(k,rollout(obs,flow))
            if k in PINS:
                emit(k+'_swap',rollout(obs,np.roll(flow,1,axis=0)))
            print(k,reader.n,flush=True)
    need(catalog['persist']==catalog['zero'] and reader.n==792064,'controls')
    save(folder/'ISSUED.json',dict(archive=ARCHIVE,features=digest(x.data),context=digest(ctx.data),
         reports=reports,catalog=catalog,hia=reader.info,readouts=reader.n,seconds=time.monotonic()-start,
         stem_code=digest(Path(edit.__file__).read_bytes()),issuer=digest(Path(__file__).read_bytes())))


if __name__=='__main__':
    import sys
    issue(*map(Path,sys.argv[1:]))
