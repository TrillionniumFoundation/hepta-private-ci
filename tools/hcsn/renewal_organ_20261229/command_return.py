"""Rebuild the two earlier digit corpora. No per-record material is published."""
from pathlib import Path
import io,sys,json,wave,zipfile,time
from collections import defaultdict
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import command_native as c
import audio60_transfer as a
from command_native import file_sha,grade,lock_weights,check,ds,g
FSDD={"A":"1bfa15b9e827ad871ba5373930e3b92c45bdce005b01b6598ac632e3ea3e16bc","B":"1e39f880091e81b56ad26955a7cb57b1c096fdacba8283a7819a37dd8b997061","test":"92b8291c9adfe560a26ce187997839d37c813acaf847a8252d2b6f01f53ce0c9","train":"bb77bf4838f7700ecba876db924fd7ddbe7d86e5a6f4e4575aefb6965a37b641","validation":"364590fd8db7618ec393ce2993f3bc745933fff226aa9541c1f79d515a67de31"}
APIN='884a3306f227e91186a91fe7d3d6e6da0aaa5d0bab18f9c15b2f2cc75e9844a6'
AVOTES='844b3eec299673662aa4c74d9a08cfc7e5ebea431c75d8938669cd68ec84ab69'
NAMES=('negative1',*c.ADAPTED)
def build_index(path):
    from sem_frozen import SUBSETS
    check(file_sha(path)==SUBSETS['speech'],'subset')
    with zipfile.ZipFile(path) as z:
        s=json.loads(z.read('manifest.json'))['splits']
    return {k:[r['source_sha256'] for r in d['records']] for k,d in s.items()}
def rebuild(root,index):
    p=root/'fsdd_public_pinned.zip'
    check(file_sha(p)==ds.ZIP,'FSDD archive')
    corpus={}
    rev={}
    with zipfile.ZipFile(p) as z:
        for file in z.namelist():
            if not file.endswith('.wav'):continue
            name=Path(file).name
            d,s,j=name.split('_')
            raw=z.read(file)
            with wave.open(io.BytesIO(raw),'rb') as f:
                check(f.getnchannels()==1 and f.getframerate()==8000 and f.getsampwidth()==2,'PCM')
                pcm=f.readframes(f.getnframes())
            h=c.sha(raw)
            rev[h]=name
            corpus[name]=(int(d),s,pcm,h)
    check(len(corpus)==len(rev)==len({c.sha(d[2]) for d in corpus.values()})==3000,'unique files')
    parts={k:[rev[h] for h in v] for k,v in index.items()}
    known=set(sum(parts.values(),[]))
    check(len(known)==384,'development')
    groups=defaultdict(list)
    def rank(k):return c.sha(('hepta-phone-reserve-v1:'+k).encode('ascii'))
    for n,v in corpus.items():
        if n not in known:groups[v[:2]].append(n)
    for i,k in enumerate(('A','B')):
        parts[k]=sorted([n for v in groups.values() for n in sorted(v,key=rank)[i::2]],key=rank)
    check({k:c.sha(''.join(map(rank,v)).encode()) for k,v in parts.items()}==FSDD,'split order')
    return corpus,parts

def models(sealed,pin):
    check(file_sha(sealed/'seal.json')==pin,'GSC seal')
    m=json.loads((sealed/'seal.json').read_bytes())
    check(file_sha(sealed/'matrices.npz')==m['model_file'],'models')
    with np.load(sealed/'matrices.npz',allow_pickle=False) as p:
        ws={k:p[k] for k in NAMES}
    ref=g.merge(*g.endpoints(),c.ext.parameters()['negative1'])
    check(np.array_equal(ref,ws['negative1']),'same parent')
    for k,d in zip(c.ADAPTED,m['edits'],strict=True):
        check(k==d['version'] and ws[k][:,:-1].tobytes()==ref[:,:-1].tobytes()
              and ws[k][:,-1].tolist()==d['bias'] and c.sha(ws[k].tobytes())==d['weights'],'bias only')
    return ws

def capture(root,order_path,sealed,pin,earlier,libpath,out):
    start=time.monotonic()
    lib=g.runtime(libpath)
    weights=models(sealed,pin)
    check(file_sha(earlier/'votes.npz')==AVOTES and file_sha(earlier/'seal.json')==APIN,'AudioMNIST seal')
    def vote(seq):
        raw=g.ev.features(seq)
        x=g.f.quantize(np.column_stack((raw/4.,np.ones(len(raw)))))
        return {k:c.dispatch(lib,x,v).argmax(1) for k,v in weights.items()}
    out.mkdir(mode=0o700)
    bins=[]
    pins=json.loads(a.PINS.read_bytes())
    with zipfile.ZipFile(root/('audio60_'+a.COMMIT+'.zip')) as z:
        for sp,h in sorted(pins.items()):
            signals=a.read_group(z,sp,h)
            bins.append(vote(signals))
    votes={'audio_'+k:np.concatenate([v[k] for v in bins]) for k in NAMES}
    with np.load(earlier/'votes.npz',allow_pickle=False) as z:
        check(np.array_equal(votes['audio_negative1'],z['negative1']),'exact parent')
    corpus,parts=rebuild(root,json.loads(order_path.read_bytes()))
    for t,ids in parts.items():
        for k,q in vote(ds.signals(corpus,ids)).items():votes[t+'_'+k]=q
    check(sum(map(len,votes.values()))==165000,'coverage')
    lock_weights(out/'votes.npz',votes)
    manifest=dict(script=file_sha(Path(__file__)),sources=c.sources(),model_pin=pin,prior_votes=AVOTES,
        fsdd_order=FSDD,prior_equal=30000,native_calls=165000,library=g.LIB,
        votes=file_sha(out/'votes.npz'),seconds=time.monotonic()-start,gpu=False)
    with (out/'seal.json').open('x') as f:json.dump(manifest,f,sort_keys=True,allow_nan=False)
    return dict(pin=file_sha(out/'seal.json'),capture=manifest)
def score(y,who,v):
    check(all(a.shape==y.shape and min(a)>=0 and max(a)<10 for a in v.values()),'votes')
    perf={k:{n:q for n,q in grade(a,y).items() if n in ('correct','total','macro')} for k,a in v.items()}
    def beats(j,k):return all(perf[j][m]>perf[k][m] for m in ('correct','macro'))
    def compare(j,k):
        good=v[j]==y
        old=v[k]==y
        gain=np.bincount(who,weights=good&~old)
        loss=np.bincount(who,weights=old&~good)
        check((np.bincount(who)>0).all(),'groups')
        net=gain-2*loss-5
        return dict(wins=int(gain.sum()),losses=int(loss.sum()),better=int((gain>loss).sum()),
            tied=int((gain==loss).sum()),worse=int((gain<loss).sum()),net=int(net.sum()),
            profitable=int((net>0).sum()),worst=int(net.min()),best=int(net.max()))
    changes={k:compare(k,'negative1') for k in c.ADAPTED}
    last=changes['bias4']
    return dict(scores=perf,groups=len(set(who)),vs_parent=changes,vs_first=compare('bias4','bias1'),
        upgrade=beats('bias4','negative1') and beats('bias4','bias1') and last['worst']>0,
        retention=last['losses']==0)

def evaluate(root,order_path,out,pin):
    check(file_sha(out/'seal.json')==pin,'seal')
    m=json.loads((out/'seal.json').read_bytes())
    check(m['votes']==file_sha(out/'votes.npz') and m['script']==file_sha(Path(__file__)) and
        m['sources']==c.sources(),'locked')
    corpus,parts=rebuild(root,json.loads(order_path.read_bytes()))
    named={t:ds.truth(corpus,ids) for t,ids in parts.items()}
    names=[]
    for i in range(60):
        names+=sorted((f'{d}_{i+1:02d}_{j}.wav' for d in range(10) for j in range(50)),
                   key=lambda k:sha256(k.encode('ascii')).digest())
    named['audio']=(np.array([int(n[0]) for n in names]),np.repeat(np.arange(60),500))
    with np.load(out/'votes.npz',allow_pickle=False) as z:
        scored={t:score(y,sp,{k:z[t+'_'+k] for k in NAMES}) for t,(y,sp) in named.items()}
    return dict(pin=pin,sets=scored,passes=all(scored[t]['upgrade'] for t in ('audio','B')),
          lossless=all(scored[t]['retention'] for t in ('audio','B')))
if __name__=='__main__':
    mode=sys.argv[1]
    args=sys.argv[2:]
    if mode=='capture':
        root,order,sealed,pin,earlier,libpath,out=args
        d=capture(Path(root),Path(order),Path(sealed),pin,Path(earlier),Path(libpath),Path(out))
    elif mode=='grade':d=evaluate(*(Path(q) for q in args[:3]),args[3])
    elif mode=='index':d=build_index(Path(args[0]))
    else:raise ValueError('mode')
    print(json.dumps(d,sort_keys=True,indent=1,allow_nan=False))
