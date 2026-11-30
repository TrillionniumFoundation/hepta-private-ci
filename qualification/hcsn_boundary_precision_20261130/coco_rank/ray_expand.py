"""Frozen universal-direction edit, on precisely the same expanded real caption catalogue."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
from edit import HERE,SEEDS,POSITIONS,digest


@torch.inference_mode()
def run(root):
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs,normalize,rank_one
    torch.set_num_threads(1)
    seal=json.loads((HERE/'ray_seal.json').read_text())
    assert seal['heads_sha256']==digest(HERE/'ray_heads.npz')
    archive=np.load(HERE/'ray_heads.npz')
    rows={}
    for seed in SEEDS:
        c=load_inputs(seed,False)
        layer=c['model'].img.readout
        w0=layer.weight.clone()
        keys=c['keys']
        base=layer(keys[:2048]).numpy()@c['text'].numpy().T
        alltxt=[c['text']]
        for fn,lo in [('cohort.npz',2304),('external_512.npz',0)]:
            with np.load(root/'working'/fn) as data:
                toks=torch.as_tensor(data['captions'][data['owners']>=lo].astype(np.int64))
            alltxt.append(torch.cat([c['model'].txt(block) for block in toks.split(64)]))
        t=torch.cat(alltxt).numpy()
        layer.weight.copy_(torch.from_numpy(archive[f's{seed}_ray']))
        sim=normalize(layer(keys[2048+POSITIONS])).numpy()@t.T
        allr=[rank_one(sim[j],np.arange(len(t))==i) for j,i in enumerate(c['targets'])]
        second=sim.copy();second[np.arange(8),c['targets']]=-np.inf
        train=layer(keys[:2048]).numpy()@c['text'].numpy().T
        rows[seed]=dict(recall=np.mean([x[0] for x in allr],axis=0).tolist(),
            scores=sim[np.arange(8),c['targets']].tolist(),
            cosine_gaps=(sim[np.arange(8),c['targets']]-second.max(axis=1)).tolist(),
            expected_ranks=[x[1] for x in allr],train_top1_flips=int(np.sum(train.argmax(1)!=base.argmax(1))))
    (HERE/'ray_expansion.json').write_text(json.dumps(rows,indent=2)+'\n')
    print([(s,r['recall']) for s,r in rows.items()])


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
