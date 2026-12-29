"""Bounded natural-text execution qualification, not an all-modal foundation claim."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import torch
from torch.nn import functional as F

from corpus import SPLITS, bigram_metrics, evaluation_batches, fit_bigram, load_book, sample_batch
from decode import continuation
from text_models import GRULanguageModel, UPSTREAM_SHA256, gradient_receipt, hcsn_types, parameter_change


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def tensor_batch(x, y):
    return torch.from_numpy(x), torch.from_numpy(y)


def token_losses(model, x, y):
    logits = model(x)["logits"]
    return F.cross_entropy(logits.reshape(-1, 256), y.reshape(-1), reduction="none").reshape_as(y)


@torch.no_grad()
def evaluate(model, chapters, ids, batch, length, beta):
    model.eval()
    total, count, sequence_means = 0., 0, []
    for x, y in evaluation_batches(chapters, ids, batch, length):
        loss = token_losses(model, *tensor_batch(x, y))
        if not torch.isfinite(loss).all():
            raise FloatingPointError("nonfinite held-out loss")
        total += float(loss.sum())
        count += loss.numel()
        sequence_means.extend(loss.mean(dim=1).double().tolist())
    means = torch.tensor(sequence_means, dtype=torch.float64)
    risk = float((torch.logsumexp(beta * means, dim=0) - math.log(len(means))) / beta)
    expected_count = sum(len(chapters[i]) - 1 for i in ids)
    if count != expected_count:
        raise AssertionError("held-out next-byte coverage is not exact")
    return dict(nll_nats_per_byte=total / count, bits_per_byte=total / count / math.log(2),
        target_bytes=count, chunks=len(means), chunk_entropic_risk_nats=risk,
        chunk_mean_nll_nats=float(means.mean()), chunk_p90_nll_nats=float(means.quantile(.9)),
        risk_beta=beta, state_reset="each nonoverlapping chunk",
        tail_chunks_in_risk_have_equal_weight=True)


def train_arm(factory, arm, seed, chapters, options, output):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed + 100000)
    model = factory()
    initial = {name: value.detach().cpu().clone() for name, value in model.named_parameters()}
    optimizer = torch.optim.AdamW(model.parameters(), lr=options.lr, weight_decay=.001)
    started = time.perf_counter()
    validation = evaluate(model, chapters, SPLITS["validation"], options.batch, options.length, options.beta)
    history = [dict(step=0, validation=validation)]
    best_step, best_score = 0, validation["nll_nats_per_byte"]
    best_state = {name: value.detach().cpu().clone() for name, value in model.state_dict().items()}
    gradient = None
    for step in range(1, options.steps + 1):
        model.train()
        x, y = sample_batch(chapters, SPLITS["train"], rng, options.batch, options.length)
        per_sequence = token_losses(model, *tensor_batch(x, y)).mean(dim=1)
        if arm.endswith("_entropic"):
            objective = (torch.logsumexp(options.beta * per_sequence, dim=0) - math.log(options.batch)) / options.beta
        else:
            objective = per_sequence.mean()
        if not torch.isfinite(objective):
            raise FloatingPointError("nonfinite training objective")
        optimizer.zero_grad(set_to_none=True)
        objective.backward()
        if gradient is None:
            gradient = gradient_receipt(model)
            if not gradient["all_three_groups_receive_gradient"]:
                raise AssertionError("input, recurrent body and decoder must all receive finite gradient")
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
        optimizer.step()
        if step % options.eval_every == 0 or step == options.steps:
            validation = evaluate(model, chapters, SPLITS["validation"], options.batch, options.length, options.beta)
            history.append(dict(step=step, train_objective_nats=float(objective.detach()),
                pre_clip_gradient_norm=float(norm), validation=validation))
            if validation["nll_nats_per_byte"] < best_score:
                best_step, best_score = step, validation["nll_nats_per_byte"]
                best_state = {name: value.detach().cpu().clone() for name, value in model.state_dict().items()}
            print(json.dumps(dict(event="validation", arm=arm, seed=seed, step=step,
                nll=validation["nll_nats_per_byte"], elapsed_seconds=time.perf_counter() - started)), flush=True)
    model.load_state_dict(best_state)
    checkpoint = output / f"{arm}_{seed}.pt"
    torch.save(best_state, checkpoint)
    change = parameter_change(model, initial)
    test = evaluate(model, chapters, SPLITS["test"], options.batch, options.length, options.beta)
    generated = [continuation(model, prompt, seed + 900 + i, options.generate_bytes)
                 for i, prompt in enumerate(("Alice walked into the garden", "The little rabbit said"))]
    if any(item["full_vs_chunked_prompt_max_abs_logit_error"] > 2e-4 for item in generated):
        raise AssertionError("prompt-to-state continuation is not equivalent to full prompt execution")
    generation_file = output / f"{arm}_{seed}_generation.json"
    write_json(generation_file, generated)
    public_generated = [{key: value for key, value in item.items()
                        if key not in ("generated_hex", "generated_text_utf8_replacement")}
                       for item in generated]
    receipt = dict(arm=arm, seed=seed, parameters=sum(p.numel() for p in model.parameters()),
        selected_step=best_step, validation_selection="minimum mean NLL; test never selects",
        checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        checkpoint_bytes=checkpoint.stat().st_size, first_update_gradient=gradient,
        selected_parameter_change=change, test=test, validation_history=history,
        generations=public_generated, generation_artifact_sha256=hashlib.sha256(generation_file.read_bytes()).hexdigest(),
        elapsed_seconds=time.perf_counter() - started,
        train_token_updates=options.steps * options.batch * options.length,
        selected_checkpoint_has_trained_all_three_groups=best_step > 0 and change["all_three_groups_changed"])
    write_json(output / f"{arm}_{seed}_receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True, help="private runtime directory; never a tracked repository directory")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--steps", type=int, default=400)
    parser.add_argument("--eval-every", type=int, default=100)
    parser.add_argument("--seeds", default="2911,2912")
    parser.add_argument("--arms", default="hcsn_mean,hcsn_entropic,gru_mean")
    parser.add_argument("--width", type=int, default=48)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--length", type=int, default=96)
    parser.add_argument("--beta", type=float, default=2.)
    parser.add_argument("--lr", type=float, default=.003)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--generate-bytes", type=int, default=192)
    args = parser.parse_args()
    if any(getattr(args, name) < 1 for name in ("steps", "eval_every", "width", "layers", "batch", "length", "threads", "generate_bytes")):
        raise ValueError("positive finite run sizes required")
    if not (math.isfinite(args.beta) and args.beta > 0 and math.isfinite(args.lr) and args.lr > 0):
        raise ValueError("positive finite beta and learning rate required")
    arms, seeds = args.arms.split(","), [int(item) for item in args.seeds.split(",")]
    if not set(arms) <= {"hcsn_mean", "hcsn_entropic", "gru_mean"} or len(set(arms)) != len(arms) or len(set(seeds)) != len(seeds):
        raise ValueError("unsupported or repeated arm/seed")
    output, repo = Path(args.output).resolve(), Path(args.repo).resolve()
    if output == repo or repo in output.parents:
        raise ValueError("raw source, checkpoints and generated artifacts must stay outside the repository")
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    chapters, manifest = load_book(args.source, args.source_sha256)
    write_json(output / "SOURCE_MANIFEST.json", manifest)
    config_type, hcsn_type = hcsn_types(repo)
    factories = dict(hcsn_mean=lambda: hcsn_type(config_type(width=args.width, layers=args.layers,
        vocab_size=256, scan_mode="parallel")), gru_mean=lambda: GRULanguageModel(args.width, args.layers))
    factories["hcsn_entropic"] = factories["hcsn_mean"]
    bigram = fit_bigram(chapters)
    result = dict(schema="hepta.natural-text-decoder-qualification.v1",
        source=manifest, config={key: value for key, value in vars(args).items() if key not in ("source", "output", "repo")},
        frozen_hcsn_source_sha256=UPSTREAM_SHA256,
        environment=dict(torch=torch.__version__, numpy=np.__version__, python=platform.python_version(), device="cpu"),
        baseline_bigram={name: bigram_metrics(chapters, ids, bigram) for name, ids in SPLITS.items() if name != "train"},
        runs=[], limitations=["Within-book byte language model, not a pretrained foundation model.",
        "Entropic training is a static minibatch risk reduction, not a learned general NDU BSDE solver.",
        "Only real text is trained/decoded; no image, sound or video decoder is claimed.",
        "No four-output portfolio controller is connected by this experiment.",
        "Matched update/token budgets do not imply equal parameter counts or equal wall time.",
        "No semantic-quality claim follows from lower byte NLL or the existence of a generated artifact.",
        "Original E64 private feature bank is not restored by this new source version."])
    for seed in seeds:
        for arm in arms:
            result["runs"].append(train_arm(factories[arm], arm, seed, chapters, args, output))
            write_json(output / "AGGREGATE.partial.json", result)
    result["completed"] = True
    write_json(output / "AGGREGATE.json", result)
    print(json.dumps(dict(event="completed", runs=len(result["runs"]), source_sha256=args.source_sha256)), flush=True)


if __name__ == "__main__":
    main()
