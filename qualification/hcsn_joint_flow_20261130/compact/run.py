"""Replay compact edits through frozen COCO HCSN towers, including feature interventions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
import torch
from equity_memory import LocalEquityReadout, equity_table, install_data

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parents[1]/'hcsn_boundary_precision_20261130/coco_rank'
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@torch.inference_mode()
def main(root):
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import SEEDS, POSITIONS, load_inputs, normalize, rank_one
    from fit import scores
    torch.set_num_threads(1)
    began=perf_counter()
    coef,err=equity_table()
    coefficients=torch.tensor(coef,dtype=torch.float32)
    curve_time=perf_counter()-began
    out,weights={},dict(curve=coefficients.numpy())
    rayseal=json.loads((PRIOR/'ray_seal.json').read_text())
    assert digest(PRIOR/'ray_heads.npz')==rayseal['heads_sha256']
    for seed in SEEDS:
        c=load_inputs(seed,False)
        model=c['model'];layer=model.img.readout
        k=c['keys'];q=k[2048+POSITIONS]; raw=c['base_raw'][POSITIONS]
        target=c['text'][c['targets']]
        orig=layer.weight.detach().clone()
        start=perf_counter()
        radius,delta=install_data(k[:2048],q,raw,target)
        write_s=perf_counter()-start
        weights.update({f'centers_{seed}':q.numpy(),f'radii_{seed}':radius.numpy(),f'deltas_{seed}':delta.numpy()})
        panel={'dev':(c['images'][2048:],c['text'],c['own'])}
        train_ids=set(c['ids'].tolist())
        with np.load(root/'working/train_dev.npz') as data:
            train_ids.update(data['image_ids'].tolist())
        for label,fn,lo in [('cohort','cohort.npz',2304),('external','external_512.npz',0)]:
            f=root/'working'/fn
            h=c['seal']['binding']['cohort_sha256'] if lo else json.loads((root/'direct/external_source.json').read_text())['prepared_sha']
            assert digest(f)==h
            with np.load(f) as data:
                ids=set(data['image_ids'][lo:].tolist())
                assert len(ids)==512 and not train_ids&ids
                train_ids.update(ids)
                mask=data['owners']>=lo
                caps=torch.as_tensor(data['captions'][mask].astype('int64'))
                panel[label]=(torch.from_numpy(data['images'][lo:].copy()),
                    torch.cat([model.txt(t) for t in caps.split(64)]),data['owners'][mask]-lo)
        full=torch.cat([p[1] for p in panel.values()]); assert len(full)==6405
        base={}; rows={}
        for name in ['parent','ray','equity','half','square']:
            layer.weight.copy_(orig)
            model.img.readout=layer
            if name=='ray':
                with np.load(PRIOR/'ray_heads.npz') as a:
                    layer.weight.copy_(torch.from_numpy(a[f's{seed}_ray']))
            if name in ('equity','half','square'):
                model.img.readout=LocalEquityReadout(layer,q,radius*(.5 if name=='half' else 1.),
                    delta,coefficients,'square' if name=='square' else 'equity')
            arm=model.img.readout
            active=isinstance(arm,LocalEquityReadout)
            panels={}
            for label,(images,captions,own) in panel.items():
                bank=[]
                handle=arm.register_forward_pre_hook(lambda _, args:bank.append(args[0].detach().clone()))
                vec=torch.cat([model.img(x) for x in images.split(64)])
                handle.remove()
                sim=(vec@captions.T).numpy()
                if name=='parent':base[label]=(vec.clone(),sim.copy())
                oldvec,oldsim=base[label]
                other=np.setdiff1d(np.arange(len(sim)),POSITIONS) if label=='dev' else np.arange(len(sim))
                stat=scores(vec.numpy(),captions.numpy(),own)
                row=dict(i2t_old_flips=int(np.sum(sim[other].argmax(1)!=oldsim[other].argmax(1))),
                    old_embedding_max_abs=float((vec[other]-oldvec[other]).abs().max()),
                    all_t2i_flips=int(np.sum(sim.argmax(0)!=oldsim.argmax(0))),
                    old_queries=len(other),bidirectional_r5=float(stat['mean'][1]))
                if active:
                    row['inside_support_old']=int((arm.gates(torch.cat(bank)[other]).amax(1)>0).sum())
                if label=='dev':
                    e=(vec[POSITIONS]@full.T).numpy()
                    idx=np.arange(len(POSITIONS)); v=e[idx,c['targets']].copy();e[idx,c['targets']]=-np.inf
                    row['expanded_strict_hits']=int(np.sum(v>e.max(1)))
                    sem_i=[];sem_t=[]
                    for j,i in enumerate(POSITIONS):
                        left=np.arange(len(own))!=c['targets'][j]
                        sem_i.append(rank_one(sim[i,left],own[left]==i)[0][1])
                        sem_t.append(np.mean([rank_one(sim[:,a],np.arange(len(sim))==i)[0][1]
                            for a in np.flatnonzero((own==i)&left)]))
                    row['other_captions_i2t_r5']=float(np.mean(sem_i))
                    row['other_captions_t2i_r5']=float(np.mean(sem_t))
                panels[label]=row
            pert={}
            for shrink in (0.,.05,.20,.50):
                buf=[]
                handle=arm.register_forward_pre_hook(lambda _, args:buf.append(args[0].clone()))
                vec=model.img(c['images'][2048+POSITIONS]*(1-shrink))
                handle.remove()
                sim=(vec@c['text'].T).numpy()
                hits=[rank_one(sim[i],np.arange(sim.shape[1])==a)[0][0] for i,a in enumerate(c['targets'])]
                pert[str(shrink)]=dict(r1=float(np.mean(hits)),
                    own_gate_mean=float(arm.gates(buf[0]).diag().mean()) if active else None,
                    any_support=int((arm.gates(buf[0]).max(1).values>0).sum()) if active else None)
            if active:
                assert int((arm.gates(k[:2048]).max(1).values>0).sum())==0
            # Frozen features, cost of the full batched readout alone on this CPU.
            for _ in range(5):arm(k[:256])
            clock=[]
            for _ in range(15):
                start=perf_counter()
                for _ in range(10):arm(k[:256])
                clock.append((perf_counter()-start)/10)
            rows[name]=dict(panels=panels,perturbations=pert,batched_head_seconds_median=float(np.median(clock)))
        out[seed]=dict(parent_sha=c['seal']['selected_sha256'],radii=radius.tolist(),write_seconds=write_s,methods=rows)
    np.savez_compressed(HERE/'compact_weights.npz',**weights)
    data=dict(seeds=out,table_fp64_ref_error=err,table_generation_seconds=curve_time,
        protocol_sha=digest(HERE/'PROTOCOL.md'),table_and_head_sha=digest(HERE/'equity_memory.py'),
        runner_sha=digest(Path(__file__)),weights_sha=digest(HERE/'compact_weights.npz'))
    (HERE/'results.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('coco_root',type=Path)
    main(a.parse_args().coco_root.resolve())
