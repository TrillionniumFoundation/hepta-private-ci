"""Build a compact blind input packet or independently replay the held scores from it."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import torch
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits
from study import HERE,SEEDS,document_codes,gate,lexical_active,npread,semantic_hits,sha,subsample


@torch.inference_mode()
def pack(root,compact):
    from deploy import load_bilateral
    from views import key_bank
    p1=npread(root/"working/cohort.npz");p2=npread(root/"working/external_512.npz")
    first=subsample(p1,np.arange(2304,len(p1["images"])));second=subsample(p2,np.arange(len(p2["images"])))
    images=torch.cat((first["img"],second["img"]));tokens=np.concatenate((first["tok"],second["tok"]))
    ids=first["ids"].tolist()+second["ids"].tolist();caps=first["capids"].tolist()+second["capids"].tolist()
    supplied=json.loads((compact/"view_results.json").read_text())["rows"]
    base=supplied[str(SEEDS[0])]
    req=[ids.index(i) for i in base["ordered_image_ids"]];target=[caps.index(i) for i in base["target_caption_ids"]]
    arr={"request_indices":np.asarray(req),"supplied_caption_indices":np.asarray(target),
         "image_ids":np.asarray(ids),"caption_ids":np.asarray(caps),"padded_tokens":tokens.astype(np.int16)}
    for seed in SEEDS:
        assert base["ordered_image_ids"]==supplied[str(seed)]["ordered_image_ids"]
        assert base["target_caption_ids"]==supplied[str(seed)]["target_caption_ids"]
        net=load_bilateral(seed);keys,_=key_bank(net.img,images)
        arr[f"image_readout_keys_{seed}"]=keys.numpy()
    # Scoring ground truth is stored separately and is loaded only after inference.
    out=HERE/"blind_gallery_inputs.npz";labels=HERE/"held_owners.npz"
    np.savez_compressed(out,**arr)
    np.savez_compressed(labels,owner=np.r_[first["owner"],len(first["ids"])+second["owner"]].astype(np.int16))
    parent=compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs"
    manifests={"packet_sha":sha(out),"owners_sha":sha(labels),"sources":{
               name:sha(root/"working"/name) for name in ("cohort.npz","external_512.npz")},
               "base_checkpoint_sha":sha(parent/"checkpoints.pt"),"required_compact_artifacts":{
               n:sha(compact/n) for n in ("group_weights.npz","compact_weights.npz","bilateral_weights.npz",
                "bilateral_results.json","results.json","view_results.json")}}
    (HERE/"packet_binding.json").write_text(json.dumps(manifests,indent=2)+"\n")


@torch.inference_mode()
def replay(compact):
    from deploy import load_bilateral
    binding=json.loads((HERE/"packet_binding.json").read_text())
    assert sha(HERE/"blind_gallery_inputs.npz")==binding["packet_sha"]
    for n,v in binding["required_compact_artifacts"].items(): assert sha(compact/n)==v
    parent=compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs"
    assert sha(parent/"checkpoints.pt")==binding["base_checkpoint_sha"]
    # Reconstruct predictions using no candidate-to-image associations.
    data=npread(HERE/"blind_gallery_inputs.npz");state=npread(HERE/"semantic_state.npz")
    calibration=json.loads((HERE/"local_calibration_seal.json").read_text())
    prev=json.loads((HERE/"calibration_seal.json").read_text())
    assert prev["semantic_state_sha"]==sha(HERE/"semantic_state.npz")
    assert calibration["parent_seal"]==sha(HERE/"calibration_seal.json")
    seq=data["request_indices"];target=data["supplied_caption_indices"];tokens=data["padded_tokens"].astype(np.int64)
    coeff=npread(compact/"compact_weights.npz")["curve"]
    lex,z=document_codes(tokens,state["idf"],state["svd"])
    cos=(lex[target]@lex.T).toarray();allowed=lexical_active(tokens,tokens[target])
    out={}
    for seed in SEEDS:
        net=load_bilateral(seed);read=net.img.readout
        keys=torch.from_numpy(data[f"image_readout_keys_{seed}"])
        imgs=torch.cat([torch.nn.functional.normalize(read(k)) for k in keys.split(64)])
        txt=torch.cat([net.txt(t) for t in torch.from_numpy(tokens).split(64)])
        baseline=(imgs@txt.T).numpy()
        g=(read.cells.gates(keys)*((read.assignment@read.enabled.float())>0)).numpy()
        live=np.flatnonzero(g.max(1)>0);ident=g[live].argmax(1)
        assert ((g[live]>0).sum(1)==1).all()
        v=torch.nn.functional.normalize(read.cells.cells.parent(keys[seq])).numpy()
        vis=normalize(np.c_[v,np.ones(len(v))]@state[f"reg{seed}"])
        weighted=.5*cos+.35*(z[target]@z.T)+.15*(vis@z.T)
        snapshots={}
        for label,o in calibration["seeds"][str(seed)]["chosen"].items():
            K=int(label.rsplit("k",1)[1]);ref=np.partition(baseline[seq],-K,axis=0)[-K]
            a=cos if o["strength"]=="lex" else weighted
            gg=gate(a.ravel(),np.broadcast_to(allowed,a.shape).ravel(),o["threshold"],o["family"],coeff).reshape(a.shape)
            bump=g[live].max(1)[:,None].astype(float)*o["amp"]*gg[ident]
            old=baseline[live].astype(float);gap=np.maximum(ref[None,:].astype(float)-old,0.)
            inc=.99*gap*(-np.expm1(-bump/np.where(gap>0,gap,1.)))
            score=baseline.copy()
            score[live]=np.where(gap>0,np.minimum(old+inc,np.nextafter(ref,np.float32(-np.inf))[None,:]),old)
            vtop=np.partition(baseline,-K,axis=0)[-K]; top=baseline>=vtop
            assert np.array_equal(score>=vtop,top) and np.array_equal(score[top],baseline[top])
            oi=np.setdiff1d(np.arange(len(keys)),seq)
            snapshots[label]={"request_rows":score[seq].copy(),"topk_changes":0,
                              "old_image_flips":int((score[oi].argmax(1)!=baseline[oi].argmax(1)).sum())}
        # Independent evaluator opens the separate owners archive after the scores have been frozen.
        assert sha(HERE/"held_owners.npz")==binding["owners_sha"]
        owner=npread(HERE/"held_owners.npz")["owner"]
        report=json.loads((HERE/"local_held_results.json").read_text())["seeds"][str(seed)]["rows"]
        rows={}
        for label,d in snapshots.items():
            rr=d.pop("request_rows");hits=semantic_hits(rr,seq,target,owner)
            direct=rr[np.arange(len(seq)),target].copy();rr[np.arange(len(seq)),target]=-np.inf
            strict=int((direct>rr.max(1)).sum())
            assert np.array_equal(hits,report[label]["per_image"])
            assert d["old_image_flips"]==report[label]["old_image_flips"] and strict==report[label]["strict"]
            rows[label]={**d,"other_r5":float(hits.mean()),"strict":strict,"per_request_equal":True}
        out[str(seed)]=rows
    checks={"source_sha":sha(Path(__file__)),"binding_sha":sha(HERE/"packet_binding.json"),
            "scores_checked":len(SEEDS)*len(out[str(SEEDS[0])])*len(seq),"rows":out}
    (HERE/"packet_replay.json").write_text(json.dumps(checks,indent=2)+"\n")
    print("verified",checks["scores_checked"])


if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("mode",choices=("pack","replay"));cli.add_argument("compact",type=Path)
    cli.add_argument("--coco",type=Path)
    args=cli.parse_args();c=args.compact.resolve();sys.path.insert(0,str(c))
    sys.path.insert(0,str(c.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs"));torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        if args.mode=="pack":pack(args.coco.resolve(),c)
        else:replay(c)
