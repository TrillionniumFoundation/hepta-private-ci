"""A terminal-only speech-field experiment. No recording or fitted parameter is needed for construction."""
from pathlib import Path
from hashlib import sha1,sha256
import ctypes as C,json,sys,wave,io,os,time
import numpy as np
from ..analytic_q42_20261229.evaluate import build
from ..byte_memory_20261229.read import need
from ..standalone_20261228.hcsn import dct_modes

HERE=Path(__file__).resolve().parent
DOC=HERE.parents[2]/'research/hcsn_speech_field_20261229'
PLAN="dd9fcbfacc162067544a5a1a7642837e9e29a453961207041455af1de042345b"
PIN="37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d"
SPEAKERS=('george','jackson','lucas','nicolas','theo','yweweler')
Q=1<<30
Z=2*Q
BAD=Z*Z

def digest(data):return sha256(data).hexdigest()
def record(file,body):
    with file.open('x') as f:
        f.write(json.dumps(body,indent=2,sort_keys=True,allow_nan=False)+'\n')

def persist(path,value):
    buf=value.tobytes()
    if not path.exists():
        with path.open('xb') as out:
            need(out.write(buf)==len(buf),'short write')
            out.flush()
            os.fsync(out.fileno())
    b=path.read_bytes()
    need(b==buf,'readback')
    return np.frombuffer(b,dtype=value.dtype).reshape(value.shape)

def projections():
    ids=np.arange(65,193)
    table=np.floor((1<<24)*dct_modes(4096,ids)+.5).astype('<i4')
    op=np.array([[255./256,1./256],[0.,31./32]])
    F=table.astype(float).reshape(64,2,64,64)/(1<<32)
    power=np.eye(2)
    for j in reversed(range(64)):
        F[:,:,j]=power@F[:,:,j]
        power=power@op
    return table,F.reshape(128,4096)

def create(path):
    need(digest((DOC/'PLAN.md').read_bytes())==PLAN,'plan')
    path.mkdir(exist_ok=False)
    table,F=projections()
    encoder=persist(path/'analysis.i32',table)
    gram=F@F.T
    readout=np.linalg.solve(gram,F).T
    decoder=persist(path/'synthesis.f32',np.ascontiguousarray(readout,dtype='<f4'))
    err=float(abs(F@decoder-np.eye(128)).max())
    need(err<1.e-6,'dual')
    info=dict(plan=PLAN,encode=digest(encoder.data),decode=digest(decoder.data),
              q24_peak=int(abs(table).max()),condition=float(np.linalg.cond(F)),right_inverse_max=err,
              parameters=table.size+decoder.size,weight_bytes=table.nbytes+decoder.nbytes)
    record(path/'WEIGHTS.json',info)
    return info

def names(source):
    raw=(source/'FSDD_RECORDING_PINS.json').read_bytes()
    need(digest(raw)==PIN,'pin')
    pins={n:(size,h) for n,size,h in json.loads(raw)['records']}
    need(len(pins)==3000,'inventory')
    def rank(s):
        return sorted((n for n in pins if n.split('_')[1]==s),
            key=lambda n:(digest(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode()),n))
    names=rank(SPEAKERS[-1])[:64]+[n for s in SPEAKERS for n in rank(s)[64:80]]
    need(len(names)==len(set(names))==160,'split')
    return [(n,*pins[n]) for n in names]

def inputs(source,wavs):
    pcm=np.zeros((160,4096),dtype='<i2')
    sizes=[]
    for i,(name,n,oid) in enumerate(names(source)):
        buf=(wavs/name).read_bytes()
        need(len(buf)==n and sha1(f'blob {n}'.encode()+bytes([0])+buf).hexdigest()==oid,'wave')
        with wave.open(io.BytesIO(buf),'rb') as f:
            need((f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype())==(1,2,8000,'NONE'),'format')
            length=min(f.getnframes(),4096)
            need(length>0,'empty')
            pcm[i,:length]=np.frombuffer(f.readframes(length),dtype='<i2')
            sizes.append(length)
    return pcm,np.array(sizes)

def native(folder):
    lib,receipt=build(HERE/'state.hepta',folder/'state.so')
    fn=lib.step
    fn.argtypes=(C.c_uint64,C.c_uint64)
    fn.restype=C.c_uint64
    return fn,receipt

def pack(x):
    need(np.max(abs(x))<Q,'range')
    return (x[:,::2]+Q)*Z+x[:,1::2]+Q

def unpack(t):
    need(t.min()>=0 and t.max()<BAD,'invalid frame')
    return np.stack([t//Z-Q,t%Z-Q],axis=-1).reshape(len(t),128)

def apply(pcm,table,fn):
    need(pcm.dtype==np.int16 and pcm.shape[1]==4096 and table.shape==(128,4096),'shape')
    state=np.zeros((len(pcm),128),dtype='<i8')
    prev=pack(state)
    peak=0
    sig=sha256()
    n=prev.size
    for j in range(64):
        s=slice(j*64,(j+1)*64)
        dots=pcm[:,s].astype('<i8')@table[:,s].astype('<i8').T
        drive=(dots+(1<<16))>>17
        arg=pack(drive)
        current=np.fromiter(map(fn,prev.flat,arg.flat),dtype='<i8',count=n).reshape(prev.shape)
        expect=drive.copy()
        expect[:,::2]+=(255*state[:,::2]+state[:,1::2]+128)//256
        expect[:,1::2]+=(31*state[:,1::2]+16)//32
        state=unpack(current)
        need(np.array_equal(state,expect),'integer recurrence')
        prev=current
        peak=max(peak,int(abs(state).max()))
        sig.update(current.data)
    # Starting the last event from zero is exactly its quantized input.
    return state,drive,dict(calls=n*64,peak=peak,transcript=sig.hexdigest())

def restore(folder):
    m=json.loads((folder/'WEIGHTS.json').read_bytes())
    need(m['plan']==PLAN,'weights')
    def value(path,k,t,shape):
        b=(folder/path).read_bytes()
        need(digest(b)==m[k],k)
        return np.frombuffer(b,dtype=t).reshape(shape)
    return value('analysis.i32','encode','<i4',(128,4096)),value('synthesis.f32','decode','<f4',(4096,128))

def issue(src,wavs,folder):
    t=time.monotonic()
    weights=create(folder)
    table,_=restore(folder)
    pcm,sizes=inputs(src,wavs)
    fn,receipt=native(folder)
    states,reset,meta=apply(pcm,table,fn)
    _,F=projections()
    reference=pcm.astype(float)@F.T/32768
    deviation=float(np.max(abs(states/Q-reference)))
    need(deviation<=64./Q,'event quantization')
    each={}
    for k,v in [('terminal',states),('reset',reset)]:
        a=persist(folder/(k+'.i32'),v.astype('<i4'))
        each[k]=digest(a.data)
    data=dict(weights=weights,analysis=digest((HERE/'model.py').read_bytes()),inputs=digest(pcm.data),
        lengths=digest(sizes.astype('<u4').tobytes()),hia=receipt,outputs=each,recurrence=meta,
        terminal_max=deviation,seconds=time.monotonic()-t)
    record(folder/'ISSUE.json',data)
    return data

if __name__=='__main__':
    print(json.dumps(issue(*map(Path,sys.argv[1:]))))
