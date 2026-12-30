"""Pinned FSDD data custody. No recording paths, names, labels or waveforms in public output."""
from pathlib import Path
from collections import defaultdict,Counter
import io,sys,json,wave,zipfile,re
from hashlib import sha256,sha1
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sem_frozen import SUBSETS,load_state
from phase_core import check,dct
from slot_core import choose,frame_words,unpack,synth
ZIP='beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a'
COMMIT='26eb9aaf76e81b692f806f9140c2d2777410d7a1'
BASIS=dct(64,range(64))
def digest(x):return sha256(x).hexdigest()

def sparse(prefix):
    t=prefix.reshape(-1,64,64)
    k,a=choose(t,BASIS)
    words=frame_words(a,k)
    return words,synth(*unpack(words),BASIS)

def packet(x):
    p=np.zeros((len(x),4096))
    for j,a in enumerate(x):
        n=min(len(a),4096)
        p[j,:n]=a[:n]
    return p

def partition(base):
    old=base/'fsdd_subset.zip'
    new=base/'fsdd_public_pinned.zip'
    check(digest(old.read_bytes())==SUBSETS['speech'] and digest(new.read_bytes())==ZIP,'archives')
    with zipfile.ZipFile(old) as f:
        m=json.loads(f.read('manifest.json'))
        check(m['publisher_commit']==COMMIT and m['source_archive_sha256']==ZIP,'pin')
        oldsplit=m['splits']
        keys={r['filename']:r for s in oldsplit.values() for r in s['records']}
        check(len(keys)==384,'old')
        prefix={k:f.read(k+'.pcm.s16le') for k in oldsplit}
    corpus={}
    speakers=set()
    buckets=defaultdict(list)
    def rank(n):return digest(('hepta-phone-reserve-v1:'+n).encode('ascii'))
    with zipfile.ZipFile(new) as z:
        for key in sorted(z.namelist()):
            if not key.endswith('.wav'):continue
            name=Path(key).name
            hit=re.fullmatch(r'([0-9])_([A-Za-z0-9-]+)_([0-9]+)\.wav',name)
            check(name not in corpus and hit,'filename grammar')
            raw=z.read(key)
            with wave.open(io.BytesIO(raw),'rb') as f:
                check(f.getframerate()==8000 and f.getnchannels()==1 and f.getsampwidth()==2,'PCM')
                buf=f.readframes(f.getnframes())
                check(2*f.getnframes()==len(buf) and len(buf)>0,'extent')
            digit=int(hit[1])
            speakers.add(hit[2])
            if name in keys:
                r=keys[name]
                check(digest(raw)==r['source_sha256'] and digit==r['digit'] and hit[2]==r['speaker']
                    and len(buf)==2*r['original_samples'] and
                    sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==r['git_blob_sha1'],'old pin')
            corpus[name]=(digit,hit[2],buf,digest(raw))
            buckets[digest(buf)].append(name)
    check(len(corpus)==3000 and len(speakers)==6 and set(keys)<=set(corpus),'corpus')
    splits={}
    for split,s in oldsplit.items():
        names=[r['filename'] for r in s['records']]
        check(b''.join(corpus[n][2][:8192].ljust(8192,b'\x00') for n in names)==prefix[split],'prefix')
        splits[split]=names
    strata=defaultdict(list)
    dupe=Counter()
    oldfiles={corpus[n][3] for n in keys}
    for group in buckets.values():
        rest=[n for n in group if n not in keys]
        if not rest:continue
        if len(rest)!=len(group) or any(corpus[n][3] in oldfiles for n in rest):
            dupe['older']+=len(rest)
            continue
        if len({corpus[n][0] for n in rest})>1:
            dupe['conflict']+=len(rest)
            continue
        dupe['redundant']+=len(rest)-1
        n=min(rest,key=rank)
        strata[corpus[n][:2]].append(n)
    for j,k in enumerate(('A','B')):
        splits[k]=sorted([n for v in strata.values() for n in sorted(v,key=rank)[j::2]],key=rank)
    check(len({n for v in splits.values() for n in v})==3000-sum(dupe.values()),'disjoint files')
    chosen={k:{digest(corpus[n][2]) for n in s} for k,s in splits.items()}
    check(not chosen['A']&chosen['B'] and all(not chosen[k]&(chosen['A']|chosen['B']) for k in oldsplit),
          'disjoint waveforms')
    meta=dict(archive=ZIP,all_pcm=sum(len(v[2])//2 for v in corpus.values()),distinct_pcm=len(buckets),
        speakers=len(speakers),strata=len(strata),excluded=dict(dupe),
        sets={k:dict(size=len(v),digest=digest(''.join(rank(n) for n in v).encode()),
           clipped=sum(len(corpus[n][2])>8192 for n in v)) for k,v in splits.items()})
    return corpus,splits,meta

def signals(corpus,names):
    return [np.frombuffer(corpus[n][2],dtype='<i2').astype(float)/32768 for n in names]

def truth(corpus,names):
    speakers=sorted({t[1] for t in corpus.values()})
    return np.array([corpus[n][0] for n in names]),np.array([speakers.index(corpus[n][1]) for n in names])

def run(base,wire):
    corpus,splits,meta=partition(base)
    for k in ('train','validation','test'):
        words,_=sparse(packet(signals(corpus,splits[k])))
        check(np.array_equal(words,load_state(wire,'speech',k)),'wire mismatch')
    return dict(meta,original_packet_rows_equal=384)

if __name__=='__main__':
    print(json.dumps(run(*(Path(v).resolve() for v in sys.argv[1:3])),indent=2,sort_keys=True))
