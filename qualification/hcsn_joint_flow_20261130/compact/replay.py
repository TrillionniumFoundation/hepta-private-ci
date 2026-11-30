"""Cold-load the installed heads and score the complete mixed gallery via Pair.img/txt."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import torch
from deploy import HERE,ORIGINAL,load_bilateral
from run import digest

@torch.inference_mode()
def run(root):
    sys.path.insert(0,str(ORIGINAL))
    from fit import scores
    from save_models import load_model
    torch.set_num_threads(1)
    previous=json.loads((HERE/'view_results.json').read_text())
    reference=json.loads((HERE/'bilateral_results.json').read_text())
    pads=[];ids=[];capids=[];owners=[];images=[]
    hashes={}
    for filename,lo in [('cohort.npz',2304),('external_512.npz',0)]:
        file=root/'working'/filename
        hashes[filename]=digest(file)
        expected=(json.loads((root/'working/price-17/seal.json').read_text())['binding']['cohort_sha256']
            if lo else json.loads((root/'direct/external_source.json').read_text())['prepared_sha'])
        assert expected==hashes[filename]
        with np.load(file) as data:
            ok=data['owners']>=lo
            owners.extend((data['owners'][ok]-lo+len(ids)).tolist())
            ids.extend(data['image_ids'][lo:].tolist());capids.extend(data['caption_ids'][ok].tolist())
            pads.append(torch.from_numpy(data['captions'][ok].astype(np.int64)))
            images.append(torch.from_numpy(data['images'][lo:].copy()))
    inputs=torch.cat(images);captions=torch.cat(pads);owners=np.array(owners);rows={}
    for seed in (17,41,73):
        parent=load_model(ORIGINAL/'checkpoints.pt','price',seed);net=load_bilateral(seed)
        def bank(model):
            img=torch.cat([model.img(x) for x in inputs.split(64)])
            txt=torch.cat([model.txt(x) for x in captions.split(64)])
            return img,txt,img@txt.T
        _,_,old=bank(parent);img,txt,new=bank(net)
        seq=np.array([ids.index(i) for i in previous['rows'][str(seed)]['ordered_image_ids']])
        targets=np.array([capids.index(i) for i in previous['rows'][str(seed)]['target_caption_ids']])
        gap=new[seq,targets];others=new[seq].clone();others[torch.arange(len(seq)),targets]=-float('inf')
        old_images=np.setdiff1d(np.arange(len(img)),seq)
        old_captions=np.flatnonzero(~np.isin(owners,seq))
        sc=scores(img.numpy(),txt.numpy(),owners)
        row=dict(strict=int((gap>others.max(1).values).sum()),old_image_flips=int((new[old_images].argmax(1)!=old[old_images].argmax(1)).sum()),
            old_caption_flips=int((new[:,old_captions].argmax(0)!=old[:,old_captions].argmax(0)).sum()),
            bidirectional_r5=float(sc['mean'][1]),i2t_r5=sc['image_to_text'][1],t2i_r5=sc['text_to_image'][1],dimensions=img.shape[1])
        ref=reference['seeds'][str(seed)]['rows']['bilateral']
        row['versus_offline']=dict(strict=row['strict']-ref['views']['native']['strict'],
            old_image_flips=row['old_image_flips']-ref['old_image_flips'],
            old_caption_flips=row['old_caption_flips']-ref['old_caption_flips'],
            bidirectional_r5=row['bidirectional_r5']-ref['bidirectional_r5'])
        assert all(abs(x)<1e-12 for x in row['versus_offline'].values()), row
        assert abs(row['i2t_r5']-ref['i2t_r5'])<1e-12 and abs(row['t2i_r5']-ref['t2i_r5'])<1e-12
        row['accepted_photo_ids']=[ids[i] for i,v in zip(seq,gap>others.max(1).values) if bool(v)]
        row['other_changed_photo_ids']=[ids[i] for i in old_images if int(new[i].argmax())!=int(old[i].argmax())]
        row['other_changed_caption_ids']=[capids[i] for i in old_captions if int(new[:,i].argmax())!=int(old[:,i].argmax())]
        rows[seed]=row
    info=dict(hashes=hashes,rows=rows,images=len(inputs),captions=len(captions),sources={f:digest(HERE/f) for f in ['deploy.py','replay.py']})
    (HERE/'replay.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
    print(json.dumps(rows))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coco_root',type=Path)
    run(p.parse_args().coco_root.resolve())
