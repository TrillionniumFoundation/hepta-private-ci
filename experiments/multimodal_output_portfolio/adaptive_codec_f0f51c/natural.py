"""Private EPIC16 development protocol. No raw data in public result.json."""

import argparse
import gzip
import hashlib
import itertools
import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path

import memory_codec as mc
import neural_media_codecs as codec
import numpy as np
import torch
from memory_inputs import Bank

from policy import DTYPE, MODES, PATHS, Portfolio, fit, pooled

WORD_SHA = "eade91558167fe09a481abf59e176af8643ad78678cc53dd5aeaf2a8b30fa332"
STATIC = tuple(p for n in range(5) for p in itertools.combinations(MODES, n))
ARMS = (("direct", 4.0), ("open", 4.0), ("qvi", 0.0), ("qvi", 4.0))
SEEDS = (17, 71, 131)
STEPS = 40
PRICE = (1.0 / 64, 1.0 / 32, 1.0 / 32, 1.0 / 16)


def dictionary(file):
    data = gzip.decompress(Path(file).read_bytes())
    if hashlib.sha256(data).hexdigest() != WORD_SHA:
        raise ValueError("TextBlob 0.19.0 en-spelling.txt required")
    result = defaultdict(list)
    for row in data.decode("utf8").splitlines():
        if row.startswith(";;;") or not row.strip():
            continue
        word, freq = row.split()
        if re.fullmatch("[a-z]+", word):
            result[len(word)].append((-int(freq), word.encode("ascii")))
    return {n: [w for _, w in sorted(v)] for n, v in result.items()}


def repair(memory, lexicon):
    """Fixed conditional decoders. Only missing positions can be written."""
    mode = memory.mode
    v = np.array(memory.values, dtype=np.float64)
    if mode == 0:
        holes = frozenset(memory.missing)
        for match in re.finditer(rb"[a-zA-Z_]+", memory.raw):
            token = match.group().lower()
            start = match.start()
            known = [(i, c) for i, c in enumerate(token) if start + i not in holes]
            if len(known) == len(token):
                continue
            word = next(
                (
                    w
                    for w in lexicon.get(len(token), ())
                    if all(w[i] == c for i, c in known)
                ),
                None,
            )
            if word:
                for i, c in enumerate(word):
                    if start + i in holes:
                        v[start + i] = c
    elif mode == 1:
        a = v.reshape(32, 32, 3)
        for _ in range(96):
            a[8:24, 8:24] = 0.25 * (
                a[7:23, 8:24] + a[9:25, 8:24] + a[8:24, 7:23] + a[8:24, 9:25]
            )
    elif mode == 2:
        # Continue only the local DC components, with a 10 ms taper to silence.
        taper = 1.0 - np.arange(1, 161) / 161.0
        v[4000:4160] = v[3840:4000].mean() * taper
        v[11840:12000] = v[12000:12160].mean() * taper[::-1]
    elif mode == 3:
        f = v.reshape(4, -1)
        f[1] = (2 * f[0] + f[3]) / 3.0
        f[2] = (f[0] + 2 * f[3]) / 3.0
    else:
        raise ValueError("unexpected mode")
    raw = mc.serialize_integers(mode, tuple(map(int, np.rint(v))))
    decoded = codec.decode(mode, raw)
    mc.assert_visible(memory, decoded)
    return raw, decoded


def freeze(file, data):
    with file.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if file.read_bytes() != data:
        raise OSError("private readback mismatch")


def as_json(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def construct(obs, lexicon, folder):
    decoded = []
    feedback = []
    for row in obs:
        raw_outputs = []
        events = []
        for mode, memory in enumerate(row.memories):
            raw, dec = repair(memory, lexicon)
            freeze(folder / f"sample{row.index}_{mode}.bin", raw)
            events.append(codec.feedback(mode, dec))
            raw_outputs.append((codec.decode(mode, memory.raw), dec))
        decoded.append(raw_outputs)
        feedback.append(events)
    return (
        decoded,
        torch.stack([o.embedding for o in obs]).double(),
        torch.tensor(feedback, dtype=DTYPE),
    )


def actual_paths(model, obs, lexicon, x, events, law, folder, tag):
    """Cold, target-free inference using only the requested repair(s)."""
    started = time.perf_counter()
    predicted = []
    for i, row in enumerate(obs):
        logits, state, d = model.begin(x[i : i + 1])
        first = logits.softmax(1)[0]
        # Deterministic execution for this audit, distinct from the stochastic objective.
        a = int(first.argmax())
        actions = []
        payloads = [m.raw for m in row.memories]
        if a != 4:
            actions.append(a)
            payloads[a], dec = repair(row.memories[a], lexicon)
            seen = torch.tensor([codec.feedback(a, dec)], dtype=DTYPE)
            if not torch.equal(seen[0], events[i, a]):
                raise ValueError("feedback mismatch")
            child = model.resume(state, d, torch.tensor([a]), seen).softmax(1)[0]
            if child[a] != 0:
                raise ValueError("repeated action")
            for b in range(5):
                if b == a:
                    continue
                j = PATHS.index((a,) if b == 4 else (a, b))
                if abs(float(first[a] * child[b] - law[i, j])) > 1e-12:
                    raise ValueError("conditional mismatch")
            b = int(child.argmax())
            if b != 4:
                actions.append(b)
                payloads[b], _ = repair(row.memories[b], lexicon)
        if abs(float(first[4] - law[i, 0])) > 1e-12:
            raise ValueError("stop mismatch")
        for mode, raw in enumerate(payloads):
            file = folder / f"{tag}_{i}_{mode}.bin"
            freeze(file, raw)
            expected = (
                (folder / f"sample{row.index}_{mode}.bin").read_bytes()
                if mode in actions
                else row.memories[mode].raw
            )
            if raw != expected:
                raise ValueError("cold bytes differ")
        predicted.append(PATHS.index(tuple(actions)))
    return predicted, time.perf_counter() - started


def panels(obs, decoded, targets, paths, adaptive):
    q = []
    fees = []
    for row, outputs, target in zip(obs, decoded, targets, strict=True):
        mc.reward_corruption_check(row.memories, target)
        scores = [
            [float(codec.quality(a, outputs[a][k], target[a])) for k in (0, 1)]
            for a in MODES
        ]
        q.append([[scores[a][int(a in path)] for a in MODES] for path in paths])
        charges = []
        for path in paths:
            # Retain the historical flat initial charge for any learned control
            # or static generation. Pay to revisit after the first action.
            price = (
                1 / 1024
                + sum(
                    m.visible_count if a in path else len(m.raw)
                    for a, m in enumerate(row.memories)
                )
                / 2**24
            )
            price += 1 / 8 if adaptive or path else 0
            price += 1 / 32 if adaptive and path else 0
            price += PRICE[path[1]] if adaptive and len(path) == 2 else 1 / 256
            charges.append(price)
        fees.append(charges)
    q = torch.tensor(q, dtype=DTYPE)
    quality = q.sum(2) / 8 + q.amin(2) / 2
    return quality, torch.tensor(fees, dtype=DTYPE), q


def ce(utility, prob):
    return float(-torch.log((prob * torch.exp(-4 * utility)).sum(1).mean()) / 4)


def metrics(panel, prob):
    g, fee, q = panel
    if (
        prob.shape != g.shape
        or not torch.isfinite(prob).all()
        or prob.min() < 0
        or (prob.sum(1) - 1).abs().max() > 1.0e-11
    ):
        raise ValueError("invalid policy mass")
    return {
        "ce": ce(g - fee, prob),
        "gross_ce": ce(g, prob),
        "expected_fee": float((fee * prob).sum() / len(g)),
        "mean_quality": ((q * prob[:, :, None]).sum((0, 1)) / len(g)).tolist(),
        "stop_at_start": float(prob[:, 0].mean()),
    }


def pure(panel, choice):
    g = panel[0]
    index = torch.as_tensor(choice, dtype=torch.long).expand(len(g))
    return torch.nn.functional.one_hot(index, g.shape[1]).double()


def upper(panel, copy_reward):
    g, fee, _ = panel
    best = (g - fee).amax(1)
    # Upper envelope allows the target to be seen before control. Never deploy it.
    base = float(-torch.log(torch.exp(-4 * copy_reward).mean()) / 4)
    premium = fee

    def difference(scale):
        value = (g - scale * premium).amax(1)
        return float(-torch.log(torch.exp(-4 * value).mean()) / 4) - base

    left, right = 0.0, 2.0
    if difference(right) > 0:
        raise ArithmeticError("unbracketed price frontier")
    crossing = None
    if difference(0.0) >= 0.0:
        for _ in range(52):
            mid = (left + right) / 2
            if difference(mid) > 0:
                left = mid
            else:
                right = mid
        crossing = [left, right]
    return {
        "clairvoyant_ce": float(-torch.log(torch.exp(-4 * best).mean()) / 4),
        "clairvoyant_gross_ce": difference(0.0) + base,
        "beats_copy_count": int((best > copy_reward).sum()),
        "break_even_vs_fixed_original_copy_price": crossing,
        "clairvoyant_with_free_bypass_ce": float(
            -torch.log(torch.exp(-4 * torch.maximum(best, copy_reward)).mean()) / 4
        ),
    }


def arm_name(variant, eta, seed):
    return f"{variant}_eta{int(eta)}_s{seed}"


def run(root, words, out):
    started = time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    bank = Bank(root)
    lex = dictionary(words)
    out.mkdir(mode=0o700)
    report = {
        "profile": "epic16-development-adaptive-v1",
        "torch": str(torch.__version__),
        "numpy": np.__version__,
        "contexts_per_split": 8,
        "independent_confirmation": False,
        "seeds": list(SEEDS),
        "steps": STEPS,
        "dictionary_sha256": WORD_SHA,
    }
    locked = None
    for split in ("train", "eval"):
        before = time.perf_counter()
        folder = out / split
        folder.mkdir(mode=0o700)
        obs = bank.observations(split)
        decoded, x, fb = construct(obs, lex, folder)
        prepared = time.perf_counter()
        if split == "eval":
            seal = json.loads((out / "seal.json").read_bytes())
            if seal != locked:
                raise ValueError("selection changed")
            laws, cold = reload_all(out, folder, obs, lex, x, fb, seal)
        targets = bank.reward_targets(split)
        static = panels(obs, decoded, targets, STATIC, False)
        dynamic = panels(obs, decoded, targets, PATHS, True)
        copy_reward = (static[0] - static[1])[:, 0]
        static_metrics = [metrics(static, pure(static, j)) for j in range(len(STATIC))]
        block = {
            "static": {
                "".join(map(str, p)) or "copy": m
                for p, m in zip(STATIC, static_metrics, strict=True)
            },
            "upper": upper(dynamic, copy_reward),
            "generation_archive_s": prepared - before,
        }
        expected = 0.736392619049 if split == "train" else 0.730211124380
        if abs(static_metrics[0]["ce"] - expected) > 1e-11:
            raise ValueError("copy reference did not match")
        if split == "train":
            selected = max(range(len(STATIC)), key=lambda j: static_metrics[j]["ce"])
            logs = {}
            frozen = {}
            scores = {}
            for kind, eta in ARMS:
                for seed in SEEDS:
                    tag = arm_name(kind, eta, seed)
                    model = Portfolio(kind, seed)
                    begin = time.perf_counter()
                    logs[tag] = fit(
                        model, x, fb, dynamic[0] - dynamic[1], eta, STEPS, 0.0125
                    )
                    logs[tag]["fit_s"] = time.perf_counter() - begin
                    with torch.no_grad():
                        scores[tag] = float(
                            pooled(model(x, fb), dynamic[0] - dynamic[1], 4.0)
                        )
                    with (out / (tag + ".pt")).open("xb") as f:
                        torch.save(model.state_dict(), f)
                    frozen[tag] = hashlib.sha256(
                        (out / (tag + ".pt")).read_bytes()
                    ).hexdigest()
            best = max(scores, key=scores.get)
            locked = {
                "static": selected,
                "dynamic": best,
                "deploy": best
                if scores[best] > static_metrics[selected]["ce"]
                else "static",
                "hashes": frozen,
            }
            freeze(out / "seal.json", as_json(locked))
            report["training"] = logs
            report["selection"] = {k: v for k, v in locked.items() if k != "hashes"}
            laws, cold = reload_all(out, folder, obs, lex, x, fb, locked)
        block["selected_static"] = static_metrics[locked["static"]]
        block["learned"] = {tag: metrics(dynamic, p) for tag, p in laws.items()}
        block["greedy"] = {
            tag: {
                **metrics(dynamic, pure(dynamic, idx)),
                "eight_paths_and_readback_s": seconds,
            }
            for tag, (idx, seconds) in cold.items()
        }
        block["deployment_rule"] = (
            block["selected_static"]
            if locked["deploy"] == "static"
            else block["learned"][locked["deploy"]]
        )
        block["total_s"] = time.perf_counter() - before
        report[split] = block
        bank.postcheck()
        freeze(out / (split + ".json"), as_json(block))
    report["wall_s"] = time.perf_counter() - started
    freeze(out / "result.json", as_json(report))
    print(
        "complete",
        hashlib.sha256((out / "result.json").read_bytes()).hexdigest(),
        report["wall_s"],
    )


@torch.no_grad()
def reload_all(out, folder, obs, lex, x, fb, seal):
    laws = {}
    cold = {}
    for kind, eta in ARMS:
        for seed in SEEDS:
            tag = arm_name(kind, eta, seed)
            checkpoint = out / (tag + ".pt")
            if (
                hashlib.sha256(checkpoint.read_bytes()).hexdigest()
                != seal["hashes"][tag]
            ):
                raise ValueError("invalid checkpoint")
            m = Portfolio(kind, seed)
            m.load_state_dict(torch.load(checkpoint, weights_only=True), strict=True)
            m.eval()
            laws[tag] = m(x, fb).exp()
            cold[tag] = actual_paths(m, obs, lex, x, fb, laws[tag], folder, tag)
    return laws, cold


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("words", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.root, args.words, args.out)
