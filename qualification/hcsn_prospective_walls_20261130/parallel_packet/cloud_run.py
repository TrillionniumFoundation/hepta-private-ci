"""Build one self-contained, offline GPU replication for the independent RacketSports transfer."""
import base64
import lzma
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).parent
HARNESS='''
if not torch.cuda.is_available():
    raise RuntimeError('allocated worker has no CUDA device')
torch.set_num_threads(1); torch.set_default_dtype(torch.float64)
fixture=json.loads(lzma.decompress(base64.b85decode(BLOB)))
source=fixture['corpus'];device=torch.device('cuda'); k=len(source['classes'])
x=torch.tensor(source['train']['x'],device=device); xt=torch.tensor(source['test']['x'],device=device)
y=torch.tensor(source['train']['y'],device=device); yt=torch.tensor(source['test']['y'],device=device)
target=torch.nn.functional.one_hot(y,k).double(); held_target=torch.nn.functional.one_hot(yt,k).double()
rows=[]; start=time.perf_counter()
for width in (1,8):
    for arm,features in fixture['features'].items():
        f=torch.tensor(features,dtype=x.dtype,device=device)
        row=fit(x,y,target,xt,held_target,width,f)
        row.update(width=width,arm=arm); rows.append(row)
torch.cuda.synchronize()
result=dict(device=torch.cuda.get_device_name(device),torch=torch.__version__,input_device=str(x.device),peak_allocated=torch.cuda.max_memory_allocated(device),rows=rows,seconds=time.perf_counter()-start)
Path('result.json').write_text(json.dumps(result,sort_keys=True)+'\\n')
'''
fixture=json.loads(Path(sys.argv[1]).read_text())
relevant=dict(corpus=fixture['corpora']['RacketSports'],features=fixture['features'])
blob=base64.b85encode(lzma.compress(json.dumps(relevant,separators=(',',':')).encode(),preset=9)).decode()
source=(ROOT/'fit.py').read_text().split("if __name__=='__main__':") [0]
text=source+'\nimport base64,lzma\nBLOB='+repr(blob)+'\n'+HARNESS
out=Path(sys.argv[2]);out.write_text(text);print(out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest())
