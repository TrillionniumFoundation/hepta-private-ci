"""Trusted public data verification. No model changes or raw output."""
from pathlib import Path
import hashlib,io,json,os,re,subprocess,sys,time
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import numpy as np
from pilot_source import check,need,sources,FIRST,SPLITS,COUNT,sha
import pilot_observe as recognizer
from meta_project import verified,lines,qpart
def read_feature(data):
    need(data[:6]==b'\x93NUMPY' and len(data)<1_000_000)
    f=np.load(io.BytesIO(data),allow_pickle=False,max_header_size=3000)
    need(f.ndim==2 and f.dtype.kind=='f'and f.size>0 and np.isfinite(f).all())
    return f if f.shape[0]<=f.shape[1]else f.T
def files(h,s):
    return HERE/'panels'/f'{h}-{s}'
def questions(base,pins,h,s):
    raw=verified(base,f'{h}-hop/vanilla/qa_{s}.txt',pins)
    return [qpart(row)for row in lines(raw,SPLITS[s][h-1])]
def pcm(mp3):
    need(len(mp3)<4_000_000)
    q=['/usr/bin/ffmpeg','-nostdin','-threads','1','-v','error','-protocol_whitelist','pipe',
          '-f','mp3','-i','pipe:0','-map','0:a:0','-t','30','-ac','1','-ar','16000','-f','s16le','pipe:1']
    p=subprocess.run(q,input=mp3,capture_output=True,timeout=12)
    need(p.returncode==0 and 400<len(p.stdout)<960000 and len(p.stdout)%2==0)
    return p.stdout
def unit(v):
    a=v-np.mean(v);return a/max(1e-15,np.linalg.norm(a))
def energy(raw):
    y=np.frombuffer(raw,dtype='<i2').astype('f8')/32768
    pre=np.r_[y[0],y[1:]-.97*y[:-1]]
    return unit(np.array([np.log(np.mean(f*f)+1e-12)for f in np.array_split(pre,128)]))
def first(f):
    return unit(np.interp(np.linspace(0,f.shape[1]-1,128),np.arange(f.shape[1]),f[0]))
def tokens(sentence):
    return frozenset(re.findall('[a-z0-9]+',sentence.lower()))
def dice(a,b):
    return 2*len(a&b)/max(1,len(a)+len(b))
def ranks(a):
    x=np.asarray(a)
    return np.sum(x[:,None]>x[None,:],axis=1)+.5*np.sum(x[:,None]==x[None,:],axis=1)
def compare(scores):
    n=len(scores);ids=np.arange(n)
    diag=np.diag(scores);control=scores[ids,(ids+1)%n]
    best=scores.max(axis=1);unique=(np.abs(scores-best[:,None])<=1e-10).sum(axis=1)==1
    return dict(n=n,unique_true_first=int(np.sum(unique&(diag==best))),
        unique_shifted_first=int(np.sum(unique&(control==best))),ties=int(np.sum(~unique)),
        median_diagonal=float(np.median(diag)),median_shifted=float(np.median(control)),
        diagonal_beats_shifted=int(np.sum(diag>control+1e-10)))
def check_panel(base,pins,h):
    check()
    t=time.perf_counter();s=FIRST[h];path=files(h,s)
    need((path/'ready.json').exists())
    idx=json.loads((path/'indices.json').read_bytes())
    need(len(idx)==len(set(idx))==COUNT)
    feature=[read_feature((path/f'{j}.npy').read_bytes())for j in range(COUNT)]
    labels=questions(base,pins,h,s)
    feature_energy=np.array([first(q)for q in feature])
    text=[tokens(labels[i])for i in idx]
    audio=[];words=[];duration=[];present=[];failures=0
    for j in range(COUNT):
        sound=path/f'{j}.mp3'
        if not sound.exists():continue
        try:
            wave=pcm(sound.read_bytes())
            e=energy(wave)
            transcribed=tokens(recognizer.read(wave))
        except (ValueError,OSError,subprocess.SubprocessError):
            failures+=1;continue
        audio.append(e);words.append(transcribed);duration.append(len(wave));present.append(j)
    need(present==list(range(COUNT)))
    scores=np.stack(audio)@feature_energy.T
    dscore=-np.abs(ranks(duration)[:,None]-ranks([f.shape[1]for f in feature])[None,:])
    language=np.array([[dice(x,t)for t in text]for x in words])
    return dict(audio_associations=compare(scores),duration=compare(dscore),lexical=compare(language),
        decoding_failures=failures,nonempty_transcriptions=sum(bool(x)for x in words),
        numeric_dtype=sorted({str(e.dtype)for e in feature}),
        coefficient_counts=sorted({e.shape[0]for e in feature}),seconds=time.perf_counter()-t,
        compared=len(present),available_raw=sum((path/f'{j}.mp3').exists()for j in range(COUNT)))
def execute(source,pins,output):
    output.mkdir(exist_ok=True)
    for h in (1,2,3):
        mark=output/f'association{h}.json'
        if mark.exists():continue
        first_attempt=time.monotonic()
        while not(files(h,FIRST[h])/'ready.json').is_file():
            need(time.monotonic()-first_attempt<1700);time.sleep(12)
        rep=check_panel(source,pins,h)
        with mark.open('x')as f:json.dump(rep,f,sort_keys=True,indent=2)
        print('aggregate ready',h,rep['compared'],flush=True)
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)==4)
    execute(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes()),Path(sys.argv[3]))
