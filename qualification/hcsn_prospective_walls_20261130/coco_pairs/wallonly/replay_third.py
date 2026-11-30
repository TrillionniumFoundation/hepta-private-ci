"""Replay the third gallery from archived parameter-only models with another ranking routine."""
from io import BytesIO
import hashlib
import json
from zipfile import ZipFile
import numpy as np
import torch
from net import ROOT,WallPair
from seal import HERE,WORK,read,sha
from weights import tensor_signature
from evaluate import metrics
from fit import scores


@torch.inference_mode()
def main():
    official=read(HERE/'results.json');seal=read(HERE/'training-seal.json')['selections']
    original=np.load(HERE/'third-per-image.npz');data=np.load(WORK/'third_512.npz')
    img=torch.from_numpy(data['images']);txt=torch.as_tensor(data['captions'].astype(np.int64));own=data['owners']
    errors={};rec=[]
    with ZipFile(HERE/'selected-weights.zip') as zipfile:
        merged=json.loads(zipfile.read('manifest.json'))
        for k,entry in seal.items():
            m=WallPair(entry['arm'],2048,read(ROOT/'quotes.json')).eval()
            blob=zipfile.read(k+'.pt')
            assert hashlib.sha256(blob).hexdigest()==merged[k]['parameter_file_sha256']
            restored={**dict(m.named_buffers()),**torch.load(BytesIO(blob),weights_only=True)}
            assert tensor_signature(restored)==entry['selected_tensor_sha256']
            m.load_state_dict(restored)
            a,b=metrics(m,img,txt)
            truth=scores(a,b,own)
            rows=truth.pop('per_image')
            err=max(abs(np.asarray(v)-official['rows']['third'][k][j]).max() for j,v in truth.items())
            img_error=abs(rows-original[k]).max()
            assert max(err,img_error)<2e-12
            errors[k]=dict(aggregate=float(err),per_image=float(img_error));rec.append(k)
    # Independently implement the bootstrap with counts of occurrences instead of a gathered score array.
    draws=np.random.default_rng(44091).integers(0,512,size=(5000,512))
    matrix=np.stack([np.bincount(ix,minlength=512) for ix in draws])/512
    max_interval=0.
    for ctrl in ('no_put','constant'):
        delta=sum(original[f'full-{s}']-original[f'{ctrl}-{s}'] for s in (17,41,73))/3
        ci=np.quantile(matrix@delta,[.025,.975],axis=0).T
        max_interval=max(max_interval,float(abs(ci-official['paired']['third'][ctrl]['interval']).max()))
    assert max_interval<2e-12
    out=dict(portable_models=len(rec),gallery_images=len(img),gallery_captions=len(txt),errors=errors,
             independent_signed_pair_bootstrap_error=max_interval,portable_bundle_sha256=sha(HERE/'selected-weights.zip'),
             official_sha256=sha(HERE/'results.json'))
    (HERE/'third-replay.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':torch.set_num_threads(1);main()
