"""Allow overlapping views of one request and measure the reverse-retrieval cost."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from equity_memory import LocalEquityReadout
from run import HERE,digest
from views import views,key_bank


class ViewUnion(nn.Module):
    def __init__(self,base,centers,radius,targets,curve,kind):
        super().__init__()
        self.cells=LocalEquityReadout(base,centers,radius,torch.empty(0),curve,kind)
        self.register_buffer('directions',targets)

    def gates(self,key):
        g=self.cells.gates(key).reshape(len(key),-1,len(self.directions))
        # Group members may overlap, distinct requests have mutually disjoint balls.
        return 1-(1-g).prod(1)

    def forward(self,key):
        y=self.cells.parent(key);g=self.gates(key)
        return (1-g.sum(1,keepdim=True))*y+y.norm(dim=-1,keepdim=True)*(g@self.directions)


@torch.inference_mode()
def run(root):
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs,SEEDS
    from fit import scores
    torch.set_num_threads(1)
    previous=json.loads((HERE/'view_results.json').read_text())
    assert previous['code_sha']==digest(HERE/'views.py')
    curve=torch.from_numpy(np.load(HERE/'compact_weights.npz')['curve'])
    out={};saved={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False);model=ctx['model'];base=model.img.readout
        images=[]; ids=[];texts=[];owners=[];capids=[]
        for f,lo in [('cohort.npz',2304),('external_512.npz',0)]:
            p=root/'working'/f
            ref=ctx['seal']['binding']['cohort_sha256'] if lo else json.loads((root/'direct/external_source.json').read_text())['prepared_sha']
            assert digest(p)==ref
            with np.load(p) as a:
                mask=a['owners']>=lo
                owners.append(a['owners'][mask]-lo+sum(map(len,images)))
                images.append(torch.from_numpy(a['images'][lo:].copy()))
                ids.extend(map(int,a['image_ids'][lo:]))
                toks=torch.from_numpy(a['captions'][mask].astype(np.int64))
                texts.append(torch.cat([model.txt(t) for t in toks.split(64)]))
                capids.extend(map(int,a['caption_ids'][mask]))
        owners=np.concatenate(owners);full=torch.cat(texts)
        seq=np.array([ids.index(i) for i in previous['rows'][str(seed)]['ordered_image_ids']]);n=len(seq)
        target=np.array([capids.index(i) for i in previous['rows'][str(seed)]['target_caption_ids']])
        inputs=views(images[0][seq])
        inputs['shuffled']=inputs['native'][:,np.random.default_rng(119).permutation(16)]
        feat={q:key_bank(model.img,x)[0] for q,x in inputs.items()}
        all_img=torch.cat(images);keys,original=key_bank(model.img,all_img)
        orig=original@full.T
        dirs=full[target]
        base_old=orig.argmax(0).numpy()
        unenrolled=np.setdiff1d(np.arange(len(keys)),seq)
        caption_old=~np.isin(owners,seq)
        rows={}
        for method,tag in [('one','equity'),('union','equity'),('union_square','square')]:
            centers=feat['native'] if method=='one' else torch.cat([feat['native'],feat['horizontal']])
            owner=torch.arange(n).repeat(len(centers)//n)
            dist=torch.cdist(centers,centers,compute_mode='donot_use_mm_for_euclid_dist')
            dist.masked_fill_(owner[:,None]==owner[None,:],float('inf'))
            to_train=torch.cdist(centers,ctx['keys'][:2048],compute_mode='donot_use_mm_for_euclid_dist')
            radius=torch.minimum(.95*to_train.min(1).values,.49*dist.min(1).values)
            if not bool((radius>0).all()):raise ValueError('conflicting or protected duplicate')
            head=ViewUnion(base,centers,radius,dirs,curve,tag)
            assert not head.gates(ctx['keys'][:2048]).any()
            if method=='union':
                saved.update({f'{seed}_center':centers.numpy(),f'{seed}_radius':radius.numpy(),f'{seed}_dir':dirs.numpy()})
            tests={}
            for name,q in feat.items():
                vec=torch.nn.functional.normalize(head(q))
                sim=vec@full.T
                matched=sim[torch.arange(n),target].clone()
                sim[torch.arange(n),target]=-float('inf')
                gap=matched-sim.max(1).values
                failures=np.flatnonzero(gap.numpy()<=0)
                rivals=sim.argmax(1)
                same=torch.all(full[rivals]==dirs,dim=1).numpy()
                tests[name]=dict(strict=int((gap>0).sum()),near_or_strict=int((gap>=-2e-6).sum()),
                    ties_identical_encoded_captions=int(same[failures].sum()),
                    minimum_cosine_gap=float(gap.min()),mean_gate_self=float(head.gates(q)[torch.arange(n),torch.arange(n)].mean()))
            model.img.readout=head
            actual=torch.cat([model.img(t) for t in all_img.split(64)])
            model.img.readout=base
            sim=actual@full.T
            # Compare old captions with frozen old top image against all exact target rays.
            cand=(dirs@full.T).amax(0).numpy()
            oldscore=orig.amax(0).numpy()
            before_is_unchanged=(original[base_old]-actual[base_old]).abs().amax(1).numpy()==0
            eligible=caption_old & (~np.isin(base_old,seq)) & before_is_unchanged
            newtop=sim.argmax(0).numpy()
            forced=eligible & (cand>oldscore+2e-6)
            assert np.all(newtop[forced]!=base_old[forced])
            stable=(actual-original).abs().amax(1).numpy()==0
            rows[method]=dict(views=tests,radius_median=float(radius.median()),
                old_image_count=len(unenrolled),old_image_top1_changes=int((orig[unenrolled].argmax(1)!=sim[unenrolled].argmax(1)).sum()),
                old_images_with_bitwise_identical_embeddings=int(stable[unenrolled].sum()),
                overlap_views_at_own_centers=int((head.cells.gates(centers)>0).sum(1).gt(1).sum()),
                old_captions=int(caption_old.sum()),old_captions_with_unchanged_old_winner=int(eligible.sum()),
                inevitable_reverse_changes=int(forced.sum()),actual_reverse_changes_old_captions=int(np.sum(caption_old&(newtop!=base_old))),
                combined_r5=float(scores(actual.numpy(),full.numpy(),owners)['mean'][1]))
        out[seed]=rows
    np.savez_compressed(HERE/'group_weights.npz',**saved)
    (HERE/'group_results.json').write_text(json.dumps(dict(rows=out,weights_sha=digest(HERE/'group_weights.npz'),
        source_sha=digest(Path(__file__)),protocol_sha=digest(HERE/'GROUP_PROTOCOL.md'),
        views_sha=digest(HERE/'view_results.json')),indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('coco_root',type=Path)
    run(a.parse_args().coco_root.resolve())
