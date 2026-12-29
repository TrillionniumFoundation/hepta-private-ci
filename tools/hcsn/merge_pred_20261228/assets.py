"""Read frozen HCSN checkpoints and HIA patches. Produce only temporary in-process test inputs."""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys

for env in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[env]='1'
import numpy as np

ROOT=Path(os.environ.get('MERGE_PRED_REPO',Path(__file__).resolve().parents[3])).resolve()
QR=Path(os.environ.get('MERGE_PRED_QR',ROOT/'tools/parameter_field')).resolve()
MAIN='b075c7ea4dfb2443656cb98576c0a12e247e7a59'
TOOLS=ROOT/'tools/hcsn'
RESEARCH=ROOT/'research'
PREVIOUS=RESEARCH/'hcsn_owner_pft_20261228'
PFT=TOOLS/'owner_pft_20261228'
WIDE=TOOLS/'owner_wideplus_20261228'
U=1<<24
SIZES={'0.1B':(1024,'WIDE','2d5e6aa8ff81f70836f27eb11196b03580fd6919a6c95a9d8b2145073363d304'),
       '0.5B':(2048,'HALF','ed47072302cd60b29e0653383e5d98cf189ba3929f310dd1a305854bfe4bef8e'),
       '1B':(2560,'ONE','bc832b153b886736777a77afe7650850397ed1ba0b83735593094b1dda202f0f')}
MERGE='a57f6dfbc3ab9e6a74a10dbd9d17912e7efb910b56ff8ab34f23b163f355e3f8'
DIRECT='9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487'
ORIGINAL='8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'


def require(ok,why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def read(path,pin):
    blob=path.read_bytes()
    require(digest(blob)==pin,path.name)
    return blob


def module(path,pin):
    read(path,pin)
    spec=importlib.util.spec_from_file_location('qr_'+path.stem,path)
    m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m
    spec.loader.exec_module(m)
    return m


def original():
    return json.loads(read(RESEARCH/'hcsn_owner_tick_20261228/native.json',ORIGINAL))


def reference(size):
    _,name,pin=SIZES[size]
    return json.loads(read(RESEARCH/'hcsn_owner_wideplus_20261228'/(name+'_FULL.json'),pin))


def held():
    return json.loads(read(PREVIOUS/'PHYSICAL.json','817300a013e4d7c6ccbdcbb8a620d6f8736b4973064991573b24ca37476b727a'))


def extract(models,supplement,patches,out):
    sys.path[:0]=[str(WIDE),str(PFT)]
    os.environ['WIDEPLUS_REPO']=str(ROOT)
    read(PFT/'field.py','6ef33fd48bfd016fcf328f5ac02e39053c83c207527bf695dcf65e6aa5dc2a89')
    capture=module(PFT/'capture.py','438f878a77582ccc111ad6af72def72e1cc995fcc882e3549b247d80e0aaa467')
    read(WIDE/'state.c','2c5031d12f462958bf92eecab94dee83080699f16ccd7c00d3c56acfc4ac06eb')
    read(TOOLS/'owner_wal_20261228/archive.py','690708e545f2301c01ac24a6775b27e386a4d79101ce1ece6c109af9a636e044')
    read(TOOLS/'owner_wal_20261228/oracle.py','c9a56c534691d97f08ec637c5cdec7ba3dbb8aa884c98d6a85903edf769052a1')
    whole=module(WIDE/'whole.py','6cc8a3cc32c7eb9309aa4c3821b4312a03c1c694123691e465150f6d13bdfea4')
    require(whole.REPO==ROOT,'wrong previous root')
    require(capture.capture(ROOT,models,supplement,patches)==held(),'parameter stream')
    panel=json.loads(read(RESEARCH/'hcsn_brier_guard_20261228/reserve/panel.json',
                         'd211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771'))
    features=list(whole.features(panel[0]['y']))
    for rec in original()['results']:
        size=rec['size']
        d=SIZES[size][0]
        state=reference(size)
        logits=whole.physical(models,size)
        qheads=whole.channels(logits,d)
        hu,frames=whole.trajectory(size,models,supplement,features)
        require(hu.shape==(16,d) and digest(hu.tobytes())==state['hidden_q24'],'hidden')
        require(digest(frames.tobytes())==state['state_sha256'],'recurrent state')
        del frames
        original_scores=np.asarray([whole.project(qheads,h.tolist()) for h in hu],'<i8')
        require(digest(original_scores.tobytes())==state['logits_q24'],'all seven readouts')
        slab=np.frombuffer(logits,dtype='<f4').reshape(7,4*(d+1))[2]
        pred=np.column_stack([slab[:-4].reshape(4,d),slab[-4:]])
        rows=np.stack([np.frombuffer(read(patches/f"{size}.s{x['successes']}.f32",x['patch']),dtype='<f4')
                       for x in rec['rows']])
        require(pred.shape==(4,d+1) and rows.shape==(5,d+1),'readout layout')
        with (out/(size+'.npz')).open('xb') as f:
            np.savez(f,h=hu,w=pred,rows=rows,observed=original_scores[:,8:12])
        print(f'{size} {state["words"]} recurrent words and {original_scores.size} Q24 logits matched',file=sys.stderr,flush=True)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    for k in ['models','supplement','patches','scratch']:
        args.add_argument(k,type=Path)
    a=args.parse_args()
    extract(a.models,a.supplement,a.patches,a.scratch)
