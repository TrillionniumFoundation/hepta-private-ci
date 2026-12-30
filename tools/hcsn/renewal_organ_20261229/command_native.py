"""Public Speech Commands v2. Frozen tests, ordered validation bits, then sealed holdout."""
from pathlib import Path
import tarfile,json,sys,time,wave,io,re
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import phone_guards as g
import audio60_guard as ext
import phone_data as ds
from sem_frozen import file_sha,grade,lock_weights
from sem_heads import audio_features
import command_difference as drift
import native_difference as native
from command_difference import Difference,check
PIN='af14739ee7dc311471de98f5f9d2c9191b18aedfe957f4a6ff791c709868ff58'
SIZE=2428923189
WORDS='zero one two three four five six seven eight nine'.split()
TAGS=('validation','testing')
ADAPTED=tuple('bias%d'%n for n in range(1,5))
NAMES=('old',*ext.ARMS,*ADAPTED)
def sha(x):return sha256(x).hexdigest()
def sources():
    return dict(ext.sources(),bias=file_sha(Path(drift.__file__)),native=file_sha(Path(native.__file__)),command=file_sha(Path(__file__)))
def verify(path):
    check(path.stat().st_size==SIZE,'size')
    digest=sha256()
    with path.open('rb') as f:
        for packet in iter(lambda:f.read(1<<22),b''):digest.update(packet)
    check(digest.hexdigest()==PIN,'public source')
def clean(name):return name[2:] if name.startswith('./') else name
def speaker(n):return n.split('/')[1].split('_nohash_')[0]
def load_lists(path):
    verify(path)
    splits={}
    with tarfile.open(path,mode='r|gz',bufsize=1<<20) as z:
        for m in z:
            name=clean(m.name)
            if name not in ('validation_list.txt','testing_list.txt'):continue
            check(m.isfile() and 1<m.size<1000000,'list')
            tag=name.split('_')[0]
            check(tag not in splits,'one list')
            rows=z.extractfile(m).read().decode('ascii').splitlines()
            take=[n for n in rows if n.split('/')[0] in WORDS]
            check(len(set(take))==len(take) and len(take)>1000,'coverage')
            check(all(re.fullmatch('[a-z]+/[a-z0-9]+_nohash_[0-9]+[.]wav',n) for n in take),'member')
            splits[tag]=sorted(take,key=lambda n:sha256(('hepta-speech-command-v1:'+n).encode('ascii')).digest())
    check(set(splits)==set(TAGS),'splits')
    a,b=[set(map(speaker,splits[t])) for t in TAGS]
    check(not a&b,'speaker partition')
    return splits
def identity(splits):
    return {k:dict(records=len(v),groups=len(set(map(speaker,v))),
        order_sha256=sha(('\n'.join(v)+'\n').encode('ascii'))) for k,v in splits.items()}
def load_audio(path,splits):
    take=set(splits['validation']+splits['testing'])
    pcm={}
    with tarfile.open(path,mode='r|gz',bufsize=1<<20) as z:
        for m in z:
            n=clean(m.name)
            if n not in take:continue
            check(m.isfile() and n not in pcm and 44<m.size<66000,'record')
            with wave.open(io.BytesIO(z.extractfile(m).read()),'rb') as f:
                check(f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==16000,'format')
                raw=f.readframes(f.getnframes())
                check(122<=len(raw)==f.getnframes()*2,'audio')
                pcm[n]=raw
    check(set(pcm)==take,'all waveforms')
    return pcm
FILT=np.sinc(.45*np.arange(-30,31))*np.kaiser(61,8.6)
FILT/=FILT.sum()
def features(raw):
    seq=[np.convolve(np.frombuffer(b,dtype='<i2')/32768.,FILT,'same')[::2].clip(-1,1) for b in raw]
    x=g.ev.features(seq)
    X=g.f.quantize(np.column_stack((x/4.,np.ones(len(x)))))
    words,_=ds.sparse(ds.packet(seq))
    old=audio_features(words)[0].argmax(1)
    return X,old
def truth(names):return np.array([WORDS.index(n.split('/')[0]) for n in names],dtype='<i8')
def dispatch(lib,X,W):
    check(W.dtype==np.dtype('<i8') and W.shape==(10,121) and
          np.max(abs(W))<=2**31 and (X[:,-1]==2**24).all(),'bounds')
    q=np.stack([g.f.readout(lib,x,W) for x in X])
    check(np.array_equal(q[:,:10],X@W.T) and np.array_equal(q[:,10],q[:,:10].argmax(1)),'HIA')
    return q[:,:10]

class Joint:
    def __init__(self,bias,engine):
        self.body=native.NativeDifference(bias,engine)
        self.control=Difference(bias)
        self.calls=0
    def add(self,s,j):
        y=self.body.add(s,j)
        check(y==self.control.add(s,j) and self.body.snapshot()==self.control.snapshot(),'increment')
        self.calls+=1
        return y
    def solve(self):
        b,r=self.body.solve()
        v,k=self.control.solve()
        check(k==r and np.array_equal(b,v),'native minimum')
        return b,r
    def snapshot(self):return self.body.snapshot()

def learn(lib,X,origin,ask,out,engine):
    rules=Joint(origin[:,-1],engine)
    s0=X@origin.T
    current=origin.copy()
    children={}
    journal=[]
    protected=[]
    prev_rad=0
    for stage,ids in enumerate(np.array_split(np.arange(len(X)),4),1):
        logits=dispatch(lib,X[ids],current)
        order=np.argsort(-logits,axis=1,kind='stable')
        first,second=order[:,:2].T
        ok=ask(ids,first.copy())
        check(ok.shape==first.shape and ok.dtype==np.bool_,'response 1')
        eligible=np.flatnonzero(~ok)
        alternative=ask(ids[eligible],second[eligible].copy())
        check(alternative.shape==eligible.shape and alternative.dtype==np.bool_,'response 2')
        for i in np.flatnonzero(ok):
            check(rules.add(s0[ids[i]],int(first[i])),'verified current choice')
            protected.append((ids[i],first[i]))
        gaps=logits[np.arange(len(ids)),first]-logits[np.arange(len(ids)),second]
        admitted=0
        for i in sorted(eligible[alternative],key=lambda k:(int(gaps[k]),int(k))):
            if rules.add(s0[ids[i]],int(second[i])):
                protected.append((ids[i],second[i]))
                admitted+=1
        bias,radius=rules.solve()
        check(radius>=prev_rad,'nested')
        prev_rad=radius
        W=origin.copy()
        W[:,-1]=bias
        name='bias'+str(stage)
        w=lock_weights(out/(name+'.npz'),dict(W=W))['W']
        after=dispatch(lib,X[ids],w).argmax(1)
        check((after[ok]==first[ok]).all(),'current truths')
        p=np.array(protected,dtype=int)
        if len(p):check(np.array_equal(dispatch(lib,X[p[:,0]],w).argmax(1),p[:,1]),'prior truths')
        check(np.array_equal(dispatch(lib,X[ids],current),logits),'restore')
        journal.append(dict(version=name,first_bits=len(ids),second_bits=len(eligible),
            positives=int(ok.sum()),runner_positive=int(alternative.sum()),admitted=admitted,
            refused=int(alternative.sum())-admitted,retained=len(p),retained_losses=0,
            transitions=int((first!=after).sum()),l_infinity=radius,checkpoint=rules.snapshot(),
            bias=bias.tolist(),weights=sha(w.tobytes()),rollback=True,accumulated_additions=rules.calls))
        current=w;children[name]=w
    return children,journal

def capture(path,libpath,out,biaslib):
    start=time.monotonic()
    lib=g.runtime(libpath)
    split=load_lists(path)
    data=load_audio(path,split)
    ordered=split['validation']
    x,_=features([data[k] for k in ordered])
    known=truth(ordered)
    frozen={k:g.merge(*g.endpoints(),r) for k,r in ext.parameters().items()}
    parent=frozen['negative1']
    out.mkdir(mode=0o700)
    def query(ids,y):return y==known[ids]
    # Positive-only control. No added constraint can displace the original minimizer.
    base=dispatch(lib,x,parent)
    mask=query(np.arange(len(known)),base.argmax(1))
    system=Difference(parent[:,-1])
    for row in base[mask]:check(system.add(row,int(row.argmax())),'baseline')
    b,r=system.solve()
    check(r==0 and np.array_equal(b,parent[:,-1]),'unchanged')
    children,journal=learn(lib,x,parent,query,out,native.library(biaslib))
    # Freeze all versions before processing the official test waveforms.
    models=lock_weights(out/'matrices.npz',{**frozen,**children})
    x,old=features([data[k] for k in split['testing']])
    votes=dict(old=old)
    for k,w in models.items():votes[k]=dispatch(lib,x,w).argmax(1)
    bids={k:np.array([list(bytes.fromhex(sha(data[n]))) for n in split[k]],dtype='u1') for k in TAGS}
    check(set(votes)==set(NAMES),'variants')
    lock_weights(out/'votes.npz',{**votes,**bids})
    manifest=dict(archive=PIN,bias_engine=native.LIB,sources=sources(),library=g.LIB,split=identity(split),edits=journal,
        positive_control_bits=len(known),positive_control_constraints=system.n,positive_control_unchanged=True,
        model_file=file_sha(out/'matrices.npz'),votes=file_sha(out/'votes.npz'),
        holdout_native_calls=len(x)*len(models),gpu=False,seconds=time.monotonic()-start)
    with (out/'seal.json').open('x') as f:json.dump(manifest,f,sort_keys=True)
    return dict(pin=file_sha(out/'seal.json'),capture=manifest)
def compare(a,b,y,groups):
    good=a==y;old=b==y
    shift=np.bincount(groups,weights=good.astype(int)-old.astype(int))
    return dict(wins=int((good&~old).sum()),losses=int((~good&old).sum()),
        changes=int((a!=b).sum()),better=int((shift>0).sum()),tied=int((shift==0).sum()),
        worse=int((shift<0).sum()),worst=int(shift.min()))
def summarize(v,y,who):
    _,groups=np.unique(who,return_inverse=True)
    perf={k:grade(x,y) for k,x in v.items()}
    def beats(j,k):
        return all(perf[j][m]>perf[k][m] for m in ('correct','macro'))
    comparisons={}
    for j in ('negative1',*ADAPTED):
        comparisons[j]={k:compare(v[j],v[k],y,groups) for k in
               (('parent','spectrum','negative4') if j=='negative1' else ('negative1','bias1'))}
    fixed=all(beats('negative1',k) for k in ('parent','spectrum','negative4'))
    seq=['negative1',*ADAPTED]
    return dict(class_counts=np.bincount(y,minlength=10).tolist(),speakers=len(set(who)),
      scores=perf,comparison=comparisons,transfer=fixed,
      improved=beats('bias4','negative1') and beats('bias4','bias1'),
      monotone=all(perf[b][m]>=perf[a][m] for m in ('correct','macro') for a,b in zip(seq,seq[1:])),
      lossless=comparisons['bias4']['negative1']['losses']==0)
def evaluate(path,out,pin):
    check(file_sha(out/'seal.json')==pin,'pin')
    m=json.loads((out/'seal.json').read_bytes())
    check(m['sources']==sources() and file_sha(out/'matrices.npz')==m['model_file'] and
          m['votes']==file_sha(out/'votes.npz'),'locked')
    splits=load_lists(path)
    check(identity(splits)==m['split'],'lists')
    y=truth(splits['testing'])
    who=np.array(list(map(speaker,splits['testing'])))
    with np.load(out/'votes.npz',allow_pickle=False) as z:
        votes={k:z[k] for k in NAMES}
        keys={k:[row.tobytes() for row in z[k]] for k in TAGS}
    check(all(p.shape==y.shape and p.min()>=0 and p.max()<10 for p in votes.values()),'predictions')
    earlier=set(keys['validation'])
    seen=set()
    keep=[]
    for b in keys['testing']:
        keep.append(b not in earlier and b not in seen)
        seen.add(b)
    mask=np.array(keep)
    check(len(set(y[mask]))==10,'filtered coverage')
    all_rows=summarize(votes,y,who)
    clean=summarize({k:v[mask] for k,v in votes.items()},y[mask],who[mask])
    return dict(pin=pin,official=all_rows,unique=clean,validation_duplicate=len(keys['validation'])-len(earlier),
        within_test=len(y)-len(seen),shared_pcm=len(seen&earlier),excluded=int((~mask).sum()),
        passes=all(r[k] for r in (all_rows,clean) for k in ['transfer','improved','monotone','lossless']))
if __name__=='__main__':
    if sys.argv[1]=='capture':r=capture(*(Path(k).resolve() for k in sys.argv[2:]))
    elif sys.argv[1]=='grade':r=evaluate(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:raise ValueError('mode')
    print(json.dumps(r,sort_keys=True,allow_nan=False,indent=2))
