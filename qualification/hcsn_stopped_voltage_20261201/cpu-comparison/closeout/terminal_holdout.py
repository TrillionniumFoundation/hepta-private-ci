"""Cold replay validation and full WikiText-2 test on the already frozen pair of models."""
from pathlib import Path
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parent
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',HIP_VISIBLE_DEVICES='',CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1')
os.sched_setaffinity(0,{json.loads((ROOT/'machine.json').read_bytes())['cpu']})
import numpy as np
import torch
sys.path.append('/usr/lib/python3/dist-packages')
sys.path.insert(0,str(ROOT/'legacy/scale'))
from scale_model import model_for, score
sys.path.insert(0,str(ROOT/'tree/scale'))
from curve import PANEL
from scale import Port,binary_decode


def sha(data):return hashlib.sha256(data).hexdigest()

def test_bytes(meta):
    rec=meta['test'];name=rec['file'];url='https://www.kaggle.com/api/v1/datasets/download/rohitgr/wikitext/'+name.replace('/','%2F')+'?datasetVersionNumber=1'
    with urllib.request.urlopen(url,timeout=80) as response:r=response.read()
    with zipfile.ZipFile(io.BytesIO(r)) as z: raw=z.read(next(k for k in z.namelist() if k.endswith('wiki.test.raw')))
    assert sha(raw)==rec['raw_sha256'];data=b''.join(l if l.strip() else b'\n' for l in raw.splitlines(keepends=True));assert sha(data)==rec['target_sha256'];return data

def summary(vec):
    return {'bpb':float(vec.mean()),'windows':len(vec),'target_bytes':21*len(vec),'per_window_f64_sha256':sha(vec.astype('<f8').tobytes()),'consecutive_512_window_means':[float(vec[j:j+512].mean()) for j in range(0,len(vec),512)]}

def main():
    assert (ROOT/'COMPLETE.json').is_file();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    test=test_bytes(json.loads((ROOT/'legacy/scale/kaggle-input.json').read_bytes()));valid=(ROOT/'corpus/validation.bin').read_bytes()
    arr=torch.from_numpy(np.frombuffer(test,dtype='u1').copy()).unfold(0,22,21);va=torch.from_numpy(np.frombuffer(valid,dtype='u1').copy()).unfold(0,22,21)[PANEL]
    device=torch.device('cpu');out={}
    with tempfile.TemporaryDirectory(dir=ROOT) as td:
        tmp=Path(td);(tmp/'test.bin').write_bytes(test);(tmp/'valid.bin').write_bytes(valid)
        for seed in (38071,38113,38287):
            st=time.monotonic();base=ROOT/'transformer'/str(seed);j=json.loads((base/f'cpu-transformer-{seed}.json').read_bytes());last=j['step'];model=model_for('transformer',json.loads((ROOT/'legacy/tables.json').read_bytes()))
            model.load_state_dict(torch.load(base/f'deployment-{seed}.pt',map_location='cpu',weights_only=True));v=score(model,va,device);assert v['array_sha256']==j['points'][str(last)]['array_sha256'];test_result=score(model,arr,device,compact=True);del model
            d=ROOT/'direct'/str(seed)/'deployment';m=json.loads((d/'manifest.json').read_bytes());port=Port(json.loads((d/'prices.json').read_bytes()));rows=m['row_count'];walls=np.memmap(d/'walls.bin',mode='r',dtype='<f8',shape=(rows,255));p=np.empty((rows,256),dtype=np.float64)
            for k in range(0,rows,256):p[k:k+256]=binary_decode(port.prob(walls[k:k+256]))
            res={}
            for key,raw in [('valid',valid),('test',test)]:
                idx=tmp/f'{key}.ix';subprocess.run([str(ROOT/'contexts'),'index',str(tmp/f'{key}.bin'),str(d/'keys'),str(idx)],check=True,stdout=subprocess.DEVNULL);ix=np.fromfile(idx,dtype='<u4').reshape(-1,21);target=np.frombuffer(raw,dtype='u1')[1:1+ix.size].reshape(-1,21)
                if key=='valid':ix=ix[PANEL];target=target[PANEL]
                py=p[ix,target];assert np.isfinite(py).all() and py.min()>0;res[key]=summary(-np.log2(py).mean(1))
            assert abs(res['valid']['bpb']-m['physical_validation_bpb'])<5e-11
            out[seed]={'direct_step':m['rung'],'transformer_step':last,'direct_cold_validation':res['valid']['bpb'],'transformer_cold_validation':v['bpb'],'direct_full_test':res['test'],'transformer_full_test':test_result,'fresh_scoring_seconds':time.monotonic()-st}
    print(json.dumps(dict(status='verified',test_canonical_sha256=sha(test),validation_windows=512,test_windows=len(arr),seeds=out)),flush=True)

if __name__=='__main__':main()
