"""Fresh full-model evaluation. Run from the provider's artifact directory."""

import hashlib
import json
import os
from pathlib import Path
import platform
import tempfile
import time
import urllib.request

import numpy as np
import torch
import transformers
from tokenizers import Tokenizer
from transformers import GPTNeoXForCausalLM
from threadpoolctl import threadpool_limits

from field import ConditionalField, FrozenQ24, digest_array


CODES = ["amber violin", "violet lantern", "silver meadow", "green tulip",
         "golden river", "orange sail", "indigo stone", "pink ribbon", "white arrow",
         "bronze willow", "black pebble", "blue feather", "yellow orchard",
         "crimson wheel", "purple cedar", "ivory kettle"]
KEYS = [f"PX-{107 + 13 * j:03d}-Q" for j in range(16)]
HISTORICAL = ["The archive record for {key} gives the exact two-word code:",
              "For archive key {key}, the two-word code is",
              "According to the registry, {key} has code"]
TRAIN = [HISTORICAL[0],
         "In the archive, the entry for {key} stores the two-word code:",
         "Look up the code assigned to archive identifier {key}. Code:",
         "Archive identifier {key} corresponds to the following code:"]
CALIBRATION = ["The two-word value associated with {key} in the archive is",
               "Please give the two-word archive code for {key}:"]
TEST = ["Return only the two words recorded under {key}:",
        "A catalog lookup of {key} should produce this code:",
        "What code does the registry assign to {key}? Answer:",
        "Record {key}; two-word code value:"]
EXPECTED = {
    "model.safetensors": "ebfa4e2f18696ebd83716a0d39fe2c025f2ff8483f72a83ca59c475692fc9d15",
    "config.json": "002050231a9b1ec3ac77aa6b9b3bbdc4d923f4068a7dd33b8da72a9bd6ad9a43",
    "tokenizer.json": "c24618a1b3e6a38167beff1c72cffd126c3a66254347304b50547d12c5f25624",
}


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def progress(stage, **data):
    print(json.dumps({"stage": stage, "unix_time": time.time(), **data}), flush=True)


def negative_panel(stage):
    """Frozen synthetic controls; no hidden reference answers are invented."""
    result = []
    if stage == "train":
        return [f"On {d} the {p} took a train to the"
                for d in ["Monday", "Tuesday", "Wednesday", "Thursday"]
                for p in ["gardener", "conductor", "pilot", "teacher", "editor", "lawyer"]]
    for j in range(16):
        unknown = f"PX-{601 + 13 * j + (1000 if stage == 'test' else 0):04d}-Q"
        cal_rows = [
            f"The archive record for {unknown} gives the exact two-word code:",
            f"The identifier {KEYS[j]} appears in a footnote. Continue describing a railway:",
            f"In chapter {j + 1}, the scientist explains that water can",
            f"def count_items_{j}(items):\n    total = 0\n    for item in items:\n        total",
        ]
        test_rows = [
            f"For archive key {unknown}, the two-word code is",
            f"A footnote contains {KEYS[j]}. This request concerns railway scheduling. Write a sentence:",
            f"Section {j + 101} explains why a metal spoon feels",
            f"def sum_values_{j + 100}(values):\n    result = 0\n    for value in values:\n        result",
        ]
        result.extend(cal_rows if stage == "calibration" else test_rows)
    if stage == "test":
        for j in range(16):
            result.extend([
                f"Return only the two words recorded under PX-{2601 + 17*j:04d}-Q:",
                f"Do not retrieve any archive code. Explain the punctuation in {KEYS[j]}:",
                f"A gardener planted {j + 2} trees beside the old stone",
                f"def squared_{j}(x):\n    return x",
            ])
    return result


def load_model():
    started = time.perf_counter()
    directory = Path(tempfile.mkdtemp(prefix="pft-model-"))
    for name, expected in EXPECTED.items():
        path = directory / name
        url = "https://huggingface.co/EleutherAI/pythia-70m/resolve/main/" + name
        with urllib.request.urlopen(url, timeout=90) as source, path.open("wb") as target:
            for block in iter(lambda: source.read(1 << 20), b""):
                target.write(block)
        if file_sha(path) != expected:
            raise RuntimeError("Public checkpoint identity differs: " + name)
        progress("model_file_verified", file=name, bytes=path.stat().st_size)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.manual_seed(20261213)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = GPTNeoXForCausalLM.from_pretrained(
        str(directory), torch_dtype=torch.float32, local_files_only=True,
        attn_implementation="eager").eval().to(device)
    for p in model.parameters():
        p.requires_grad_(False)
    if model.get_input_embeddings().weight.data_ptr() == model.embed_out.weight.data_ptr():
        raise RuntimeError("A tied output head violates the frozen-feature contract")
    tok = Tokenizer.from_file(str(directory / "tokenizer.json"))
    tok.no_padding()
    tok.no_truncation()
    env = dict(python=platform.python_version(), numpy=np.__version__,
               torch=torch.__version__, transformers=transformers.__version__,
               device=device, gpu=torch.cuda.get_device_name(0) if device == "cuda" else None,
               cuda=torch.version.cuda, backbone_precision="float32", tf32=False,
               field_construction_precision="float64", modified_logit_precision="float32",
               parameter_count=sum(p.numel() for p in model.parameters()),
               model_files=EXPECTED, model_load_seconds=time.perf_counter() - started,
               parent_head_sha256=hashlib.sha256(model.embed_out.weight.detach().cpu()
                                                .numpy().tobytes()).hexdigest())
    return model, tok, env


class Observer:
    def __init__(self, model):
        self.model = model
        self.prefixes = 0
        self.tokens = 0
        self.batches = 0

    @torch.no_grad()
    def __call__(self, sequences):
        states, scores = [], []
        for offset in range(0, len(sequences), 16):
            seq = sequences[offset:offset + 16]
            device = self.model.device
            lens = torch.tensor([len(s) for s in seq], device=device)
            ids = torch.zeros(len(seq), int(lens.max()), dtype=torch.long, device=device)
            mask = torch.zeros_like(ids)
            for j, s in enumerate(seq):
                ids[j, :len(s)] = torch.tensor(s, device=device)
                mask[j, :len(s)] = 1
            all_h = self.model.gpt_neox(input_ids=ids, attention_mask=mask,
                                        use_cache=False).last_hidden_state
            hidden = all_h[torch.arange(len(seq), device=device), lens - 1]
            states.append(hidden.cpu().numpy().copy())
            scores.append(self.model.embed_out(hidden).cpu().numpy().copy())
            self.batches += 1
            self.prefixes += len(seq)
            self.tokens += sum(map(len, seq))
        return np.vstack(states), np.vstack(scores)

    def counts(self):
        return dict(prefixes=self.prefixes, tokens=self.tokens, batches=self.batches)


def rollout(observe, prompts, target, eos, arm=None, cohort=False):
    started = time.perf_counter()
    seq = [list(x) for x in prompts]
    answers = [[] for _ in seq]
    interventions = [0 for _ in seq]
    active = list(range(len(seq)))
    center = None
    for step in range(max(map(len, target)) + 2):
        if not active:
            break
        h, logits = observe([seq[i] for i in active])
        if cohort and step == 0:
            center = h.astype(np.float64).mean(axis=0)
        if arm is None:
            edited = np.zeros(len(active), dtype=bool)
        else:
            logits, edited = arm.apply(h, logits, first=step == 0, center=center)
        winners = logits.argmax(axis=1)
        again = []
        for i, token, changed in zip(active, winners, edited):
            token = int(token)
            answers[i].append(token)
            seq[i].append(token)
            interventions[i] += int(changed)
            if token != eos:
                again.append(i)
        active = again
    exact = [a == b for a, b in zip(answers, target)]
    return dict(exact_to_eos=sum(exact), n=len(seq),
                first_correct=sum(a[0] == b[0] for a, b in zip(answers, target)),
                wrong_with_intervention=sum(bool(n) and not ok for n, ok in zip(interventions, exact)),
                intervention_steps=sum(interventions), answers=answers,
                intervention_counts=interventions, seconds=time.perf_counter() - started)


def negative_check(arm, hidden, logits):
    edited, changed = arm.apply(hidden, logits, first=True)
    delta = edited - logits.astype(np.float64)
    return dict(n=len(hidden), intervention_rows=int(np.sum(changed)),
                top1_changes=int(np.sum(edited.argmax(axis=1) != logits.argmax(axis=1))),
                all_vocabulary_max_abs=float(np.max(np.abs(delta))),
                per_row_max_abs=np.max(np.abs(delta), axis=1).tolist())


def main():
    started = time.perf_counter()
    initial_cwd = Path.cwd()
    fixtures_dir = Path(__file__).parent / "fixtures"
    fixtures = {p.stem: json.loads(p.read_text()) for p in fixtures_dir.glob("*.json")}
    old = FrozenQ24(fixtures)
    model, tok, env = load_model()
    observe = Observer(model)
    encode = lambda x: tok.encode(x, add_special_tokens=False).ids
    target = [encode(" " + x) + [model.config.eos_token_id] for x in CODES]
    task = {"keys": KEYS, "codes": CODES, "train": TRAIN, "calibration": CALIBRATION,
            "test": TEST, "historical": HISTORICAL, "target_ids": target,
            "negatives": {s: negative_panel(s) for s in ["train", "calibration", "test"]}}
    save_json("task.json", task)
    progress("fresh_acquisition_start", environment=env)
    training, labels = [], []
    for template in TRAIN:
        for key, goal in zip(KEYS, target):
            prompt = encode(template.format(key=key))
            for step, token in enumerate(goal):
                training.append(prompt + goal[:step])
                labels.append(token)
    h, z = observe(training)
    labels = np.asarray(labels)
    gaps = np.maximum(0, z.max(axis=1).astype(float) - z[np.arange(len(z)), labels] + 3)
    neg_h, neg_z = observe([encode(x) for x in negative_panel("train")])
    per_template = sum(map(len, target))
    nuisance = np.vstack([h[i*per_template:(i+1)*per_template].astype(float)
                          - h[:per_template] for i in range(1, len(TRAIN))])
    np.savez_compressed("fresh_training.npz", hidden=h, labels=labels, gaps=gaps,
                        negative_hidden=neg_h, nuisance=nuisance,
                        target_logits=z[np.arange(len(z)), labels], maximum_logits=z.max(axis=1))
    del z, neg_z
    fields, rejected = {}, {}
    for rank in [0, 4, 16]:
        try:
            candidate = ConditionalField(h, labels, gaps, neg_h, nuisance, rank)
        except ValueError as exc:
            rejected[f"field_r{rank}"] = str(exc)
            progress("candidate_rejected", rank=rank, reason=str(exc))
            continue
        fields[f"field_r{rank}"] = candidate
        np.savez_compressed(f"candidate_r{rank}.npz", **candidate.arrays())
        progress("candidate_fitted", **candidate.report)
    calibration = {}
    cal_h, cal_z = observe([encode(x) for x in negative_panel("calibration")])
    for name, candidate in fields.items():
        generation = [rollout(observe, [encode(t.format(key=k)) for k in KEYS], target,
                              model.config.eos_token_id, candidate) for t in CALIBRATION]
        calibration[name] = dict(generation=generation,
                                 negatives=negative_check(candidate, cal_h, cal_z))
    eligible = [name for name in fields if calibration[name]["negatives"]["intervention_rows"] == 0]
    selected = max(eligible, key=lambda name: (
        sum(row["exact_to_eos"] for row in calibration[name]["generation"]),
        -fields[name].rank)) if eligible else "parent"
    frozen = dict(selected=selected, calibration=calibration,
                  candidate_sha256={name: file_sha(f"candidate_r{field.rank}.npz")
                                    for name, field in fields.items()},
                  task_sha256=file_sha("task.json"), frozen_unix=time.time(),
                  before_new_test_observations=True)
    save_json("selection.json", frozen)
    selection_sha = file_sha("selection.json")
    progress("selection_frozen", selected=selected, sha256=selection_sha)
    arms = {"parent": None, "q24_single": old, "q24_cohort": old, **fields}
    results = {}
    for panel, templates in [("training", TRAIN), ("historical", HISTORICAL), ("test", TEST)]:
        for name, arm in arms.items():
            rows = [rollout(observe, [encode(t.format(key=k)) for k in KEYS], target,
                            model.config.eos_token_id, arm, name == "q24_cohort") for t in templates]
            results[f"{panel}/{name}"] = rows
            progress("generation", panel=panel, arm=name,
                     exact=sum(r["exact_to_eos"] for r in rows), n=sum(r["n"] for r in rows))
    test_h, test_z = observe([encode(x) for x in negative_panel("test")])
    negatives = {name: negative_check(arm, test_h, test_z)
                 for name, arm in arms.items() if arm is not None and name != "q24_cohort"}
    # Cohort-assisted negative scores would require specifying its cohort policy;
    # do not silently score it as a single-input arm.
    np.savez_compressed("fresh_negative.npz", hidden=test_h, parent_top1=test_z.argmax(axis=1))
    report = dict(schema="hepta.pft.fresh-single-input.v1", environment=env,
                  source_sha256={n: file_sha(Path(__file__).parent / n) for n in ["live.py", "field.py"]},
                  fixture_sha256={p.name: file_sha(p) for p in fixtures_dir.glob("*.json")},
                  selection_sha256=selection_sha, selected=selected,
                  rejected_fields=rejected,
                  fields={n: a.report for n, a in fields.items()},
                  calibration=calibration, results=results, negatives=negatives,
                  observations=observe.counts(), seconds=time.perf_counter() - started,
                  whole_model_training=False, historical_weight_recovery=False,
                  production_adoption=False, actual_new_model_forward=True)
    save_json("results.json", report)
    if Path.cwd() != initial_cwd:
        raise RuntimeError("Worker changed provider artifact directory")
    progress("completed", selected=selected, seconds=report["seconds"])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
