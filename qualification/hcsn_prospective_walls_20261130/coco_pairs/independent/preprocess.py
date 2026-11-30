"""Adversarial TRAIN/DEV isolation using only images and captions generated in memory."""
import argparse
from contextlib import redirect_stdout
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import numpy as np
from PIL import Image

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();sys.path.insert(0,str(a.source.resolve()));import inputs
    ids=sorted(range(10010,12826),key=lambda i:hashlib.sha256(f'hcsn-coco-037661:{i}'.encode()).digest())
    ordinal={k:j for j,k in enumerate(ids)}
    def rgb(code):
        img=np.zeros((64,64,3),dtype=np.uint8)
        img[:,:,0]=(np.arange(64)[None,:]+code)%256
        img[:,:,1]=code
        img[:,:,2]=(np.arange(64)[:,None]+2*code)%256
        f=BytesIO();Image.fromarray(img).save(f,'PNG');return f.getvalue()
    # pixels and tokens are modified only for the last 512 synthetic owners.
    palette=[rgb(10+9*v) for v in range(25)]
    def extract(path,held_variant):
        content={'images':[{'id':i} for i in reversed(ids)],'annotations':[]}
        cid=0
        for j,i in enumerate(ids):
            token='a trainword' if j<2048 else ('the separate_devword' if j<2304 else ('held_a_sentinel' if not held_variant else 'mouse alternate b'))
            for _ in range(1+int(j%11==0)):
                cid+=1;content['annotations'].append(dict(id=cid,image_id=i,caption=token))
        def fake_fetch(url,*_):
            i=int(url.split('/')[-1].split('.')[0]);j=ordinal[i]
            return palette[(j%12 if j<2304 or not held_variant else 12+j%12)]
        raw=json.dumps(content).encode()
        path.mkdir()
        with patch.object(inputs,'ROOT',path),patch.object(inputs,'annotations',lambda:raw),patch.object(inputs,'fetch',fake_fetch),redirect_stdout(StringIO()):
            inputs.extract()
        cohort=path/'working/cohort.npz'
        with np.load(cohort) as data:
            owners=data['owners'];image=data['images'];c=data['captions'];stored=data['image_ids']
        assert np.array_equal(stored,ids) and len(set(stored))==2816 and np.all(np.diff(owners)>=0)
        assert c.shape[1]==24 and (c>0).any(1).all() and np.all(c[owners>=2304][:,0]==1)
        ref=path/'working/train_dev.npz'
        if ref.exists():
            with np.load(ref) as v:assert np.max(v['owners'])<=2303 and np.array_equal(v['images'],image[:2304])
        return image[:2304],c[owners<2304],owners[owners<2304],image[2304:],dict(train_dev_file=ref.exists())
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
        r=Path(d);a0,c0,o0,t0,info=extract(r/'first',False);a1,c1,o1,t1,_=extract(r/'second',True)
    assert np.array_equal(a0,a1) and np.array_equal(c0,c1) and np.array_equal(o0,o1) and not np.array_equal(t0,t1)
    # For a constant 16x16 patch, all within-patch spreads and adjacent absolute differences are zero.
    tile=np.zeros((64,64,3),np.uint8)
    for y in range(4):
        for x in range(4):tile[y*16:(y+1)*16,x*16:(x+1)*16]=[16*y+x,40+3*x+y,250-8*y-2*x]
    z=BytesIO();Image.fromarray(tile).save(z,'PNG');s=inputs.patches(z.getvalue())
    expect=tile[::16,::16].reshape(16,3).astype(float)/255;err=float(abs(s[:,:3]-expect).max())
    assert err<4e-6 and abs(s[:,3:]).max()<4e-6
    a.out.write_text(json.dumps(dict(synthetic_images=2816,runs=2,train_dev_patch_and_token_arrays_exact=True,
        held_pixels_changed=True,zero_off_grid_patch_statistics_error=float(abs(s[:,3:]).max()),patch_means_error=err,**info),indent=2)+'\n')
if __name__=='__main__':main()
