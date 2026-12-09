"""Held-out real GRID montage instructions through a frozen sampled Hepta generator."""

import argparse
import hashlib
import io
import json
import math
import os
import platform
import tarfile
import time
import traceback
from pathlib import Path

import numpy as np
import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029 import model as base_module
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import CLASSES, SHAPES, tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
from history_only_controller_v1.emission import score_free_emission
from proper_joint_data_v1.frozen.joint_kernel_v4 import kernel, sample_score
from proper_joint_data_v1.frozen.observable_codec_v3 import quantize_sample, read_observation, write_observation


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return sha(Path(path).read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")


def seed(role, clip, rep, stage):
    key = f"hepta.grid.order.v1|{role}|{clip}|{rep}|{stage}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big") >> 1


def generator(role, idx, rep, stage):
    return torch.Generator(device="cpu").manual_seed(seed(role, idx, rep, stage))


def sources(args, plan):
    src = Path(base_module.__file__).resolve().parents[3]
    label = "HISTORY_CONTROLLER_SOURCE_MANIFEST.json"
    assert file_sha(src / label) == plan["parent"]["history_source"]
    files = json.loads((src / label).read_bytes())["files"]
    key = Path(base_module.__file__).resolve().relative_to(src).as_posix()
    assert files[key] == plan["parent"]["base_model_py"]
    if args.mode == "study":
        files[key] = "713927d03738268770cb01bc0fdff683f9f899daad3bbb9a0c56d2f63dcd8e95"
    for name, pin in files.items():
        assert file_sha(src / name) == pin, name
    return files


def load_model(retained, checkpoint_sha):
    catalogue = json.loads((retained / "fixed-inputs/inputs/CHECKPOINTS.json").read_bytes())
    match = [v for v in catalogue["checkpoints"] if v["label"] == "hepta-17-32"]
    assert len(match) == 1
    model, receipt = load_sampled_ancestor(retained / "ancestors", match[0])
    checkpoint = retained / "qualification/slot-00/FINAL.pt"
    assert file_sha(checkpoint) == checkpoint_sha
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    assert saved["completed_updates"] == 3 and saved["bindings"]["ancestor"] == match[0]["label"]
    model.load_state_dict(saved["model"], strict=True)
    model.eval().requires_grad_(False)
    assert tensor_digest(model.state_dict()) == tensor_digest(saved["model"])
    return model, receipt


def load_arrays(source, pin):
    assert file_sha(source) == pin
    with tarfile.open(source) as packet:
        index = json.load(packet.extractfile("INDEX.json"))
        assert len(index) == 11
        assert set(packet.getnames()) == {"INDEX.json"} | {row["stem"] + ".npz" for row in index}
        clips = []
        for row in index:
            payload = packet.extractfile(row["stem"] + ".npz").read()
            assert sha(payload) == row["input_digest"]
            with np.load(io.BytesIO(payload), allow_pickle=False) as arrays:
                assert set(arrays.files) == {"video", "audio", "audio_mask"}
                clips.append((row["stem"], {key: arrays[key].copy() for key in arrays.files}))
    return clips


def public_input(arrays, order):
    video = torch.from_numpy(arrays["video"][2].astype("float64") / 255)[None]
    image = video[:, 0]
    audio = torch.from_numpy(arrays["audio"][2].astype("float64"))[None]
    tokens = [27, 93] if order == 0 else [93, 27]
    return dict(image=image, image_mask=torch.ones_like(image), audio=audio,
                audio_mask=torch.from_numpy(arrays["audio_mask"][2].astype("float64"))[None],
                video=video, video_mask=torch.ones_like(video), tokens=torch.tensor([tokens]))


def make_target(arrays, order):
    a, b = (1, 4) if order == 0 else (4, 1)
    assert np.all(arrays["audio_mask"][[a,b],:512])
    return quantize_sample({"image": arrays["video"][a,0].astype("float64") / 255,
            "video": np.concatenate([arrays["video"][a,:2], arrays["video"][b,:2]]).astype("float64") / 255,
            "audio": np.concatenate([arrays["audio"][a,:512], arrays["audio"][b,:512]]),
            "text": np.array([2,3] if order == 0 else [3,2], dtype="int64")})


def target_logits(obs):
    chunks = []
    for name in SHAPES:
        value = obs[name].astype("float64").reshape(-1)
        if name == "audio":
            chunks.append(np.arctanh(value / 32768))
        else:
            probability = (value + .5) / 256
            chunks.append(np.log(probability) - np.log1p(-probability))
    for length, label in zip(CLASSES, obs["text"], strict=True):
        logits = np.full(length, -6.0)
        logits[label] = 6
        chunks.append(logits)
    return np.concatenate(chunks)


def flatten(raw):
    tensors = [raw[name].reshape(-1) for name in SHAPES] + [v.reshape(-1) for v in raw["text"]]
    return torch.cat(tensors).numpy().copy()


def unflatten(vector):
    tensor = torch.from_numpy(np.asarray(vector, dtype="float64"))
    lengths = [math.prod(shape) for shape in SHAPES.values()] + list(CLASSES)
    parts = torch.split(tensor, lengths)
    return {**{k:v.reshape(1,*shape) for (k,shape),v in zip(SHAPES.items(),parts[:3],strict=True)},
            "text": tuple(v[None] for v in parts[3:])}


def forward(model, x, role, idx, rep):
    state = model.encode(x)
    context = state.context[0].numpy().copy()
    log = {"context_sha":tensor_digest(state.context), "encoder_content_sha":tensor_digest(state.core),
           "public_sha":tensor_digest(x), "transitions":[]}
    for pos, action in enumerate(("shared","text")):
        state, aux = model.advance(state, action, x, core_generator=generator(role,idx,rep,f"core-{pos}"))
        rec = aux["sampled_receipt"]
        assert rec["sampled_core_executed"] and rec["core_transition_count"] == pos+1
        assert rec["complete_core_trace_sha256"] == tensor_digest(aux["trace"])
        log["transitions"].append({"action":action,"seed":seed(role,idx,rep,f"core-{pos}"),
            "core_trace":rec["complete_core_trace_sha256"], "innovation":rec["innovation_sha256"],
            "shared_sha":tensor_digest(state.shared),"core_sha":tensor_digest(state.core)})
    state, _ = model.advance(state, "stop", x)
    assert state.core_transition_count == 2 and state.steps == 3 and state.stopped
    raw = model.outputs(state)
    log.update(stopped_sha=tensor_digest(state.tensors()), raw_sha=tensor_digest(raw),
               emission_seed=seed(role,idx,rep,"emission"))
    return context, state.shared[0].numpy().copy(), flatten(raw), log


def obs_digest(observation):
    return tensor_digest({k:torch.from_numpy(np.ascontiguousarray(v)) for k,v in observation.items()})


def media_distance(left, right, name):
    scale = 32767. if name == "audio" else 255.
    return float(np.mean(((left[name].astype("float64")-right[name].astype("float64"))/scale)**2))


def score(decoded, target, reverse):
    row = {"target_kernel":kernel(decoded,target), "reverse_kernel":kernel(decoded,reverse),
           "text_correct":bool(np.array_equal(decoded["text"],target["text"])),
           "text_fields":decoded["text"].tolist()}
    for name in SHAPES:
        d = media_distance(decoded,target,name)
        r = media_distance(decoded,reverse,name)
        row[name] = {"correct_mse":d,"reverse_mse":r,"win":float(d<r)+.5*float(d==r)}
    d = sum(row[m]["correct_mse"] for m in SHAPES)
    r = sum(row[m]["reverse_mse"] for m in SHAPES)
    row["physical_win"] = float(d<r)+.5*float(d==r)
    row["all_physical_win"] = all(row[m]["win"]==1 for m in SHAPES)
    row["all_correct"] = row["text_correct"] and row["all_physical_win"]
    return row


def run(args):
    root = args.output
    root.mkdir(exist_ok=False)
    plan = json.loads(args.plan.read_bytes())
    before_sources = sources(args,plan)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    write(root/"STARTED.json", {"plan_sha":file_sha(args.plan),"mode":args.mode,"python":platform.python_version(),
              "torch":str(torch.__version__),"numpy":np.__version__, "machine":platform.machine(),
              "threads":torch.get_num_threads(),"interop":torch.get_num_interop_threads(),"pid":os.getpid()})
    start,cpu = time.monotonic(),time.process_time()
    model, receipt = load_model(args.retained,plan["parent"]["checkpoint"])
    before = tensor_digest(model.state_dict())
    write(root/"IMPORT.json",receipt)
    clips = load_arrays(args.grid,plan["parent"]["sequence_archive"])
    if args.mode == "legacy":
        parity = {}
        for i,(stem,arr) in enumerate(clips):
            for o in range(2):
                *_, raw, rec = forward(model,public_input(arr,o),"TEST",i,0)
                emitted = score_free_emission(unflatten(raw),generator("TEST",i,0,"emission"))
                rec["uncalibrated_obs_sha"] = obs_digest(emitted["observation"])
                parity[f"{i}/{o}"] = rec
        write(root/"PARITY.json",parity)
        assert tensor_digest(model.state_dict()) == before and sources(args,plan) == before_sources
        write(root/"RESULT.json",{"status":"complete","parity_paths":len(parity),"model_unchanged":True})
        return
    # The default path is unchanged without calling the selector.
    assert not hasattr(model,"token_pooling_profile")
    try:
        model.set_token_pooling("unregistered")
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown token pooling profile was accepted")
    assert not hasattr(model,"token_pooling_profile")
    original = json.loads(args.parity.read_bytes())
    assert len(original) == 22
    target, target_vectors = {}, {}
    labels = []
    for i,(stem,arr) in enumerate(clips):
        for o in range(2):
            val = make_target(arr,o)
            decoded,pins = write_observation(val,root/"targets"/stem/str(o))
            target[i,o] = decoded
            target_vectors[i,o] = target_logits(decoded)
            labels.append({"clip":stem,"order":o,"media":pins})
    write(root/"TARGETS.json",labels)
    records, test_scores = [], []
    cache = {}
    marginals = []
    for arm in ("mean","linear_position"):
        if arm == "linear_position":
            model.set_token_pooling(arm)
        for i,(stem,arr) in enumerate(clips):
            for o in range(2):
                for role in ("FIT","TEST"):
                    for rep in range(3):
                        ctx,x,base,rec = forward(model,public_input(arr,o),role,i,rep)
                        if arm=="mean" and role=="TEST" and rep==0:
                            sampled = score_free_emission(unflatten(base),generator(role,i,rep,"emission"))
                            rec["uncalibrated_obs_sha"] = obs_digest(sampled["observation"])
                            assert rec == original[f"{i}/{o}"], (i,o)
                        cache[arm,i,o,role,rep] = (ctx,x,base)
                        records.append({"arm":arm,"clip":stem,"clip_index":i,"order":o,"role":role,"rep":rep,**rec})
    write(root/"PATHS.json",records)
    np.savez_compressed(root/"FEATURES.npz",context=np.stack([v[0] for v in cache.values()]),
                        stopped=np.stack([v[1] for v in cache.values()]),base=np.stack([v[2] for v in cache.values()]))
    assert len(cache)==264 and len(records)==264
    fit_receipts, prediction_logits, adjusted_before_projection = [],[],[]
    for arm in ("mean","linear_position"):
        for held,(stem,_) in enumerate(clips):
            keys=[(arm,i,o,"FIT",r) for i in range(11) if i!=held for o in range(2) for r in range(3)]
            assert len(keys)==60 and all(k[1]!=held for k in keys)
            X=np.stack([cache[k][1] for k in keys])
            mean=X.mean(0)
            scale=np.sqrt(np.mean((X-mean)**2,0))+1e-8
            X=np.column_stack([np.ones(len(keys)),(X-mean)/scale])
            Y=np.stack([target_vectors[k[1],k[2]]-cache[k][2] for k in keys])
            W=np.linalg.solve(X.T@X/len(keys)+.1*np.eye(33),X.T@Y/len(keys))
            assert W.shape==(33,4944) and np.isfinite(W).all()
            fp=root/"fits"/arm/stem
            fp.mkdir(parents=True)
            np.savez_compressed(fp/"HEAD.npz",coefficients=W,feature_mean=mean,feature_scale=scale)
            ids=[(clips[k[1]][0],k[2],k[4]) for k in keys]
            fit_receipts.append({"arm":arm,"heldout":stem,"fit_case_ids":ids,"fit_target_count":len(keys),
                                 "head_sha":file_sha(fp/"HEAD.npz"),"parameters":W.size,
                                 "ridge_normal_residual_linf":float(np.max(np.abs((X.T@X/60+.1*np.eye(33))@W-X.T@Y/60)))})
            for o in range(2):
                group = []
                for rep in range(3):
                    _,x,b=cache[arm,held,o,"TEST",rep]
                    v=b+np.r_[1,(x-mean)/scale]@W
                    assert np.isfinite(v).all()
                    logits = np.clip(v,-20,20)
                    prediction_logits.append(logits)
                    adjusted_before_projection.append(v)
                    result=score_free_emission(unflatten(logits),generator("TEST",held,rep,"emission"))
                    dest=root/"deliveries"/arm/stem/f"order-{o}"/f"sample-{rep}"
                    decoded,pins=write_observation(result["observation"],dest)
                    again,again_pins=read_observation(dest)
                    assert pins==again_pins and obs_digest(decoded)==obs_digest(again)
                    test_scores.append({"arm":arm,"clip":stem,"order":o,"rep":rep,
                                    "sample_sha":obs_digest(again),"media":pins,"projected_components":int(np.count_nonzero(v!=logits)),
                                    **score(again,target[held,o],target[held,1-o])})
                    group.append(again)
                u=sample_score(group,target[held,o])
                marginals.append({"arm":arm,"clip":stem,"order":o,"mmd2":1-u["score"],**u})
    write(root/"FITS.json",fit_receipts)
    write(root/"DELIVERIES.json",test_scores)
    write(root/"JOINT_SCORES.json",marginals)
    np.savez_compressed(root/"ADJUSTED_LOGITS.npz",raw_before_projection=np.stack(adjusted_before_projection),
                        sampled_logits=np.stack(prediction_logits))
    assert len(fit_receipts)==22 and len(marginals)==44 and len(test_scores)==132
    assert len(list((root/"deliveries").rglob("text.txt")))==132
    summaries={}
    for arm in ("mean","linear_position"):
        rows=[r for r in test_scores if r["arm"]==arm]
        def avg(xs):
            return math.fsum(xs)/len(xs)
        contrasts=[]
        for i in range(11):
            cx0,s0,_=cache[arm,i,0,"TEST",0]
            cx1,s1,_=cache[arm,i,1,"TEST",0]
            contrasts.append({"clip":clips[i][0],"encoder_linf":float(np.max(abs(cx0-cx1))),
                              "terminal_shared_linf":float(np.max(abs(s0-s1)))})
        summaries[arm]={"text_exact":avg([r["text_correct"] for r in rows]),"physical_order":avg([r["physical_win"] for r in rows]),
                "all_three_physical":avg([r["all_physical_win"] for r in rows]),"text_and_all_three":avg([r["all_correct"] for r in rows]),
                "modality_order":{m:avg([r[m]["win"] for r in rows]) for m in SHAPES},
                "mmd2":avg([s["mmd2"] for s in marginals if s["arm"]==arm]),"paired_feature_differences":contrasts}
    assert tensor_digest(model.state_dict())==before and not any(p.grad is not None for p in model.parameters())
    assert sources(args,plan)==before_sources
    write(root/"RESULT.json",{"status":"complete","counts":plan["population_counts"],"arms":summaries,"wall_seconds":time.monotonic()-start,
                "cpu_seconds":time.process_time()-cpu,"backbone_sha":before,"strict_legacy_parity":22,
                "data_scope":"eleven known GRID recordings, constructed clip-disjoint montage commands; shared known corpus and no natural language population inference"})
    files={str(p.relative_to(root)):{"bytes":p.stat().st_size,"sha256":file_sha(p)} for p in sorted(root.rglob("*")) if p.is_file()}
    write(root/"ALL_ORIGINALS.json",files)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("legacy","study"),required=True)
    for name in ("output","plan","retained","grid","parity"):
        parser.add_argument("--"+name,type=Path,required=name!="parity")
    args=parser.parse_args()
    try:
        with torch.no_grad():
            run(args)
    except Exception:
        if args.output.is_dir():
            (args.output/"FAILED.txt").write_text(traceback.format_exc())
        raise
