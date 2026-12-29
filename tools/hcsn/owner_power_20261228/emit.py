"""Generate one isolated Linux supervisor job from the pinned 0.1B bridge."""
import base64
import os
from pathlib import Path
import sys
import zlib
from hashlib import sha256

HERE=Path(__file__).resolve().parent
REPO=Path(os.environ.get('WIDEPLUS_REPO',HERE.parents[2])).resolve()
PLUS=Path(os.environ.get('POWER_PLUS',REPO/'tools/hcsn/owner_wideplus_20261228')).resolve()
sys.path.insert(0,str(PLUS))
from pack import formulate,suffix,replace_once


def program(models):
    src,ns,_=formulate('0.1B',models)
    if sha256(suffix(src,'0.1B')).hexdigest()!='c1826be2178e78b762bdf4c93a45ac2166ad2eda3ce20cafe87e723482182443':
        raise ValueError('predecessor')
    old=ns['guard']
    new=replace_once(old,'        loop {std::thread::park();}',(HERE/'orphan.rs').read_text().strip('\n'))
    src=replace_once(src,'guard='+repr(old),'guard='+repr(new))
    src=replace_once(src,'pass_fds=(self.fd,),stdin=', 'pass_fds=(self.fd,self.lock),stdin=')
    a=src.index('                    proc.kill()')
    b=src.index("                elif not line.startswith('compute '):",a)
    src=src[:a]+'                    pause_supervisor(self,proc,mode,forwards,finished)\n'+src[b:]
    src=src[:src.index('def bridge_trial(')]+'\n'
    result='\n'.join([src,(HERE/'cold.py').read_text(),(HERE/'runner.py').read_text()])
    compile(result,'isolated offline controller','exec')
    return result


def portable(models):
    raw=base64.b64encode(zlib.compress(program(models).encode(),9)).decode()
    return ('''
import base64 as _b64, zlib as _z
_power={k:globals()[k] for k in ('roots','pins','provided','files','materialize','cargo','variants')}
_power['helpers']={k:globals()[k] for k in ('basis','prepare','panel_input','quant','SIZES','dig')}
_power['portable']=_z.decompress(_b64.b64decode('''+repr(raw)+'''))
exec(_power['portable'],_power)
_power['isolated']('0.1B',_power['variants'],_power['power_run'],_power['helpers'])
''').encode()


if __name__=='__main__':
    raw=portable(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('xb') as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest())
