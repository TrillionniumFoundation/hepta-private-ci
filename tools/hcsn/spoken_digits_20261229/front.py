"""Fixed front end, input locks, and simple geometric controls for digit classification."""
import hashlib, io, json, math, wave
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
DOC=HERE.parents[2]/'research/hcsn_spoken_digits_20261229'
NAMES=('george','jackson','lucas','nicolas','theo','yweweler')
T=32
Q=1<<20


def need(value,label):
    if not value:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path,data):
    with path.open('xb') as f:
        f.write((json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())


def index():
    doc=json.loads((DOC/'INDEX.json').read_bytes())
    need(doc['ref']=='26eb9aaf76e81b692f806f9140c2d2777410d7a1','source')
    items=[]
    j=0
    for speaker,name in enumerate(NAMES):
        for digit in range(10):
            for k in range(12 if speaker<4 else 6):
                path,n,h=doc['rows'][j]
                j+=1
                need(path.startswith(str(digit)+'_'+name+'_') and Path(path).name==path,'index')
                kind='cross' if speaker>=4 else ('support' if k<6 else 'same')
                items.append((path,n,h,speaker,digit,kind))
    need(j==len(doc['rows'])==600 and len({r[2] for r in items})==600,'duplicate or omitted file')
    return items


def basis(length,k):
    b=np.cos(np.pi/length*np.arange(k)[:,None]*(np.arange(length)+.5))*np.sqrt(2/length)
    b[0]/=np.sqrt(2)
    return b


def front(data):
    with wave.open(io.BytesIO(data),'rb') as f:
        need((f.getnchannels(),f.getframerate(),f.getsampwidth())==(1,8000,2),'PCM')
        a=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)
    need(len(a)>=200 and np.ptp(a)>0,'empty')
    y=a-a.mean()
    u=np.lib.stride_tricks.sliding_window_view(y,200)[::80]
    power=np.mean(u*u,axis=1)
    active=np.nonzero(power>=power.max()*.008)[0]
    z=y-.97*np.r_[0.,y[:-1]]
    frames=np.lib.stride_tricks.sliding_window_view(z,200)[::80]
    frames=frames[max(0,active[0]-2):active[-1]+3]
    f=np.fft.rfftfreq(256,1/8000)
    edges=700*np.expm1(np.linspace(np.log1p(60/700),np.log1p(3900/700),34))
    filters=np.stack([np.maximum(0,np.minimum((f-a)/(b-a),(c-f)/(c-b)))
                      for a,b,c in zip(edges,edges[1:],edges[2:])])
    spec=abs(np.fft.rfft(frames*np.hanning(200),256))**2
    mel=spec@(filters/filters.sum(axis=1,keepdims=True)).T
    cep=np.log(np.maximum(mel,mel.max()*1.e-8))@basis(32,16).T
    cep[:,0]-=cep[:,0].mean()
    cep[:,1:]-=.8*cep[:,1:].mean(axis=0)
    axis=np.linspace(0,len(cep)-1,T)
    r=np.column_stack([np.interp(axis,np.arange(len(c)),c) for c in cep.T])
    r/=np.sqrt((r*r).mean(0)+1.)
    return np.tanh(.7*r).astype('<f4')


def prepare(source,run):
    run.mkdir()
    rows=index()
    arrays=[]
    for file,n,h,*_ in rows:
        data=(source/'recordings'/file).read_bytes()
        need(len(data)==n and hashlib.sha1(f'blob {n}'.encode()+bytes(1)+data).hexdigest()==h,'input')
        arrays.append(front(data))
    x=np.stack(arrays)
    need(x.shape==(600,32,16) and np.isfinite(x).all(),'frames')
    np.save(run/'front.npy',x,allow_pickle=False)
    save(run/'INPUT.json',dict(count=len(rows),source_bytes=sum(r[1] for r in rows),
        index=digest((DOC/'INDEX.json').read_bytes()),features=digest(x.data),front=digest(Path(__file__).read_bytes())))


def load(run):
    x=np.load(run/'front.npy',allow_pickle=False)
    lock=json.loads((run/'INPUT.json').read_bytes())
    need(lock['features']==digest(x.data) and lock['index']==digest((DOC/'INDEX.json').read_bytes())
         and lock['front']==digest(Path(__file__).read_bytes()),'front drift')
    return x


def project(pair):
    need(pair.shape==(600,T,32) and np.isfinite(pair).all(),'state shape')
    bands=[]
    for v in np.split(pair.astype(float),2,axis=-1):
        y=(basis(T,8)@v).reshape(len(v),128)
        norm=np.linalg.norm(y,axis=1,keepdims=True)
        need(norm.min()>0,'silent projection')
        bands.append(y/norm)
    encoded=np.concatenate(bands,axis=1)
    return np.rint(Q*encoded).astype('<i8')+Q


def smoothing(x):
    a=[]
    for dt in [.91,.135]:
        decay=math.exp(-.75*dt)
        h=np.zeros_like(x[:,0],dtype=float)
        z=[]
        for frame in x.transpose(1,0,2):
            h=h*decay+(1-decay)*frame
            z.append(h)
        a.append(np.stack(z,axis=1))
    return np.concatenate(a,axis=-1)


def neighbours(x,support,queries,labels):
    a=x[support].astype(float)
    order=np.argsort(labels[support],kind='stable')
    a=a[order]
    y=labels[support][order]
    plain=[]; dtw=[]
    for i in queries:
        b=x[i].astype(float)
        loss=np.maximum((a*a).sum(-1)[:,:,None]+(b*b).sum(-1)[None,None,:]-2*a@b.T,0.)
        direct=loss.trace(axis1=1,axis2=2)
        acc=np.full((T+1,T+1,len(a)),np.inf)
        acc[0,0]=0.
        for j in range(T):
            for k in range(T):
                acc[j+1,k+1]=loss[:,j,k]+np.minimum(acc[j,k],np.minimum(acc[j+1,k],acc[j,k+1]))
        plain.append(int(y[direct.argmin()]))
        dtw.append(int(y[acc[-1,-1].argmin()]))
    return dict(nearest=plain,dtw=dtw)
