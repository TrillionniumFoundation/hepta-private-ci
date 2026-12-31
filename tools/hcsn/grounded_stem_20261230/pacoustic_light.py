"""Audio-only entrypoint. Resolve the pinned vision-independent functions after VM binding."""
from pathlib import Path
from hashlib import sha256
from types import ModuleType,SimpleNamespace
import io,sys,ast
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
PINS={"pacoustic_data":"ba28abbd04c8b0d1e1da595beea7b34a01fffbff7f21228ac6107059d06ed39d","duet_eval":"3d2747a88447b2ad1bd8d2a62e40a574362c0cfbc775692d07a28011e7c16e0b","margin_cell":"7b4604824c21015027e2f05ad96a366e89d460e18b4984661498fcf9e3886e61","optical_cell":"8f6e775dfef26316791ff5d3a48f8c15898523203eb255fd483d8a485f86c7f7"}
def source(n):
    data=(HERE/(n+'.py')).read_bytes()
    if sha256(data).hexdigest()!=PINS[n]:
        raise ValueError(n)
    return data
def select(n,names,**env):
    tree=ast.parse(source(n))
    tree.body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in names]
    if sorted(x.name for x in tree.body)!=sorted(names):
        raise ValueError('source')
    module=ModuleType(n)
    module.__dict__.update(env,np=np)
    exec(compile(tree,n+'.py','exec'),module.__dict__)
    return module
def load_pair():
    import voice_cell,vowel_cell
    duet=select('duet_eval',['decode','read_audio'],io=io,wavfile=wavfile,
        resample_poly=resample_poly,vowel_cell=vowel_cell,digest=lambda b:sha256(b).hexdigest())
    optical=select('optical_cell',['decisions'])
    margin=select('margin_cell',['audio_one','gap'],mc=SimpleNamespace(oc=optical),vc=voice_cell,de=duet)
    if any(n in sys.modules for n in ('duet_eval','margin_cell')):
        raise ValueError('already loaded')
    sys.modules['duet_eval']=duet
    sys.modules['margin_cell']=margin
    return duet.decode
if __name__=='__main__':
    # Substitute only the dependency import. Leave build, observe and the scoring protocol intact.
    text=source('pacoustic_data').decode()
    key='from duet_eval import decode as wav48'
    if text.count(key)!=1:
        raise ValueError('binding')
    env=dict(__file__=str(HERE/'pacoustic_data.py'),__name__='pacoustic_data',load_pair=load_pair)
    exec(compile(text.replace(key,'wav48 = load_pair()'),'pacoustic_data.py','exec'),env)
    print(env['encode'](env['build'](*map(Path,sys.argv[1:]))).decode(),end='')
