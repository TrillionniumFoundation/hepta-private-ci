"""Fit native Hepta text emissions after one shared step on real human speech."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import wave

import numpy as np
import torch
import torch.nn.functional as F


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dump(path, obj):
    with path.open("x") as out:
        json.dump(obj, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def read(path):
    return json.loads(path.read_bytes())


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def acoustic(path, mode):
    with wave.open(str(path), "rb") as inp:
        require((inp.getframerate(), inp.getnchannels(), inp.getsampwidth()) == (8000, 1, 2), "PCM WAV format")
        x = np.frombuffer(inp.readframes(inp.getnframes()), dtype="<i2").astype(float) / 32768
    require(len(x) > 0, "empty audio")
    if mode == "blind":
        a = np.zeros(1024)
    elif mode == "wave":
        # Integrate a piecewise constant waveform across 1024 equal duration bins.
        edges = np.linspace(0, len(x), 1025)
        area = np.interp(edges, np.arange(len(x) + 1), np.r_[0., np.cumsum(x)])
        a = np.diff(area) / np.diff(edges)
    else:
        # 32 physical frequency bands and 32 time positions over the utterance.
        centers = np.linspace(0, len(x) - 1, 32).round().astype(int)
        padded = np.pad(x, 128)
        frames = np.stack([padded[i:i + 256] for i in centers])
        powers = abs(np.fft.rfft(frames * np.hanning(256)))[:, 1:] ** 2
        bands = np.log1p(10 * powers.reshape(32, 32, 4).mean(axis=2))
        a = (bands / (1 + bands)).ravel()
    return torch.from_numpy(a).reshape(1, 1024)


def public_tensor(audio):
    zero = torch.zeros
    image = zero(1, 3, 16, 16, dtype=torch.float64)
    video = zero(1, 4, 3, 16, 16, dtype=torch.float64)
    return {"audio": audio, "audio_mask": torch.ones_like(audio),
            "image": image, "image_mask": torch.zeros_like(image),
            "video": video, "video_mask": torch.zeros_like(video),
            "tokens": torch.zeros(1, 1, dtype=torch.long)}


def stream(trial, role):
    key = f"hepta-fsdd-420-v1|{trial}|{role}".encode()
    seed = int.from_bytes(hashlib.sha256(key).digest()[:8], "big") % 2**63
    return torch.Generator(device="cpu").manual_seed(seed)


def prob(logit):
    # The original sampler uses exp(log_softmax) as torch.multinomial weights.
    w = logit.log_softmax(-1).exp()
    return w / w.sum(-1, keepdim=True)


def metrics(logits, labels):
    first, second = logits.split((63, 17), dim=-1)
    p, r = prob(first), prob(second)
    truth = p.gather(-1, labels[:, None, None].expand(-1, 2, 1)).squeeze(-1) * r[:, :, 0]
    collision = (p[:, 0] * p[:, 1]).sum(-1) * (r[:, 0] * r[:, 1]).sum(-1)
    reciprocal = (5 - truth.sum(1) + collision) / 6
    ce = -(first.log_softmax(-1).gather(-1, labels[:, None, None].expand(-1, 2, 1)).squeeze(-1)
           + second.log_softmax(-1)[:, :, 0]).mean()
    return reciprocal, ce, truth


def trial(row):
    # Experimental matching only. These fields never enter the public state.
    return f"{row['speaker']}-{row['rep']}"


def saved_head(head):
    return {k: v.detach().clone() for k, v in head.state_dict().items()}


def fit(head, features, labels, out):
    states = {"original": saved_head(head)}
    logs = []
    # Start both phases at the prescribed point. Reset moments at the objective change.
    for phase, steps, lr in (("ce", 60, .025), ("ce_matched", 140, .025), ("proper", 140, .025)):
        if phase != "ce":
            head.load_state_dict(states["ce"])
        optimizer = torch.optim.Adam(head.parameters(), lr=lr)
        for i in range(steps):
            optimizer.zero_grad()
            reciprocals, ce, _ = metrics(head(features), labels)
            loss = reciprocals.mean() if phase == "proper" else ce
            require(torch.isfinite(loss), "training objective")
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(head.parameters(), 4., error_if_nonfinite=True)
            optimizer.step()
            logs.append({"phase": phase, "step": i + 1, "pre_step_loss": float(loss.detach()),
                         "unclipped_gradient_norm": float(norm)})
        states[phase] = saved_head(head)
    torch.save(states, out / "HEADS.pt")
    dump(out / "OPTIMIZATION.json", logs)
    return states


def main(args):
    started_wall = time.monotonic()
    started_cpu = time.process_time()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    proto = read(args.protocol)
    require(sha(Path(__file__)) == proto["source_sha256"], "sealed script")
    root = args.data
    require(sha(root / "DATA.json") == proto["data_manifest_sha256"], "data manifest")
    casefile = read(root / "DATA.json")
    cases = casefile["items"]
    require(len(cases) == 420 and casefile["source_commit"] == proto["data_commit"], "registered cohort")
    require(len({r["git_blob"] for r in cases}) == 420, "duplicate exact audio")
    training = sorted([r for r in cases if r["split"] == "train"], key=lambda r: r["git_blob"])
    evaluation = sorted([r for r in cases if r["split"] == "evaluation"], key=lambda r: r["git_blob"])
    require(len(training) == 320 and len(evaluation) == 100, "split sizes")
    require({r["speaker"] for r in training} == {"george", "jackson", "lucas", "nicolas"} and
            {r["speaker"] for r in evaluation} == {"theo", "yweweler"}, "disjoint speakers")
    for split, rows, reps in (("train", training, range(5, 13)), ("evaluation", evaluation, range(5))):
        speakers = sorted({r["speaker"] for r in rows})
        require({(r["speaker"], r["digit"], r["rep"]) for r in rows} ==
                {(s, d, n) for s in speakers for d in range(10) for n in reps}, "complete split " + split)
        for row in rows:
            path = root / row["path"]
            require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "audio changed")
    paths = read(args.prior_root / "LOCAL_PATHS.json")
    old = Path(paths["catalog_profile"])
    base = Path(paths["base"])
    anc = Path(paths["anc"])
    prior_file = args.prior_root / "NATIVE_ORDER_DELIVERY_PROTOCOL_V1.json"
    prior = read(prior_file)
    require(sha(prior_file) == proto["prior_model_protocol_sha256"], "model prior")
    sys.path[:0] = [str(old / "source"), str(base)]
    import paired_global_objective_v1 as q
    import dynamic_pair_actor_root_v1 as original
    import finite_catalog_qualification_contract_v1 as contract
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import MODALITIES
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    cp = contract.read_protocol(old / "FINITE_CATALOG_PROTOCOL_V1.json", prior["catalog_protocol_sha256"])
    contract.verify_source(old / "source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json", cp)
    contract.verify_inputs(old / "inputs", cp)
    q.verify_source(base / "TEMPORAL_SOURCE_MANIFEST_V2.json", prior["base_source_sha256"])
    require(q.runtime_identity() == prior["actual_local_environment"], "ROG environment")
    entry = next(e for e in cp["ancestor_inputs"] if e["label"] == "hepta-17-32")
    full = Path(paths["data"]) / "MODEL_BEFORE.pt"
    require(sha(full) == prior["full_model_file_sha256"], "ancestor packet")
    packet = torch.load(full, map_location="cpu", weights_only=True)
    require(q.tensor_digest(packet) == prior["full_model_payload_sha256"], "model payload")
    model, _ = load_sampled_ancestor(anc, entry)
    original.configure_last_layer_actor(model)
    model.load_state_dict(packet["state_dict"], strict=True)
    with torch.no_grad():
        require(set(dict(model.named_buffers())) == set(packet["all_named_buffers"]), "original buffer set")
        for name, buf in model.named_buffers():
            buf.copy_(packet["all_named_buffers"][name])
    require(original.model_identity(model) == packet["identity"], "exact original identity")
    model.eval().requires_grad_(False)
    head = model.emissions["text"]
    head.requires_grad_(True)
    require(sum(p.numel() for p in head.parameters()) == 5200, "native text head")
    initial = saved_head(head)
    def frozen():
        return q.tensor_digest({"generator": {n: v for n, v in model.state_dict().items() if not n.startswith("emissions.text.")},
                                "buffers": dict(model.named_buffers())})
    before = frozen()
    args.output.mkdir(exist_ok=False)
    dump(args.output / "ENVIRONMENT.json", q.runtime_identity())
    summary = {"cases": len(cases), "actual_updates": 0, "core_steps": 0, "media_files": 0, "arms": {}}
    fit_y = torch.tensor([r["digit"] for r in training])
    eval_y = torch.tensor([r["digit"] for r in evaluation])
    text_slot = MODALITIES.index("text")
    def transition(start, public, trial_id, rep):
        end, aux = model.advance(start, "shared", public, core_generator=stream(trial_id, f"core-{rep}"))
        summary["core_steps"] += 1
        feature = torch.cat((end.shared, end.slots[:, text_slot]), -1)[0].detach()
        return end, feature, aux["sampled_receipt"]
    for arm in proto["arms"]:
        dest = args.output / arm
        dest.mkdir()
        head.load_state_dict(initial)
        features = []
        receipts = []
        with torch.no_grad():
            for row in training + evaluation:
                public = public_tensor(acoustic(root / row["path"], arm))
                start = model.encode(public)
                fs = []
                for j in range(2):
                    end, feat, receipt = transition(start, public, trial(row), j)
                    native = model.outputs(end)["text"]
                    current = head(feat[None, :]).split((63, 17), -1)
                    require(all(torch.equal(a, b) for a, b in zip(native, current)), "decoder feature boundary")
                    fs.append(feat)
                    receipts.append({"blob": row["git_blob"], "rep": j, "feature": q.tensor_digest(feat),
                                     "context": q.tensor_digest(start.context), "native": receipt})
                features.append(torch.stack(fs))
        features = torch.stack(features)
        torch.save(features, dest / "NATIVE_FEATURES.pt")
        dump(dest / "TRANSITIONS.json", receipts)
        states = fit(head, features[:320], fit_y, dest)
        summary["actual_updates"] += 340
        results = {}
        for stage, weights in states.items():
            head.load_state_dict(weights)
            with torch.no_grad():
                qtest, cetest, target = metrics(head(features[320:]), eval_y)
                qtrain, cetrain, _ = metrics(head(features[:320]), fit_y)
                predictions = head(features[320:, 0]).split((63, 17), -1)
                arg = torch.stack([p.argmax(-1) for p in predictions], -1)
                samples = []
                for n, (row, value, pp) in enumerate(zip(evaluation, qtest, target, strict=True)):
                    samples.append({"blob": row["git_blob"], "speaker": row["speaker"], "digit": row["digit"],
                                    "pair_q": float(value), "conditional_target_probs": pp.tolist(),
                                    "greedy": arg[n].tolist()})
                avg = float(qtest.mean())
                results[stage] = {"test_mean_q": avg, "test_H_plugin": 1 / avg, "test_ce": float(cetest),
                                  "train_mean_q": float(qtrain.mean()), "train_ce": float(cetrain),
                                  "greedy_correct": sum(r["greedy"] == [r["digit"], 0] for r in samples),
                                  "mean_target_probability": float(target.mean()), "rows": samples}
        with torch.no_grad():
            for n, row in enumerate(evaluation):
                public = public_tensor(acoustic(root / row["path"], arm))
                start = model.encode(public)
                end, feat, _ = transition(start, public, trial(row), 0)
                require(torch.equal(feat, features[n + 320, 0]), "materialized original path")
                for stage, weights in states.items():
                    head.load_state_dict(weights)
                    raw = model.outputs(end)
                    sample = q.registered_emission_particle(raw, stream(trial(row), "emission"))
                    path = dest / "media" / stage / row["git_blob"]
                    path.parent.mkdir(exist_ok=True, parents=True)
                    observed, hashes = q.write_observation(sample["observation"], path)
                    require(q.array_identity(observed) == q.array_identity(sample["observation"]), "media delivery")
                    require(len(list(path.iterdir())) == 4, "four actual media files")
                    record = results[stage]["rows"][n]
                    record["delivered"] = np.asarray(observed["text"]).reshape(-1).tolist()
                    record["media_sha256"] = {k.name: sha(k) for k in sorted(path.iterdir())}
                    summary["media_files"] += 4
        for stage in states:
            res = results[stage]
            res["actual_correct"] = sum(r["delivered"] == [r["digit"], 0] for r in res["rows"])
            res["per_speaker"] = {s: {"n": 50, "mean_q": sum(r["pair_q"] for r in res["rows"] if r["speaker"] == s) / 50,
                                     "actual_correct": sum(r["delivered"] == [r["digit"], 0] for r in res["rows"] if r["speaker"] == s)}
                                  for s in ("theo", "yweweler")}
        if arm == "blind":
            for res in results.values():
                require(res["actual_correct"] <= 10 and res["greedy_correct"] <= 10, "blind balanced-trial bound")
                for speaker in ("theo", "yweweler"):
                    for rep in range(5):
                        group = [item for item, row in zip(res["rows"], evaluation, strict=True)
                                 if row["speaker"] == speaker and row["rep"] == rep]
                        require(len(group) == 10 and len({tuple(r["delivered"]) for r in group}) == 1,
                                "common blind delivery within a ten-digit trial")
        dump(dest / "DELIVERIES.json", results)
        summary["arms"][arm] = {k: {j: v for j, v in data.items() if j != "rows"} for k, data in results.items()}
        require(frozen() == before, "frozen model drift")
        print("completed", arm, flush=True)
    require((summary["actual_updates"], summary["core_steps"], summary["media_files"]) ==
            (1020, 2820, 4800), "complete population")
    summary.update(wall_seconds=time.monotonic() - started_wall, cpu_seconds=time.process_time() - started_cpu,
                   original_data_sha256=sha(root / "DATA.json"), protocol_sha256=sha(args.protocol),
                   frozen_non_head_state_sha256=before)
    dump(args.output / "RESULT.json", summary)
    files = sorted(f for f in args.output.rglob("*") if f.is_file())
    dump(args.output / "FILES.json", [{"path": str(f.relative_to(args.output)), "bytes": f.stat().st_size, "sha256": sha(f)} for f in files])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("data", "prior-root", "protocol", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
