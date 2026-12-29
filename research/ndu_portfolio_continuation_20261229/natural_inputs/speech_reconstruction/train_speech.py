"""Real short-speech reconstruction with held-out speakers and fixed training budgets."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import time
import wave

import torch

from speech_data import canonical, sha, tensors
from speech_models import changes, gradients, make_model, masked_mse, parameter_manifest, pinned_types, valid_mask


def save_tensors(path, value):
    torch.save(value, path)
    return dict(file=path.name, bytes=path.stat().st_size, sha256=sha(path.read_bytes()))


def metrics(reconstruction, signal, lengths, digits):
    mask = valid_mask(signal, lengths)
    difference = reconstruction.double() - signal.double()
    errors = (difference.square()*mask).sum(dim=1)
    counts = lengths.double()
    mse = float(errors.sum()/counts.sum())
    power = float((signal.double().square()*mask).sum()/counts.sum())
    per_digit = {}
    for digit in range(10):
        selected = digits == digit
        per_digit[str(digit)] = dict(utterances=int(selected.sum()), valid_samples=int(lengths[selected].sum()),
            mse=float(errors[selected].sum()/counts[selected].sum()) if bool(selected.any()) else None)
    return dict(utterances=signal.shape[0], valid_samples=int(lengths.sum()), mse=mse,
        mae=float((difference.abs()*mask).sum()/counts.sum()), signal_mean_square=power,
        snr_from_global_signal_and_error_db=10*math.log10(power/mse) if power > 0 and mse > 0 else None,
        per_utterance_p90_mse=float(torch.quantile(errors/counts, .9)), per_digit=per_digit)


@torch.no_grad()
def predictions(model, signals, lengths):
    values, latents = [], []
    for start in range(0, signals.shape[0], 16):
        value = model(signals[start:start+16], lengths[start:start+16])
        values.append(value["reconstruction"])
        latents.append(value["latent"])
    return torch.cat(values), torch.cat(latents)


def write_wavs(directory, name, signals, lengths):
    directory.mkdir(exist_ok=True)
    files = []
    for index, (signal, length) in enumerate(zip(signals[:8], lengths[:8])):
        pcm = signal[:int(length)].detach().cpu().double().mul(32768).round().clamp(-32768, 32767).to(torch.int16)
        raw = struct.pack("<" + "h"*pcm.numel(), *pcm.tolist())
        path = directory / f"{name}_{index:02d}.wav"
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(8000); out.writeframes(raw)
        files.append(dict(file=str(path.name), bytes=path.stat().st_size, sha256=sha(path.read_bytes()), samples=int(length)))
    return files


def train_arm(kind, types, data, args, output):
    started = time.perf_counter()
    torch.manual_seed(args.seed)
    model = make_model(kind, types)
    initial = {name:p.detach().clone() for name,p in model.named_parameters()}
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=.001)
    generator = torch.Generator().manual_seed(args.seed+10000)
    index_digest, actual_targets = hashlib.sha256(), 0
    train_x, train_lengths, _ = data["train"]
    validation_x, validation_lengths, validation_digits = data["validation"]
    model.eval()
    validation = metrics(predictions(model, validation_x, validation_lengths)[0], *data["validation"])
    history = [dict(step=0, validation=validation)]
    best_mse, best_step = validation["mse"], 0
    best = {name:value.detach().clone() for name,value in model.state_dict().items()}
    first_gradient = None
    train_started = time.perf_counter()
    for step in range(1, args.steps+1):
        model.train()
        indices = torch.randint(train_x.shape[0], (16,), generator=generator)
        index_digest.update(struct.pack("<"+"I"*16, *indices.tolist()))
        batch, lengths = train_x[indices], train_lengths[indices]
        actual_targets += int(lengths.sum())
        optimizer.zero_grad(set_to_none=True)
        loss = masked_mse(model(batch, lengths)["reconstruction"], batch, lengths)
        if not bool(torch.isfinite(loss)):
            raise ValueError("nonfinite speech reconstruction loss")
        loss.backward()
        if step == 1:
            first_gradient = gradients(model)
            if not first_gradient["passed"]:
                raise ValueError("active speech gradient qualification failed")
        norm = torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1., error_if_nonfinite=True)
        optimizer.step()
        if step % args.eval_every == 0 or step == args.steps:
            model.eval()
            validation = metrics(predictions(model, validation_x, validation_lengths)[0], *data["validation"])
            history.append(dict(step=step, training_batch_mse=float(loss.detach()), pre_clip_gradient_norm=float(norm), validation=validation))
            if validation["mse"] < best_mse:
                best_mse, best_step = validation["mse"], step
                best = {name:value.detach().clone() for name,value in model.state_dict().items()}
    train_and_validation_seconds = time.perf_counter()-train_started
    model.load_state_dict(best, strict=True); model.eval()
    changed = changes(model, initial)
    if not changed["inactive_unchanged"]:
        raise ValueError("inactive terminal speech parameters changed")
    checkpoint = save_tensors(output/(kind+".pt"), model.state_dict())
    config = dict(schema="hepta.speech-reconstruction-checkpoint.v1", model=model.configuration,
        checkpoint=checkpoint, subset_sha256=args.subset_sha256, seed=args.seed, selected_step=best_step)
    config_path = output/(kind+".config.json"); config_path.write_bytes(canonical(config))
    test_x, test_lengths, test_digits = data["test"]
    test_started = time.perf_counter()
    with torch.no_grad():
        normal, latent = predictions(model, test_x, test_lengths)
        zero, swapped = model.decode(torch.zeros_like(latent)), model.decode(latent.roll(1, dims=0))
        test = {name:metrics(value, test_x, test_lengths, test_digits) for name,value in (("normal",normal),("zero_state",zero),("cyclic_swapped_state",swapped))}
        effects = dict(zero_output_max_abs_change=float((normal-zero).abs().max()),
            swapped_output_max_abs_change=float((normal-swapped).abs().max()),
            swap_matches_donor_max_abs_error=float((swapped-normal.roll(1,dims=0)).abs().max()),
            swap_rule="cyclic shift one over all 64 test latents, before applying each recipient's metric length mask")
        reference = model(train_x[:8], train_lengths[:8])["reconstruction"].clone()
    wavs = {name:write_wavs(output/"private_wavs", kind+"_"+name, value, test_lengths)
            for name,value in (("normal",normal),("zero_state",zero),("swapped_state",swapped))}
    reference_pin = save_tensors(output/(kind+".reload_reference.pt"), {"reconstruction":reference})
    return dict(kind=kind, seed=args.seed, parameters=parameter_manifest(model), selected_step=best_step,
        selected_by="minimum validation valid-sample-weighted PCM MSE; ties keep earlier step", validation_history=history,
        first_update_gradient=first_gradient, selected_parameter_changes=changed, test=test, intervention_effects=effects,
        checkpoint=checkpoint, config=dict(file=config_path.name,sha256=sha(config_path.read_bytes())), reload_reference=reference_pin,
        private_generated_wavs=wavs, train_utterance_presentations=args.steps*16, train_valid_sample_targets=actual_targets,
        train_max_padded_samples=args.steps*16*4096, training_batch_index_sha256=index_digest.hexdigest(),
        train_and_validation_seconds=train_and_validation_seconds, test_and_output_seconds=time.perf_counter()-test_started,
        elapsed_seconds=time.perf_counter()-started)


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo","subset","subset-sha256","output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--steps",type=int,default=100); parser.add_argument("--eval-every",type=int,default=50)
    parser.add_argument("--seed",type=int,default=2963)
    args = parser.parse_args()
    output, repo = Path(args.output).resolve(), Path(args.repo).resolve()
    if args.steps < 1 or args.eval_every < 1 or output.exists() or output == repo or repo in output.parents:
        raise ValueError("positive budget and new private output directory required")
    output.mkdir(parents=True)
    torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    types = pinned_types(repo)
    started = time.perf_counter()
    source, data = tensors(args.subset, args.subset_sha256)
    train_x, train_lengths, _ = data["train"]
    mask = valid_mask(train_x,train_lengths)
    mean = (train_x*mask).sum(0,keepdim=True)/mask.sum(0,keepdim=True).clamp_min(1)
    baselines = {split:{"silence":metrics(torch.zeros_like(data[split][0]),*data[split]),
        "training_mean_waveform":metrics(mean.expand_as(data[split][0]),*data[split])} for split in ("validation","test")}
    originals = write_wavs(output/"private_wavs", "original", data["test"][0], data["test"][1])
    report = dict(schema="hepta.real-speech-state-reconstruction.v1", completed=False, source=source,
        subset_sha256=args.subset_sha256, configuration=dict(steps=args.steps,eval_every=args.eval_every,seed=args.seed,batch=16,lr=.001,threads=2),
        environment=dict(torch=torch.__version__,python=platform.python_version(),device="cpu"),baselines=baselines,
        private_original_wavs=originals,runs=[])
    try:
        for kind in ("hcsn_state","mlp"):
            report["runs"].append(train_arm(kind,types,data,args,output))
            (output/"AGGREGATE.partial.json").write_bytes(canonical(report))
        if len({r["training_batch_index_sha256"] for r in report["runs"]}) != 1 or len({r["train_valid_sample_targets"] for r in report["runs"]}) != 1:
            raise ValueError("speech training stream or actual target budget mismatch")
        report.update(completed=True,elapsed_seconds=time.perf_counter()-started,
            limitations=["Real first-0.512-second speech-prefix reconstruction only; not full-utterance generation or intelligibility evidence.",
                "One fixed validation speaker and one fixed test speaker; nonstandard FSDD speaker split.",
                "Equal utterance updates and actual target stream; near parameter counts, not equal measured wall time.",
                "No speaker/label conditioning, cross-modal pairing or calibrated NDU utility."])
        (output/"AGGREGATE.json").write_bytes(canonical(report))
    except Exception as error:
        report["failure"]=dict(type=type(error).__name__,message=str(error))
        (output/"AGGREGATE.partial.json").write_bytes(canonical(report)); raise
    print(json.dumps(dict(completed=True,runs=len(report["runs"]),elapsed_seconds=report["elapsed_seconds"])))


if __name__ == "__main__":
    main()
