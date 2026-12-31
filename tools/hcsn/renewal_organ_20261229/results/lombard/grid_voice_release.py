"""One optional, post-hoc /d/ release edit. Never changes grid_voice.py or its defaults."""
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
from hashlib import sha256
HERE=Path(__file__).resolve().parent
def voice(edited):
    if type(edited) is not bool:raise ValueError('version')
    src=HERE/'grid_voice.py'
    if sha256(src.read_bytes()).hexdigest()!='4f6a33edea0956fa17f19da18e0b67683dbc52969a325e67871589a939371ee6':raise ValueError('parent')
    spec=spec_from_file_location('local_voice',src)
    model=module_from_spec(spec);spec.loader.exec_module(model)
    if edited:
        # Take 15 ms from /ɛ/, redistribute into pre-release and release. Keep voiced closure.
        model.PHONE.update(
            dx=model._p(275,1770,2530,.135,n=.66,breath=.009),
            db=model._p(271,1770,2575,.10,air=.343,mid=4040,band=1890,breath=.042,width=1.42))
        red=(('quiet',2),('ro',5),('r',10),('re',6),('eh',26),('ed',6),('dx',12),('db',3),('quiet',10))
        model.SCORES=(*model.SCORES[:2],red,model.SCORES[3])
    return model

def compare(root,deps):
    import sys, tempfile
    sys.path.insert(0,str(HERE))
    from grid_voice_check import Audit,build,sha
    from grid_voice_audit import evidence
    from grid_voice_lpc import diagnose
    from collections import Counter
    import numpy as np
    with tempfile.TemporaryDirectory()as td:a,b,p=build(root,deps,Path(td))
    check=Audit(a,b)
    base,edited,back=voice(False),voice(True),voice(False)
    assert base.SCORES==back.SCORES and base.PHONE==back.PHONE
    count=Counter();parts=[]
    controls={'direct':{},'30dB':{},'15dB':{},'5dB':{}}
    for style in range(4):
        for i in range(4):
            x,y,z=(m.wav(i,style)for m in (base,edited,back))
            assert y==edited.wav(i,style,engine=check)
            assert x==z and (x!=y)==(i==2)
            count['back_equal']+=1;count['changed']+=int(x!=y);parts.append(y)
            if i!=2:continue
            for name,source in [('base',base),('edit',edited)]:
                t=source.pcm(i,style).astype(float)
                for level in (None,30,15,5):
                    record=controls['direct'if level is None else str(level)+'dB'].setdefault(name,Counter())
                    for seed in range(1 if level is None else 5):
                        r=t.copy()
                        if level is not None:
                            v=np.random.default_rng(seed).standard_normal(len(r))
                            r=np.clip(np.rint(r+v*(np.linalg.norm(r)/np.linalg.norm(v)*10**(-level/20))),-32768,32767)
                        e,j=evidence(r)
                        record['n']+=1;record[e]+=1;record['correct']+=int(j==i)
                        record['lpc_correct']+=int(diagnose(r.copy())[0]==i)
    return dict(post_hoc=True,new_candidates=1,unchanged_other_words=True,counts=count,
        hia_steps=check.count,elf=p['elf'],sha256=sha(b''.join(parts)),red_controls=controls)
if __name__=='__main__':
    import sys,json
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(compare(*sys.argv[1:]),sort_keys=True,indent=1))
