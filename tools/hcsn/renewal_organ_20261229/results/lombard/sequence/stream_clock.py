"""Blind sequence audit. Only synthetic material and published aggregate coefficients."""
import hashlib,json,sys,io,wave
from pathlib import Path
from collections import Counter
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from stream_voice import observe,mutate
def sha(b):return hashlib.sha256(b).hexdigest()
def sources(root):
    if sha((HERE/'STREAM_PLAN_ZH.md').read_bytes())!='19daa30bc57eada6db943d0c079dc11e990cc668525186e8e11fc195a6ba3056':raise ValueError('plan')
    files={'filter.json':'c3a4cc43e00e9d1930f5604e3400c592c87a492c288e863f57442c52cfb36ed4',
        'linear.json':'9566bd04bfb97911ac0412e0d47814f87270f2dcddee45f1835f5e10cbbaa431',
        'grid_linear_reader.py':'9ff3a5de94e7999edaa8c061cf76a65190fcfe0eb76b384a3f07d9021f532540',
        'grid_vocoder.py':'43420a5430b5af9dd5e161b3c003e63d7c446ea5267ae491927e8c905fd6d6cb',
        'grid_voice.py':'4f6a33edea0956fa17f19da18e0b67683dbc52969a325e67871589a939371ee6',
        'grid_envelope.py':'698104bc9cf74403b9932b152a96834a8a6202b21f8ba398824a735b66d05689'}
    for k,s in files.items():
        if sha((root/k).read_bytes())!=s:raise ValueError(k)
    sys.path.insert(0,str(root.resolve()))
    import grid_linear_reader as read,grid_vocoder as make
    w=np.array(json.loads((root/'linear.json').read_bytes())['reader'],dtype='<f4')
    c=np.array(json.loads((root/'filter.json').read_bytes())['coefficients'],dtype='<f4')
    def linear(x):
        scores=read.responses(w,read.represent(x))
        if not np.isfinite(scores).all() or sum(scores==scores.max())!=1:return -1
        return int(np.argmax(scores))
    def synth(i,style,engine=None):return make.edited(c,i,style,engine=engine)
    def full(x):return read.predict(w,make.encode(x))
    return linear,synth,full,files
READERS=('linear','bounds','weak','strict')
NEGATIVE=['reverse','far','near','short','cut','padcut','cut10','repeat_half','repeat_local',
          'advance','delay','duration_80','duration_95','duration_105','duration_120','mute']
def test(root):
    linear,synth,full,files=sources(root)
    conditions=['clean','gain']+NEGATIVE+['noise_%d_%d'%(d,k)for d in [25,15]for k in range(3101,3105)]
    by={};reasons={};z={}
    for style in range(4):
        for i in range(4):
            x=synth(i,style)
            for setting in conditions:
                k=setting.rsplit('_',1)[0]if setting.startswith('noise')else setting
                signal=mutate(x,setting)
                r=observe(signal,linear)
                assert r['linear']==full(signal)
                if 'z'in r:z.setdefault(k,[]).append(r['z'].mean())
                reasons.setdefault(k,Counter())[r['reason']]+=1
                row=by.setdefault(k,{p:Counter()for p in READERS})
                for p in READERS:
                    item=row[p]
                    item['n']+=1
                    item['right_class']+=int(r[p]==i)
                    item['wrong_class']+=int(r[p]>=0 and r[p]!=i)
                    item['accepted']+=int(r[p]>=0)
                    item['rejected']+=int(r[p]<0)
                    item['original_correct_rejected']+=int(r['linear']==i and r[p]<0)
    return dict(protocol=sha((HERE/'STREAM_PLAN_ZH.md').read_bytes()),sources=files,observer=sha((HERE/'stream_voice.py').read_bytes()),
        by=by,reasons=reasons,phase_ranges={k:np.percentile(v,[0,50,100]).tolist()for k,v in z.items()},
        negative_conditions=NEGATIVE,
        full_gate={p:bool(by['clean'][p]['right_class']==16 and all(not by[k][p]['accepted']for k in NEGATIVE))for p in READERS})
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(test(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
