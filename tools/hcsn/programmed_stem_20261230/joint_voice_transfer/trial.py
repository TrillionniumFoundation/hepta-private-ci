"""Emitter -> one complete PCM array -> a newly initialized offline recognizer."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import ctypes as C
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from scope import Full,Weakened,Listener,clauses,natural,STATES,metrics
from synth import load_page,RATE,PAGE
from flow import model
from box import Note

# Each endpoint uses the entire acoustic signal with no externally supplied segmentation.
MAIN=('page','compact','release','flow_sum','flow')
EXTRA=('page','release','flow_sum')


def require(ok):
    if not ok:
        raise ValueError('measurement failed')


def weights(d):
    args=(C.c_char_p*len(d.args))(*[s.encode() for s in d.args])
    cfg=d.base.cmd_ln_parse_r(None,d.ps.ps_args(),len(args),args,1)
    require(cfg)
    try:
        f=d.base.cmd_ln_float_r
        f.argtypes=[C.c_void_p,C.c_char_p]
        f.restype=C.c_double
        return [f(cfg,k.encode()) for k in ('-lw','-fwdflatlw','-bestpathlw')]
    finally:
        d.base.cmd_ln_free_r(cfg)


def summarize(raw):
    # Descriptive spectral measures with the same 20 ms Hann window for all voices.
    x=raw.astype('f8')/32768
    z=x[:len(x)//320*320].reshape(-1,320)
    p=np.abs(np.fft.rfft(z*np.hanning(320)))**2
    power=p.sum(0)
    hz=np.fft.rfftfreq(320,1/RATE)
    return [len(x)/16,1000*np.mean(power[hz>3400].sum()/power.sum()),
            np.sum(power*hz)/power.sum(),np.mean(np.sqrt(np.mean(z*z,1))>.012)]


def check(ref,head,raw):
    name,*digits=ref.split()
    amount=int(''.join(str(head.words.index(k)) for k in digits))
    wire=Note(1,0,0,1,3,2,3,100,amount).wire(STATES.index(name)+1)
    require(np.array_equal(raw,head.emit(wire).pcm))


def branch(head,variant,refs,full,weak,narrow=None):
    e=model(head,variant)
    h=sha256()
    values=[]
    texts={'full':[]}
    if weak is not None:
        texts['light']=[]
    if narrow is not None:
        texts['narrow']=[]
    for ref in refs:
        pcm=e.render(ref)
        require(pcm.ndim==1 and pcm.dtype==np.dtype('<i2') and 0<len(pcm)<160000)
        if variant=='page' and narrow is not None:
            check(ref,head,pcm)
        h.update(len(pcm).to_bytes(4,'little')+pcm.tobytes())
        values.append(summarize(pcm))
        texts['full'].append(full.decode(pcm))
        if weak is not None:
            texts['light'].append(weak.decode(pcm))
        if narrow is not None:
            texts['narrow'].append(narrow.decode(pcm,'wide',16000))
    return dict(voice=variant,hash=h.hexdigest(),signal=np.mean(values,0).round(4).tolist(),texts=texts,
                scores={k:metrics(refs,v) for k,v in texts.items()})


def run(page,progress=False):
    source=load_page(page)
    basic,light=Full(),Weakened()
    base=weights(basic)
    weak=weights(light)
    require(base==[6.5,8.5,9.5] and weak==[1.,1.,1.])
    result=dict(source=PAGE,language=[base,weak])
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True,mode=0o700)
    with TemporaryDirectory(dir=scratch) as tmp:
        grammar=Listener(tmp)
        for lane,refs,keys in [('status',clauses(),MAIN),('days',natural(),EXTRA)]:
            row=dict(reference=refs,items={})
            for variant in keys:
                relax=(lane=='status' and variant=='flow_sum') or (lane=='days' and variant=='release')
                local=grammar if lane=='status' and variant in EXTRA else None
                r=branch(source,variant,refs,basic,light if relax else None,local)
                if progress:
                    print(json.dumps([lane,r],sort_keys=True,separators=(',',':')),flush=True)
                row['items'][variant]=r
            result[lane]=row
    require(not Path(tmp).exists())
    return result


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
