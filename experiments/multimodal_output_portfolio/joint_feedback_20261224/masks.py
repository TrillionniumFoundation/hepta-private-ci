"""Exhaustively intervene on input availability, holding output requirements fixed."""
import os
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import argparse
import io
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
import torch
from analyze import EVAL, TRAIN, measure,law,summary,paired
from saved import read_tree,check,panel
from prepare import AFTER,BANK,BANK_JSON,bound,sha,dump,write
from calibrate import stage_source
from worker import SOURCE


def experiment(case,bank,offline,out,original=None,training=False):
    indices = TRAIN if training else EVAL
    os.umask(0o077)
    start = time.monotonic()
    sys.dont_write_bytecode = True
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(mode=0o700)
    src = out/"source"
    cfg = stage_source(case,src,original)
    import torch as pt
    import input_model
    import carry_reference
    import source_loader
    import stateful_actual as act
    import stateful_actual_records as rec
    import stateful_recursive as profile
    import joint_recording as modelio
    import backtrack_inputs as reader
    from neural_media_model import SHAPES
    from stateful_phase_media import BODY_SHAPES

    engine = carry_reference.CarryReference(source_loader.load_reference(src/"core/reference"))
    expected = tuple(("base."+n,tuple(s),pt.float32) for n,s in SHAPES)
    expected += tuple(("phase."+n,tuple(s),pt.float64) for n,s in BODY_SHAPES.items())
    expected += (("projection.weight",(44,),pt.float64),("projection.bias",(),pt.float64))
    z = zipfile.ZipFile(io.BytesIO(bound((case/"inputs/panel.zip").read_bytes(),cfg["inputs"]["panel.zip"])))
    packets = json.loads(bound(z.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    raw = bound((case/"inputs/after.words").read_bytes(),AFTER)
    params = reader.arrays(raw,json.loads(z.read("after.layout.json")),expected)
    model,body,projection = input_model.after_model(tuple(params),engine)
    restored = modelio.full_parameters(model,body,projection)
    check(b"".join(reader.words(v) for _,v in restored)==raw,"initial parameters")
    def item(p):
        return bound(z.read(p["name"]),p["sha256"])
    embeddings = [pt.from_numpy(np.frombuffer(item(p["embedding"]),"<f4").copy().reshape(4,768))
                  for p in packets]
    try:
        model.begin(embeddings[0],pt.zeros(4),body)
    except ValueError as e:
        check("mask" in str(e),"empty input")
    else:
        raise ValueError("accepted empty mask")
    shared,kept,bindings = {},{},{}
    for m in range(1,15):
        mask = pt.tensor([(m>>j)&1 for j in range(4)],dtype=pt.float32)
        for i in indices:
            obs = embeddings[i]*mask[:,None]
            check(pt.equal(model.base.initial(embeddings[i],mask),model.base.initial(obs,mask)),
                  "suppressed feature")
            tree = act.generate_actual_two_step(model,obs,mask,body,projection,
                                                source_profile_sha256=SOURCE,shared_public=shared)
            check(tree.input_mask_f32==mask.numpy().tobytes() and
                  tree.input_embedding_f32==obs.numpy().tobytes(),"intervention")
            name = f"{m:02d}_{i:02d}"
            with zipfile.ZipFile(out/(name+".zip"),"x") as f:
                rec.write_generation(tree,lambda k,b:f.writestr(zipfile.ZipInfo(k),b))
            bindings[name] = sha((out/(name+".zip")).read_bytes())
            kept[m,i] = tree
    check(len(kept)==112 and b"".join(reader.words(v) for _,v in restored)==raw,"forward boundary")
    engine._guard()
    write(out/"generated.json",dump(bindings))
    forwards = time.monotonic()-start
    items,targets = panel(bank)
    p = cfg["prices"]
    prices = profile.FixedPathPrices(p["initial"],p["transition"],tuple(p["emission"]),
                                     p["stop"],p["units"],p["description"])
    outputs,roots,emitted = {},{},{}
    idx = json.loads((offline/"index.json").read_bytes())
    old = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(old.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"full-input arm")
    for m in range(1,16):
        outputs[m],roots[m],emitted[m] = [],[],[]
        for i in indices:
            packet = items[i].copy()
            name = f"{m:02d}_{i:02d}"
            if m<15:
                t = kept[m,i]
                y = rec.score_actual_tree(t,tuple(item(x) for x in packet["targets"]),prices)
                scores = rec.evaluation_record(t,y)
                write(out/(name+".json"),dump(scores))
                payload = bound((out/(name+".zip")).read_bytes(),bindings[name])
                packet["embedding"] = dict(sha256=sha(t.input_embedding_f32))
            else:
                name = f"11_{i:02d}"
                payload = old.read(name+".zip")
                scores = json.loads(old.read(name+".json"))
            with zipfile.ZipFile(io.BytesIO(payload)) as f:
                rows = read_tree(f.read,scores,packet,targets,i)
                roots[m].append(json.loads(f.read("GENERATION.json"))["policy_nodes"][0]["integer_counts"])
            outputs[m].append(measure(rows,i,law(rows)))
            emitted[m].append(measure(rows,i,{0:1.}))
    means = {m:summary(x) for m,x in outputs.items()}
    result = {}
    for j,name in enumerate(("text","image","audio","video")):
        bit = 1<<j
        a = [means[m+bit]["pooled"]-means[m]["pooled"] for m in range(1,16) if not m&bit]
        result[name] = dict(removal=paired(outputs[15],outputs[15-bit]),adding_across_nonempty_sets=dict(
            minimum=min(a),maximum=max(a),mean=sum(a)/len(a),positive=sum(z>0 for z in a)))
    change = {m:sum(a!=b for a,b in zip(roots[m],roots[15])) for m in range(1,16)}
    return dict(checkpoint=AFTER,participants=8,additional_trees=112,empty_rejected=True,
                initial_invariance=112,total_terminals=120*73,total_payloads=120*76,
                full_and_subsets=means,immediate={m:summary(x) for m,x in emitted.items()},
                changed_root_counts=change,comparisons=result,forward_storage_s=forwards,
                total_seconds=time.monotonic()-start)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for k in ("case","bank","offline","out","result"):
        ap.add_argument(k,type=Path)
    ap.add_argument("--original",type=Path)
    ap.add_argument("--training",action="store_true")
    a = ap.parse_args()
    r = experiment(a.case,a.bank,a.offline,a.out,a.original,a.training)
    with a.result.open("x") as f:
        print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False),file=f)
