"""Native and second-view direct writes, with exact disjoint support and unseen views."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from equity_memory import LocalEquityReadout,install_data
from run import HERE,digest


def views(x):
    grid=x.reshape(-1,4,4,12)
    horizontal=grid.flip([2]).reshape_as(x)
    return dict(native=x,horizontal=horizontal,
        vertical=grid.flip([1]).reshape_as(x),rot180=grid.flip([1,2]).reshape_as(x),
        blend=(x+horizontal)/2)


def key_bank(tower,data):
    keys=[]
    hook=tower.readout.register_forward_pre_hook(lambda _,args:keys.append(args[0].clone()))
    outputs=torch.cat([tower(chunk) for chunk in data.split(64)])
    hook.remove()
    return torch.cat(keys),outputs


@torch.inference_mode()
def run(root):
    torch.set_num_threads(1)
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs,SEEDS
    from fit import scores
    coefficients=torch.from_numpy(np.load(HERE/'compact_weights.npz')['curve'])
    restored=json.loads((HERE/'results.json').read_text())
    assert restored['weights_sha']==digest(HERE/'compact_weights.npz')
    save,all_rows={},{}
    for seed in SEEDS:
        ctx=load_inputs(seed,False)
        model=ctx['model']; base=model.img.readout
        gallery={}
        full=[]
        previous_images=set(np.load(root/'working/train_dev.npz')['image_ids'].tolist())
        for name,f,lo in [('first','cohort.npz',2304),('second','external_512.npz',0)]:
            path=root/'working'/f
            wanted=ctx['seal']['binding']['cohort_sha256'] if lo else json.loads((root/'direct/external_source.json').read_text())['prepared_sha']
            assert digest(path)==wanted
            with np.load(path) as ar:
                ids=ar['image_ids'][lo:].copy()
                assert len(set(ids.tolist()))==512 and previous_images.isdisjoint(ids)
                previous_images.update(ids.tolist())
                img=torch.from_numpy(ar['images'][lo:].copy())
                ok=ar['owners']>=lo
                owner=ar['owners'][ok]-lo
                capids=ar['caption_ids'][ok]
                tokens=torch.from_numpy(ar['captions'][ok].astype(np.int64))
                docs=torch.cat([model.txt(s) for s in tokens.split(64)])
                keys,vec=key_bank(model.img,img)
                gallery[name]=(ids,img,owner,docs,keys,vec@docs.T,capids)
                full.append(docs)
        full=torch.cat(full)
        ids,img,own,txt,keys,_,capids=gallery['first']
        seq=sorted(range(len(ids)),key=lambda i:hashlib.sha256(f'hepta-view-1130:{ids[i]}'.encode()).digest())[:128]
        target=np.array([np.flatnonzero(own==i)[np.argmin(capids[own==i])] for i in seq])
        input_views=views(img[seq])
        key_views={name:key_bank(model.img,x)[0] for name,x in input_views.items()}
        records=[]
        for n in (8,32,128):
            for policy in ('parent','one','two'):
                start=perf_counter()
                centers=key_views['native'][:n]
                enrolled=target[:n]
                if policy=='two':
                    centers=torch.cat([centers,key_views['horizontal'][:n]])
                    enrolled=np.tile(enrolled,2)
                if policy=='parent':
                    head=base
                else:
                    radius,residual=install_data(ctx['keys'][:2048],centers,base(centers),txt[enrolled])
                    head=LocalEquityReadout(base,centers,radius,residual,coefficients,'equity')
                    if n==128:
                        save.update({f'{seed}_{policy}_centers':centers.numpy(),
                            f'{seed}_{policy}_radii':radius.numpy(),f'{seed}_{policy}_residual':residual.numpy()})
                seconds=perf_counter()-start
                outcomes={}
                for name,q in key_views.items():
                    raw=head(q[:n])
                    sim=torch.nn.functional.normalize(raw)@full.T
                    top=sim[torch.arange(n),target[:n]].clone()
                    sim[torch.arange(n),target[:n]]=-float('inf')
                    outcomes[name]=int((top>sim.max(1).values).sum())
                panel_out={}
                model.img.readout=head
                for name,(_,xx,owner,docs,k,orig,_) in gallery.items():
                    vec=torch.cat([model.img(chunk) for chunk in xx.split(64)])
                    replay=torch.nn.functional.normalize(head(k))
                    assert (vec-replay).abs().max()<1e-5
                    sim=vec@docs.T
                    old=np.setdiff1d(np.arange(len(xx)),seq[:n]) if name=='first' else np.arange(len(xx))
                    values=scores(vec.numpy(),docs.numpy(),owner)
                    panel_out[name]=dict(old_queries=len(old),
                        old_image_choice_flips=int((sim[old].argmax(1)!=orig[old].argmax(1)).sum()),
                        old_images_touched=int((head.gates(k[old]).abs().max(1).values>0).sum()) if policy!='parent' else 0,
                        captions=len(docs),caption_choice_flips=int((sim.argmax(0)!=orig.argmax(0)).sum()),
                        bidirectional_r5=float(values['mean'][1]))
                model.img.readout=base
                records.append(dict(requests=n,policy=policy,slots=len(centers) if policy!='parent' else 0,
                    write_seconds=seconds,strict_target_hits=outcomes,galleries=panel_out))
                print(seed,n,policy,outcomes,flush=True)
        all_rows[seed]=dict(ordered_image_ids=ids[seq].tolist(),target_caption_ids=capids[target].tolist(),
            candidate_captions=len(full),checkpoint_sha=ctx['seal']['selected_sha256'],records=records)
    np.savez_compressed(HERE/'view_weights.npz',**save)
    log=dict(rows=all_rows,protocol_sha=digest(HERE/'VIEW_PROTOCOL.md'),code_sha=digest(Path(__file__)),
        compact_code_sha=digest(HERE/'equity_memory.py'),weights_sha=digest(HERE/'view_weights.npz'))
    (HERE/'view_results.json').write_text(json.dumps(log,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coco_root',type=Path)
    run(p.parse_args().coco_root.resolve())
