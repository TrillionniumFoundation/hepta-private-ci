"""Verify the AudioMNIST data tree, resample and record aggregate-only digit transfer."""
from pathlib import Path
import sys,time,json,wave,io,zipfile
from hashlib import sha1,sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import phone_evaluate as ev
import phone_fixed as fixed
from sem_frozen import file_sha,lock_weights,grade,paired
from phase_core import check
from phone_data import sparse,packet,ZIP
from sem_heads import audio_features
HERE=Path(__file__).resolve().parent
COMMIT='630d7dab4c040882834de6fa21baf9a60372accd'
LIB='42524ef75298e26bab390f4bf636dcf5cb3aa56b04b2f488256ff3496a146217'
PINS=HERE/'audio60_speakers.json'
ARMS=('old','prefix','full','spectrum')
t=np.arange(-90,91,dtype=float)
kernel=np.sinc(.15*t)*np.kaiser(181,8.6)
kernel/=kernel.sum()

def git(kind,buf):
    return sha1(kind+b' %d\0'%len(buf)+buf).digest()
def resample(x):
    check(len(x)>=181 and x.dtype==np.dtype('<i2'),'PCM frame')
    z=np.convolve(x.astype(float)/32768,kernel,mode='same')[::6]
    return z.clip(-1,1)
def fingerprint(x):
    return sha256(np.rint(x*32768).clip(-32768,32767).astype('<i2').tobytes()).digest()

def read_group(z,sp,pin):
    prefix='AudioMNIST-'+COMMIT+'/data/'+sp+'/'
    expected={f'{k}_{sp}_{i}.wav' for k in range(10) for i in range(50)}
    names=[n[len(prefix):] for n in z.namelist() if n.startswith(prefix) and not n.endswith('/')]
    check(len(names)==500 and set(names)==expected,'file set')
    acc=bytearray()
    signals={}
    for name in sorted(names):
        k=prefix+name
        check(44<z.getinfo(k).file_size<=300000,'member')
        raw=z.read(k)
        acc.extend(b'100644 '+name.encode()+b'\0'+git(b'blob',raw))
        with wave.open(io.BytesIO(raw),'rb') as f:
            check(f.getsampwidth()==2 and f.getnchannels()==1 and f.getframerate()==48000,'wave format')
            pcm=f.readframes(f.getnframes())
            check(len(pcm)==2*f.getnframes(),'extent')
        signals[name]=resample(np.frombuffer(pcm,dtype='<i2'))
    check(git(b'tree',bytes(acc)).hex()==pin,'directory identity')
    order=sorted(names,key=lambda s:sha256(s.encode('ascii')).digest())
    return [signals[n] for n in order]

def sources():
    return dict(ev.source(),transfer=file_sha(Path(__file__)),fixed=file_sha(Path(fixed.__file__)),
                speakers=file_sha(PINS))
def capture(archive,libpath,out):
    t0=time.monotonic()
    pins=json.loads(PINS.read_bytes())
    check(len(pins)==60 and sorted(pins)==['%02d'%n for n in range(1,61)],'speaker pins')
    out.mkdir(mode=0o700)
    lib=fixed.native(libpath,LIB)
    w,b=ev.design.rows()
    params=lock_weights(out/'rows.npz',dict(w=w,b=b))
    data={'rows.npz':file_sha(out/'rows.npz')}
    native=[]
    with zipfile.ZipFile(archive) as z:
        check(len([n for n in z.namelist() if '/data/' in n and n.endswith('.wav')])==30000,'archive')
        for sp,oid in sorted(pins.items()):
            waves=read_group(z,sp,oid)
            prefix=packet(waves)
            words,_=sparse(prefix)
            full=ev.features(waves)
            short=ev.features(prefix)
            p=dict(old=audio_features(words)[0].argmax(1),
                   spectrum=(full[:,:100]@w[:,:100].T).argmax(1))
            for n,x in [('prefix',short),('full',full)]:
                p[n]=(x@params['w'].T+params['b']).argmax(1)
                a,choice=fixed.evaluate(lib,x)
                check(int((choice!=p[n]).sum())==a['different_argmax'],'native comparison')
                native.append(a)
            k='pred_'+sp+'.npz'
            lock_weights(out/k,dict(p,wave_ids=np.array([list(fingerprint(x)) for x in waves],dtype='u1')))
            data[k]=file_sha(out/k)
    totals={k:sum(q[k] for q in native) for k in ('different_argmax','different_int64','rows','certified')}
    totals.update(max_restored_error=max(q['max_restored_error'] for q in native))
    report=dict(speakers=60,waveforms=30000,files=data,elapsed=time.monotonic()-t0,program=sources(),
        native=totals,archive_commit=COMMIT,library=LIB,used_for_fit=0)
    with (out/'seal.json').open('x') as f:json.dump(report,f,sort_keys=True,indent=1,allow_nan=False)
    return dict(pin=file_sha(out/'seal.json'),capture=report)

def summarize(v,y,sp):
    scores={k:grade(u,y) for k,u in v.items()}
    shifts={}
    for a,b in [('prefix','old'),('full','old'),('full','spectrum'),('full','prefix')]:
        first=v[a]==y
        second=v[b]==y
        wins=int((first&~second).sum())
        losses=int((second&~first).sum())
        shifts[a+'_vs_'+b]=dict(wins=wins,losses=losses,ties=int(len(y)-wins-losses))
    chunks={k:[] for k in ARMS}
    for j in np.unique(sp):
        sel=sp==j
        for k,u in v.items():chunks[k].append(float((u[sel]==y[sel]).mean()))
    speakers={}
    for k,s in chunks.items():
        d=np.array(s)-chunks['old']
        speakers[k]=dict(minimum=min(s),median=float(np.median(s)),maximum=max(s),
             better=int((d>0).sum()),tied=int((d==0).sum()),worse=int((d<0).sum()))
    passes=all(scores[k]['correct']>scores['old']['correct'] and scores[k]['macro']>scores['old']['macro']
          and speakers[k]['better']>=48 for k in ('prefix','full'))
    return dict(scores=scores,class_counts=np.bincount(y,minlength=10).tolist(),comparisons=shifts,
         speakers=speakers,passes=passes,cues_help=scores['full']['correct']>scores['spectrum']['correct'],
         no_losses=not shifts['full_vs_old']['losses'])

def grade_captured(base,out,pin):
    check(file_sha(out/'seal.json')==pin,'seal hash')
    record=json.loads((out/'seal.json').read_bytes())
    check(sources()==record['program'],'program')
    expected={'pred_%02d.npz'%k for k in range(1,61)}|{'rows.npz'}
    check(set(record['files'])==expected,'set')
    for n,s in record['files'].items():check(file_sha(out/n)==s,'capture')
    # Only public source PCM identities are needed. Do not import any prior subset or labels.
    old=base/'fsdd_public_pinned.zip'
    check(file_sha(old)==ZIP,'original public archive')
    earlier=set()
    with zipfile.ZipFile(old) as z:
        for n in z.namelist():
            if n.endswith('.wav'):
                with wave.open(io.BytesIO(z.read(n)),'rb') as fp:
                    check(fp.getsampwidth()==2 and fp.getnchannels()==1 and fp.getframerate()==8000,'earlier format')
                    earlier.add(sha256(fp.readframes(fp.getnframes())).digest())
    check(len(earlier)==3000,'public PCM set')
    votes={k:[] for k in ARMS}
    y=[]
    ids=[]
    fingerprints=[]
    for i in range(1,61):
        sp='%02d'%i
        seq=sorted((f'{k}_{sp}_{j}.wav' for k in range(10) for j in range(50)),
                   key=lambda s:sha256(s.encode('ascii')).digest())
        y.extend(int(n[0]) for n in seq)
        ids.extend([i]*len(seq))
        with np.load(out/('pred_'+sp+'.npz'),allow_pickle=False) as f:
            for k in ARMS:votes[k].append(f[k])
            fingerprints.extend(a.tobytes() for a in f['wave_ids'])
    vals={k:np.concatenate(v) for k,v in votes.items()}
    truth=np.array(y)
    groups=np.array(ids)
    check(all(a.shape==(30000,) and a.min()>=0 and a.max()<10 for a in vals.values()),'vote shape')
    seen=set()
    take=[]
    for h in fingerprints:
        take.append(h not in seen and h not in earlier)
        seen.add(h)
    mask=np.array(take)
    report=summarize(vals,truth,groups)
    other=summarize({k:v[mask] for k,v in vals.items()},truth[mask],groups[mask])
    return dict(pin=pin,transfer=report,unique=other,within_duplicate=len(y)-len(seen),
          cross_library_overlap=len(earlier&seen),passes=report['passes'])

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='capture':z=capture(*(Path(s).resolve() for s in sys.argv[2:]))
    elif mode=='grade':z=grade_captured(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:raise ValueError(mode)
    print(json.dumps(z,sort_keys=True,allow_nan=False,indent=2))
