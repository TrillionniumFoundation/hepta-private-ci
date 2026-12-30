"""Small FSDD auditory readout on the common HCSN stem. No raw waveform bundled."""
import base64
import hashlib
import inspect
import io
import json
from pathlib import Path
import sys
import wave
import zlib

import numpy as np

import stem

HERE = Path(__file__).resolve().parent
PINS = '37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d'
SPEAKERS = {'fit': ('george','jackson','lucas','nicolas'),
            'validation': ('theo',), 'test': ('yweweler',)}
ARMS = {'full':384, 'reset':384, 'mean':384, 'raw':128, 'no_theta':256, 'attention':144}
WEIGHTS = HERE / 'audio_weights.json'
LOCK = HERE / 'AUDIO_LOCK.json'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write_once(path, obj):
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')


def names_for(split):
    def selected(s,d):
        names = [f'{d}_{s}_{i}.wav' for i in range(50)]
        return sorted(names, key=lambda n:sha(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode()))[:2]
    return [n for s in SPEAKERS[split] for d in range(10) for n in selected(s,d)]


def prepare(root, pins, out, split):
    raw = Path(pins).read_bytes()
    if sha(raw) != PINS:
        raise ValueError('unrecognized source inventory')
    records = {n:(size,blob) for n,size,blob in json.loads(raw)['records']}
    names = names_for(split)
    x = np.zeros((len(names),4096), np.float32)
    lengths = np.empty(len(names),np.int32)
    y = np.array([int(n[0]) for n in names],dtype=np.uint8)
    for i,n in enumerate(names):
        b = (Path(root)/n).read_bytes()
        obj = b'blob '+str(len(b)).encode()+bytes(1)+b
        if (len(b),hashlib.sha1(obj).hexdigest()) != records[n]:
            raise ValueError('FSDD source identity mismatch')
        with wave.open(io.BytesIO(b)) as w:
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype()) != (1,2,8000,'NONE'):
                raise ValueError('expected 8 kHz mono PCM16')
            m = min(4096,w.getnframes())
            data = np.frombuffer(w.readframes(m),'<i2')
            if len(data) != m:
                raise ValueError('truncated waveform')
            lengths[i] = m
            x[i,:m] = data.astype(np.float32)/32768
    Path(out).mkdir(exist_ok=True,parents=True)
    with (Path(out)/(split+'.npz')).open('xb') as f:
        np.savez(f, x=x,y=y,lengths=lengths,names=np.array(names))


def read_split(root,split):
    with np.load(Path(root)/(split+'.npz'),allow_pickle=False) as z:
        x,l,y,names = z['x'],z['lengths'],z['y'],z['names'].tolist()
    if names != names_for(split) or not np.array_equal(y,[int(n[0]) for n in names]):
        raise ValueError('wrong speaker split or labels')
    if x.shape != (len(names),4096) or l.shape != (len(names),):
        raise ValueError('bad data shape')
    return x,l,y,dict(split=split, speakers=SPEAKERS[split], rows=len(names),
                      pcm_sha256=sha(x.astype('<f4').tobytes()), ordered_names_sha256=sha('\n'.join(names).encode()),
                      lengths_sha256=sha(l.astype('<i4').tobytes()),labels_sha256=sha(y.astype('u1').tobytes()))


def _filters():
    edges = 700*np.expm1(np.linspace(np.log1p(60/700),np.log1p(3950/700),26))
    f = np.fft.rfftfreq(256,1/8000)[:,None]
    left,mid,right = edges[:-2],edges[1:-1],edges[2:]
    band = np.maximum(0,np.minimum((f-left)/(mid-left),(right-f)/(right-mid)))
    band /= band.sum(0)
    cos = np.cos(np.pi*(np.arange(24)[:,None]+.5)*np.arange(1,16)/24)*np.sqrt(2/24)
    return band,cos


def drives(x, lengths):
    """Time normalization uses the entire admitted prefix, so this is offline."""
    x, lengths = np.asarray(x), np.asarray(lengths)
    if (x.ndim != 2 or x.shape[1]!=4096 or not len(x) or x.dtype.kind!='f' or
            lengths.shape!=(len(x),) or lengths.dtype.kind not in 'iu' or
            (lengths<200).any() or (lengths>4096).any()):
        raise ValueError('expected N x 4096 PCM with 200..4096 valid samples')
    band,cos = _filters()
    result = []
    for wave_row,n in zip(x,lengths):
        z = wave_row[:n].astype(np.float64)
        if not np.isfinite(z).all() or np.max(np.abs(z))>1:
            raise ValueError('out-of-range audio')
        z -= z.mean()
        z = np.pad(z,(0, (-(len(z)-200))%80))
        def frames(signal):
            return np.lib.stride_tricks.sliding_window_view(signal,200)[::80]
        energy = np.mean(frames(z)**2,axis=1)
        if energy.max() < 1e-10:
            raise ValueError('no valid sound')
        active = np.flatnonzero(energy >= energy.max()*10**(-3.2))
        use = slice(max(0,active[0]-1),active[-1]+2)
        rel = np.log(np.maximum(energy[use]/energy.max(),1e-6))
        z[1:] -= .97*z[:-1].copy()
        spectrum = np.fft.rfft(frames(z)[use]*np.hanning(200),n=256)
        p = (np.abs(spectrum)**2) @ band
        logp = np.log(np.maximum(p/p.max(),1e-6))
        h = np.column_stack([logp @ cos / 10, 1+rel/5])
        # Fractional overlap of source frames with the eight uniform time cells.
        t = np.linspace(0,len(h),9)[:,None]
        k = np.arange(len(h))
        w = np.maximum(0,np.minimum(k+1,t[1:])-np.maximum(k,t[:-1]))
        result.append(np.clip((w/w.sum(1,keepdims=True))@h,-1,1))
    return np.stack(result)


def representation(d, arm, backend='f64'):
    if arm not in ARMS:
        raise ValueError('unknown arm')
    calls = 0
    if arm == 'raw':
        h = d
    elif arm == 'attention':
        h = stem.attention(d)
    else:
        if arm == 'reset':
            d = d.reshape(-1,1,16)
        if arm == 'mean':
            d = np.repeat(d.mean(1,keepdims=True),8,axis=1)
        h,calls = stem.recurrent(d, backend=backend, dt=2., use_theta=arm!='no_theta')
    return h.reshape(-1,ARMS[arm]), calls


def unit(z):
    return z / np.maximum(np.linalg.norm(z,axis=1,keepdims=True),1e-12)


def edit(h,y):
    avg, sd = h.mean(0), np.maximum(h.std(0),1e-6)
    z = unit((h-avg)/sd)
    prototypes = unit(np.stack([z[y==k].mean(0) for k in range(10)]))
    # The emitted bytes are the actual f32 weights, used in all evaluations.
    return np.vstack([avg,sd,prototypes]).astype('<f4')


def score(h,w):
    return unit((h-w[0])/w[1])@w[2:].T


def parameters(arm):
    lock = json.loads(LOCK.read_text(encoding='utf-8'))
    data = WEIGHTS.read_bytes()
    if sha(data)!=lock['artifact_sha256']:
        raise ValueError('changed audio weights')
    payload = json.loads(data)['arms'][arm]
    raw = zlib.decompress(base64.b64decode(payload,validate=True))
    if sha(raw)!=lock['parameter_sha256'][arm]:
        raise ValueError('bad readout identity')
    return np.frombuffer(raw,'<f4').reshape(12,ARMS[arm])


def logits(x, lengths, arm='full', backend='f64'):
    """Return a cosine score for every digit. No labels and no batch normalization."""
    w = parameters(arm)
    h,_ = representation(drives(x,lengths),arm,backend)
    return score(h,w)


def stamp():
    return dict(audio_sha256=sha(Path(__file__).read_bytes()),
                protocol_sha256=sha((HERE/'AUDIO_PROTOCOL_ZH.md').read_bytes()),
                common_functions={f.__name__:sha(inspect.getsource(f).encode())
                                  for f in (stem.advance,stem.recurrent,stem.attention)},
                theta_sha256=sha((HERE/'hia_theta.py').read_bytes()))


def freeze(root):
    x,l,y,meta = read_split(root,'fit')
    d = drives(x,l)
    raw = {a:edit(representation(d,a)[0],y).tobytes() for a in ARMS}
    obj = dict(schema='hepta.audio.fixed-fsdd-prototype.v1',
               format='base64(zlib(f32le C[12,width])) rows mean,sd,ten normalized class prototypes',
               widths=ARMS,arms={a:base64.b64encode(zlib.compress(b,9)).decode() for a,b in raw.items()})
    write_once(WEIGHTS,obj)
    write_once(LOCK,dict(schema='hepta.audio.fit-lock.v1', sources=stamp(), train=meta,
                         pins_sha256=PINS, artifact_sha256=sha(WEIGHTS.read_bytes()),
                         primary='full', shape_rows=12, widths=ARMS,
                         parameter_sha256={a:sha(b) for a,b in raw.items()}))


def evaluate(root, split):
    lock = json.loads(LOCK.read_text(encoding='utf-8'))
    if lock['sources'] != stamp() or split not in ('validation','test'):
        raise ValueError('invalid profile')
    if split=='test' and not (HERE/'AUDIO_VALIDATION.json').is_file():
        raise ValueError('need prior validation receipt')
    x,l,y,meta = read_split(root,split)
    d = drives(x,l)
    scores = {a:score(representation(d,a)[0],parameters(a)) for a in ARMS}
    scores['reverse_fixed_full'] = score(representation(d[:,::-1],'full')[0],parameters('full'))
    h,calls = representation(d,'full','hia48')
    alt = score(h,parameters('full'))
    if calls <= 0 or not np.isfinite(alt).all() or not all(np.isfinite(z).all() for z in scores.values()):
        raise ArithmeticError('invalid scores or missing native calls')
    pred = {a:z.argmax(1) for a,z in scores.items()}
    full = pred['full']==y
    results = {}
    for a,t in pred.items():
        correct = t == y
        results[a] = dict(correct=int(correct.sum()), correct_by_digit=np.bincount(y[correct],minlength=10).tolist(),
                          full_only=int((full&~correct).sum()), arm_only=int((correct&~full).sum()),
                          predictions=t.tolist())
    v = dict(schema='hepta.audio.frozen-evaluation.v1', inputs=meta, numpy=np.__version__,
             lock_sha256=sha(LOCK.read_bytes()), scores=results,
             full_strictly_beats_all_controls=all(full.sum()>(pred[a]==y).sum() for a in ARMS if a!='full'),
             hia48=dict(native_calls=calls,max_logit_error=float(np.max(abs(alt-scores['full']))),
                        agreement=int((alt.argmax(1)==pred['full']).sum())),
             distinct_speakers_evaluated=1, production_adoption=False)
    write_once(HERE/f'AUDIO_{split.upper()}.json',v)
    print({a:b['correct'] for a,b in results.items()},v['hia48'])


if __name__=='__main__':
    phase,*args=sys.argv[1:]
    if phase=='prepare':
        prepare(*args)
    elif phase=='freeze':
        freeze(*args)
    elif phase in ('validation','test'):
        evaluate(*args,phase)
    else:
        raise ValueError('expected prepare, freeze, validation or test')
