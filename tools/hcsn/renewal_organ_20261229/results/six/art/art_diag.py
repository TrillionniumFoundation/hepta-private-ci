"""Hard transcript diagnostics for synthetic speech only. No fit or logits for the editor."""
import sys,hashlib,json,os
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
ORIG={
    "synth.py": "adcd5319e0886bae144120b9e8776804ece9cec1872c26258383796419da25a4",
    "synth_track.py": "6e836bd08caa73500f82c73b7623b2672777b551ebd09f21751a6de051d579e2",
    "synth_words.py": "a10712fc7ae0721e9b18ead318736c7ac8a5173c23b0de2fcfd020a3d974a86a",
    "synth_trial.py": "983d1c5213830305b13b87a9bff4efb13613f5f21bfd382107ed724397585cd6"
}
PINS={
    "grid_stem.py": "4ba34f59b8dcdbf5e5536ca2f840201d121080bbc2226d4b5856b21a915de185",
    "grid_sound.py": "925d929399b96654d3aa4aa57d69200a49592245d6b109721d980edd8218b956",
    "six_child.py": "23333251663d6e9697ef50693f6cc6a308a8477a80a07388b24faf7cf5b8953c",
    "six_field.py": "db61cdbea58ee6e56823242cbcb6c5ea6fad7a4ec029360a3bc46595813b74d8",
    "six_encoding.py": "18224e0250d9186d1ceac2d7745d5b4c0e62bcd6855bd566c55a6cc0dc833d1f",
    "six_states.py": "74549f4cab08ce533f4a1bad50951e090f13f3efe658932e5e2ae9795832c772",
    "six_wave.py": "a32c19b030a9792d25624f0734218ac17a26ec7ab14758737dfbf6611cd86715",
    "six_viterbi.py": "36d3412011097d9050b486cfe90026cc7434c8ed6da09466b6ef813cf64da554",
    "six_curve.py": "d43f46ef3e6aa321a90e06c19837063b57d6521eb10a7bce3048113ad4daa5bf",
    "hdiff4.npz": "0da999dc85bd27b381e9ad29a21daa02bf5bf0368b407fd37909789767aa6033",
    "ediff4.npz": "b06ae5f73d3377c875779b69885d7991510b40650abcedb6b66351708e3c97e3"
}
def check(ok,why):
    if not ok:raise ValueError(why)
def sha(a):return hashlib.sha256(a).hexdigest()
def sources(base):
    heads=base/'six32heads1'
    for root,pins in [(HERE,ORIG),(heads,PINS)]:
        for n,d in pins.items():check(sha((root/n).read_bytes())==d,n)
    sys.path.insert(1,str(heads))
    from grid_stem import load_core
    from six_child import write,read
    p=load_core(base/'hepta_hcsn_leased_stem_v1.npz')
    raw=write(p)
    check(sha(raw.encode())=='592f2fef8a840e2c2495f27b5afcfd4713e21a2a6b7a3373f6ef5f585d0c0087','child')
    kid=read(p,raw)
    heads4={}
    for mode in ('hdiff','ediff'):
        with np.load(heads/(mode+'4.npz'),allow_pickle=False)as z:heads4[mode]=dict(z)
    return kid,heads4
def groups():
    from synth_trial import suite
    from synth_words import VOCAB
    orig=suite()
    def group(seed):
        rng=np.random.default_rng(seed)
        rows=[]
        for style in range(4):
            slots=[]
            for j,v in enumerate(VOCAB):
                n=len(v)
                start=(25*style+j)%n
                slots.append(rng.permutation((start+np.arange(25))%n).tolist())
            rows.extend((style,y)for y in zip(*slots))
        return [rows[k]for k in rng.permutation(len(rows))]
    allsets=[orig]
    for seed in (88109,512471):
        for i in range(50):
            other=group(seed+i)
            if len({y for cases in allsets+[other]for v,y in cases})==100*(1+len(allsets)):
                allsets.append(other);break
    check(len({y for cases in allsets for v,y in cases})==300,'distinct combinations')
    return allsets
def classify(resources,signals):
    from six_field import expand
    from six_curve import decode
    from six_wave import analysis
    kid,models=resources
    raw=[analysis(x.astype(float)/32768.)for x in signals]
    off=np.r_[0,np.cumsum(list(map(len,raw)))]
    bank=expand(kid,np.vstack(raw),off,list(models))
    mask=np.ones(len(signals),dtype=bool)
    return {n:decode(x,off,mask,models[n],.35,1.)for n,x in bank.items()}
def measure(rows,pred,baseline=None):
    from synth_words import VOCAB
    style,y=zip(*rows)
    style=np.asarray(style);y=np.asarray(y)
    ok=pred==y;full=ok.all(axis=1);action=ok[:,[0,1,3,4]].all(axis=1)
    out=dict(full=int(full.sum()),action=int(action.sum()),slots=ok.sum(0).tolist(),
         voices=[ok[style==s].sum(0).tolist()for s in range(4)],confusions={})
    for j,column in enumerate(VOCAB):
        ids,m=np.unique(np.column_stack((y[:,j],pred[:,j]))[~ok[:,j]],axis=0,return_counts=True)
        out['confusions'][j]={column[i]+'>'+column[k]:int(n)for (i,k),n in zip(ids,m)}
    if baseline is not None:
        b=baseline==y
        def pair(x,a):
            return [int((x&~a).sum()),int((~x&a).sum())]
        out.update(delta=dict(full=pair(full,b.all(axis=1)),action=pair(action,b[:,[0,1,3,4]].all(axis=1)),
                    slots=[pair(ok[:,j],b[:,j])for j in range(6)]))
    return out
def summary(resources,rows,renderer,before=None):
    clips=[renderer(y,v)for v,y in rows]
    check(all(x.dtype==np.dtype('<i2')and x.ndim==1 for x in clips),'synth')
    got=classify(resources,clips)
    record={k:measure(rows,z,None if before is None else before[k])for k,z in got.items()}
    record.update(sha=sha(b''.join(x.tobytes()for x in clips)))
    return record,got
