import wave
from pathlib import Path
import json,sys,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import six_order as so, six_front as g, six_nonspeech as synth


def audio(p):
    paths=sorted(Path(p).glob('*.wav'))
    if len(paths)!=100:raise ValueError('synthetics')
    values=[]
    for f in paths:
        with wave.open(str(f),'rb')as w:
            if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(16000,1,2):raise ValueError('format')
            y=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
        values.append(g.mono(y))
    return values


def eval_clips(model,x):
    from six_wave import analysis
    fs=[]
    for a in x:
        try:f=analysis(a)
        except ValueError:f=np.empty((0,31),dtype='<i2')
        fs.append(f)
    offset=np.cumsum([0]+list(map(len,fs)))
    results=so.score_batch(model,np.concatenate(fs),offset)
    results['wave']=np.array([g.accept_wave(a) for a in x],dtype=bool)
    return results


def dev(model,waves):
    groups=dict(cmd=audio(waves))
    for typ in ('zero','white','chords','bells','melody','sweep','bands','scatter','reed','reed_reverse'):
        groups[typ]=[synth.clip(typ,j)for j in range(16)]
    cmd=groups['cmd']
    groups['back']=[q[::-1]for q in cmd]
    groups['phase']=[np.roll(q,len(q)//2)for q in cmd]
    return groups


def compact(cols):
    return {k:[float(round(v,4))for v in np.quantile(col,[.05,.5,.95])]if col.dtype.kind=='f' else int(col.sum())
            for k,col in cols.items()}


def verify_features(model,clips):
    from six_wave import analysis
    from six_field import expand
    f=[analysis(x) for x in clips]
    o=np.cumsum([0]+list(map(len,f)))
    a=expand(model[0],np.concatenate(f),o,('hdiff',))['hdiff']
    b=expand(model[0],np.concatenate([x[::-1]for x in f]),o,('hdiff',))['hdiff']
    back=np.concatenate([a[s:t][::-1]for s,t in zip(o,o[1:])]).copy()
    back[:,62:93]*=-1
    back[:,155:186]*=-1
    return dict(rows=len(clips),frames=int(o[-1]),bad=int((back!=b).sum()),maxabs=float(np.max(abs(back-b))))

FRESH=8744300117091
TYPES=('zero','offset','white','sweep','clicks','brief','chords','melody','bands','bells','scatter','reed',
       'reed_reverse','bells_bands','melody_scatter','chords_reed')


def challenge(kind):
    old=synth.SEED
    synth.SEED=FRESH+1000000*TYPES.index(kind)
    try:
        out=[]
        for i in range(32):
            if kind in ('bells_bands','melody_scatter','chords_reed'):
                a,b=(synth.clip(k,i)for k in kind.split('_'))
                n=min(len(a),len(b))
                amp=(.02,.075,.16,.32,.65,1.,1.5,2.)[i%8]
                x=synth.normalized(synth.normalized(a[:n],1.)+synth.normalized(b[:n],amp),.5)
            else:x=synth.clip(kind,i)
            out.append(x)
        return out
    finally:synth.SEED=old


def change(x,kind):
    if kind=='quiet':return x*1.e-5
    p=np.array_split(x,6)
    if kind=='adjacent':p[2],p[3]=p[3],p[2]
    elif kind=='duplicate':p[3]=p[2]
    elif kind=='tail':p[-1]=np.zeros_like(p[-1])
    else:raise ValueError(kind)
    return np.concatenate(p)


def summarize(r):
    c=compact(r)
    c.update(n=len(r['pass']),raw_combo=int(np.sum(r['wave']&r['pass'])),
             q9_to_main=int(np.sum(r['physical']&~r['pass'])),
             main_to_q9=int(np.sum(~r['physical']&r['pass'])))
    return c


def combined(values):
    return summarize({k:np.concatenate([v[k]for v in values])for k in values[0]})


def check(test,name):
    if not test:raise ValueError(name)


def run(src,waves):
    model=so.load(src)
    devset=dev(model,waves)
    cmd=devset['cmd']
    check(len(cmd)==100,'cmd')
    test=verify_features(model,cmd[:8]+devset['reed'][:8])
    check(test['maxabs']<1.e-6,'reverse identity')
    x1=eval_clips(model,cmd[:4])
    for i,a in enumerate(cmd[:4]):
        one=so.score_wave(model,a)
        for k in ('pass','ratio','arrow','order','physical'):
            check(abs(float(one[k])-float(x1[k][i]))<=1.e-11,'single call')
    check(not so.accept_wave(model,np.zeros(22))and not so.accept_wave(model,np.full(41000,np.nan))and
          not so.accept_frames(model,np.zeros((251,31),dtype='f8')),'malformed')
    rec=dict(code=so.digest((ROOT/'six_order.py').read_bytes()),plan=so.digest((ROOT/'SIX_ORDER_PLAN_ZH.md').read_bytes()),
             test=so.digest(Path(__file__).read_bytes()),seed=FRESH,reverse_identity=test,
             positive_hash=so.digest(b''.join(sorted(hashlib.sha256(q.astype('<f8').tobytes()).digest()for q in cmd))))
    d={k:eval_clips(model,v)for k,v in devset.items()}
    rec['dev']={k:summarize(v)for k,v in d.items()}
    rec['old_noncommand']=combined([v for k,v in d.items()if k not in ('cmd','back','phase')])
    print('development',rec['dev']['cmd'],rec['old_noncommand']['pass'],flush=True)
    aug={k:eval_clips(model,[change(x,k)for x in cmd])for k in ('adjacent','duplicate','tail','quiet')}
    rec['transform']={k:summarize(v)for k,v in aug.items()}
    print('transform',[(k,v['pass'])for k,v in rec['transform'].items()],flush=True)
    fresh={k:eval_clips(model,challenge(k))for k in TYPES}
    rec['new']={k:summarize(v)for k,v in fresh.items()}
    rec['new_all']=combined(list(fresh.values()))
    print('challenge',rec['new_all'],flush=True)
    return rec


if __name__=='__main__':
    result=run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
    data=(json.dumps(result,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n').encode()
    p=ROOT/'six_order_result.json'
    if '--check' in sys.argv:check(data==p.read_bytes(),'repeat')
    else:
        with p.open('xb')as f:f.write(data)
    print(len(data),hashlib.sha256(data).hexdigest(),flush=True)
