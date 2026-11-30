"""Re-bin the same eight raw official sensor recordings and certify 25 ms agreement."""
import hashlib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile
import h5py
import numpy as np

root=Path(sys.argv[1]);table=Path(sys.argv[2]);p=np.load(root/'panels.npz');idx=p['train_ids'];speakers=p['train_speaker']
keep=np.array([np.flatnonzero(speakers==s)[np.argmin(idx[speakers==s])] for s in np.unique(speakers)[:8]])
ids=idx[keep];y=p['train_label'][keep];events=[]
out={'recording_ids':ids,'speaker':speakers[keep],'labels':y}
with h5py.File(root/'shd_train.h5','r') as f:
    for i in ids:events.append((f['spikes/times'][int(i)].astype(float),f['spikes/units'][int(i)].astype(int)))
for freq in [40,200,1000,2000]:
    length=6*freq//5
    c=np.stack([np.bincount(20*np.minimum((t*freq).astype(int),length-1)+u//35,minlength=length*20).reshape(length,20) for t,u in events])
    assert np.all(c.sum((1,2))==np.array([len(t) for t,u in events]))
    assert c.max()<65536
    out[str(length)]=c.astype(np.uint16)
assert np.array_equal(out['48'],p['train_counts'][keep])
train=np.log1p(p['train_counts'].astype(float));out['input_mu']=train.mean((0,1));out['input_sd']=np.maximum(train.std((0,1)),.05)
with ZipFile(root/'tangent_prices_direct_weights.zip') as z:
    s=np.load(io.BytesIO(z.read('direct_0.npz')))
    for k in s:out[k]=s[k]
tab=json.loads(table.read_text());out['kernel']=np.asarray(tab['table']);out['obs']=np.asarray(tab['features'][0])
path=root/'stream_memory_capsule.npz';np.savez_compressed(path,**out)
meta={'capsule_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'speakers':speakers[keep].tolist(),'indices':ids.tolist(),'events':[len(t) for t,u in events],
      'recording_original_times_max':[t.max() for t,u in events],'official_hashes':json.loads((root/'preparation.json').read_text())['train']['archive_sha256']}
(root/'stream_memory_preparation.json').write_text(json.dumps(meta,indent=2)+'\n')
print(meta)
