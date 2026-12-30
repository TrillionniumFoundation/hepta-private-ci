"""Replay the same unlabeled paired inputs on a NumPy-only host."""
import os,sys,time,json,io,wave,zipfile
from pathlib import Path
from hashlib import sha256
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent))
import core_small as cs
from core_small import check,np,digest
import phase_packets as im
import phone_guards as g
import sem_heads as heads
from phone_data import ZIP
from sem_frozen import file_sha
PIN='5b4141f0afbad91edebe8549f8fcffe087ea10ca49f1dbef5c9a5cd8815ce37b'
ORDER='ece86c9659576e08ade8212c47e38cf6ffdc1c93dae6ce12499337ee3380aaee'
FULL='b1523605c6fd318c2e48c6553c870f6c6e0ea02aa468ede2289694a1bf7a32c2'
def inputs(archive):
    check(file_sha(archive)==ZIP,'archive')
    with zipfile.ZipFile(archive) as z:
        names=[s for s in z.namelist() if s.endswith('.wav')]
        def rank(s):return sha256(('hepta-desk-digit-1:'+Path(s).name).encode()).digest()
        groups={}
        for s in names:
            key=tuple(Path(s).name.split('_')[:2])
            groups.setdefault(key,[]).append(s)
        pick=sorted([s for g0 in groups.values() for s in sorted(g0,key=rank)[:2]],key=rank)
        check(len(pick)==120 and len(groups)==60 and len(set(pick))==120,'case set')
        audio=[]
        for s in pick:
            with wave.open(io.BytesIO(z.read(s))) as f:
                check(f.getsampwidth()==2 and f.getframerate()==8000 and f.getnchannels()==1,'format')
                audio.append(np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)/32768)
    return audio

def paired(image,speech):
    check(file_sha(image)==PIN,'image')
    raw=np.frombuffer(image.read_bytes(),offset=16,dtype='u1').reshape(10000,784)
    old=set(sorted(range(10000),key=lambda i:sha256(('hepta-fashion-subset-v1:2951:official_test:'+str(i)).encode()).digest())[:256])
    ids=np.array([i for i in range(10000) if i not in old],dtype='<i8')
    check(digest(ids.tobytes())==ORDER,'reserve')
    take=sorted(ids,key=lambda i:sha256(('hepta-tuple-a:'+str(i)).encode()).digest())[:120]
    images=raw[take].astype(float)/255.
    Y=np.full((120,64),int(im.O*im.Q),dtype='<i8')
    for t in range(28):
        v=images[:,28*t:28*(t+1)]@im.W[t].T
        drive=np.rint((im.O+im.G*v)*im.Q).astype('<i8')
        Y=(63*Y+drive)//64
    rec=im.legacy(im.words(Y))
    z=g.f.quantize(heads.contrast(rec)@im.A.T)/g.f.Q
    return np.column_stack((z,g.ev.features(inputs(speech))/4.))
def check_one(z,file,size,want=''):
    t0=time.monotonic()
    m=cs.Slice(file,size)
    t1=time.monotonic()
    h=m.forward(z)
    scores=m.observe(h)
    choices=cs.decisions(scores)
    t2=time.monotonic()
    with io.BytesIO() as buf:
        np.savez(buf,**choices)
        packed=digest(buf.getvalue())
    sig=cs.stamp(choices)
    check(np.array_equal(h,m.forward(z)),'repeat')
    held=[]
    for sl,part in ((slice(0,64),slice(10,20)),(slice(64,184),slice(0,10))):
        a=z.copy();a[:,sl]=np.roll(z[:,sl],1,axis=0)
        other=m.observe(m.forward(a))
        held.append(sum(int(np.sum(scores[k][:,part].view('u4')!=other[k][:,part].view('u4'))) for k in scores))
    return dict(size=size,width=m.width,model=m.base,child=m.parent,choices=packed,flat=sig,
        slice_arrays=m.bytes,load=t1-t0,first=t2-t1,scalar_votes=8*len(z),stable=True,
        field_error=float(abs(h[:,:184]-z).max()),bit_changes=held,
        equal_npz=packed==FULL,verified=bool((sig==want if want else packed==FULL) and not any(held)))
def run(image,speech,files,want):
    start=time.monotonic()
    z=paired(image,speech)
    elapsed=time.monotonic()-start
    rs=[check_one(z,Path(f),size,want) for size,f in zip(cs.SIZES,files,strict=True)]
    return dict(script=file_sha(Path(__file__)),core=file_sha(Path(cs.__file__)),input_pin=PIN,
        sha_q20=digest(np.rint(z*2**20).astype('<i8').tobytes()),numpy=np.__version__,
        preproc_seconds=elapsed,results=rs,passes=all(q['verified'] for q in rs),gpu=False)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[4:],sys.argv[3]),sort_keys=True,indent=1))
