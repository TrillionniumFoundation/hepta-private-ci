"""Fit a frozen local posterior and encode validation moments from visible histories."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess

import numpy as np

from prefix import task_root
from transfer_domain.freeze import empty_audit, project
from transfer_domain.visibility import agent_view
from .selector import K, check, decode, encode


COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
GENERATOR = "ade39493be54aad326a4c65295f77fe09780329b"
PINS = {
    "airline": ("cfd3fc81927dab2ed942251ee5b4066e6a78cb1c",
                "41788956547a100fb8e34baf159f36dd1f07f0765798a5fdaf917576c5dba9d0", 50),
    "retail": ("8a55836aa5e9ed735c9900c0e357b1dd80f71c28",
               "6d6badb43b716adca31591b0b40e15fd493b49adddaa8e2c47035bb557549257", 114),
    "telecom": ("dbf2417f7878315b80fc9c9605a9dbf93fe04fd6",
                "04fad1a6fb3ff8804be31c54cf5a993b64868e37683c226e014e7adbf60841d9", 114),
}


def archive(repo, domain):
    oid, sha, expected = PINS[domain]
    path = ("data/tau2/results/final/gpt-4.1-mini-2025-04-14_" + domain +
            "_base_gpt-4.1-2025-04-14_4trials.json")
    cmd = ["git", "--no-lazy-fetch", "-C", str(Path(repo))]
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    actual = subprocess.check_output(cmd + ["rev-parse", COMMIT + ":" + path], env=env)
    check(actual.decode().strip() == oid, "git object")
    raw = subprocess.check_output(cmd + ["cat-file", "blob", oid], env=env)
    check(hashlib.sha256(raw).hexdigest() == sha, "content pin")
    data = json.loads(raw)
    info = data["info"]
    check(info["git_commit"] == GENERATOR and
          info["agent_info"]["llm"] == "gpt-4.1-mini-2025-04-14" and
          info["agent_info"]["implementation"] == "llm_agent" and
          info["user_info"]["llm"] == "gpt-4.1-2025-04-14", "provenance")
    episodes = data["simulations"]
    by_trial = {(task_root(domain, e["task_id"]), e["trial"]): e for e in episodes}
    keys = sorted({key for key, _ in by_trial})
    check(len(keys) == expected and len(episodes) == len(by_trial) == expected * 4 and
          all((key, i) in by_trial for key in keys for i in range(4)), "trial inventory")
    return keys, by_trial


def split(keys):
    n = len(keys)
    parts = keys[:n // 3], keys[n // 3:2 * n // 3], keys[2 * n // 3:]
    check(sum(map(len, parts)) == len(set(keys)) == n, "task collision")
    return parts


@dataclass(frozen=True)
class Inputs:
    raw: tuple
    bins: np.ndarray
    task: np.ndarray
    n: int


@dataclass(frozen=True)
class Panel:
    inputs: Inputs
    y: np.ndarray


def panel(episodes, audit):
    raw, tasks, labels = [], [], []
    for j, ep in enumerate(agent_view(episodes)):
        before = len(raw)
        for bits, y in project(ep, audit):
            raw.append(bytes(bits))
            tasks.append(j)
            labels.append(y)
        audit["empty_episodes"] += int(before == len(raw))
    check(raw and all(len(x) == 64 for x in raw), "no inputs")
    matrix = np.asarray([list(key) for key in raw], dtype=int)
    bins = matrix[:, [0, 11, 2, 3, 4, 5]] @ np.array([32, 16, 8, 4, 2, 1])
    return Panel(Inputs(tuple(raw), bins, np.array(tasks), len(episodes)), np.array(labels))


def load(repo, stage):
    # Reopen pinned archives only after topology and all predictions' parameters
    # have been fixed. The suffix labels never enter fitting or packet creation.
    check(stage in ("fit", "score"), "stage")
    groups, coverage = [], {}
    for domain in PINS:
        keys, index = archive(repo, domain)
        fit_ids, validation, test = split(keys)
        chosen = {"fit": fit_ids, "validation": validation} if stage == "fit" else {"score": test}
        report = {}
        bundles = []
        for name, subset in chosen.items():
            audit = empty_audit()
            trials = [panel([index[k, i] for k in subset], audit) for i in range(4)]
            check(audit["user_invocations"] == 0, "user-side tool request")
            report[name] = dict(tasks=len(subset), episodes=4 * len(subset),
                                rows=sum(len(t.y) for t in trials), **audit)
            bundles.append(trials)
        groups.extend(zip(*bundles, strict=True))
        coverage[domain] = report
        del index
    return groups, coverage


def weight(inputs):
    sizes = np.bincount(inputs.task, minlength=inputs.n)
    return 1. / (sizes[inputs.task] * np.count_nonzero(sizes))


def count(bins, values, k):
    return np.bincount(bins, weights=values, minlength=k)


@dataclass(frozen=True)
class Model:
    prior: np.ndarray
    counts: Counter
    positive: Counter

    def predict(self, inputs):
        n = np.fromiter((self.counts[k] for k in inputs.raw), dtype=float)
        total = np.fromiter((self.positive[k] for k in inputs.raw), dtype=float)
        s = 4 / (n + 4)
        q = (total + 4 * self.prior[inputs.bins]) / (n + 4)
        return q, s


def fit(*parts):
    bins = np.concatenate([p.inputs.bins for p in parts])
    labels = np.concatenate([p.y for p in parts])
    coarse = (count(bins // 8, labels, 8) + 2) / (count(bins // 8, None, 8) + 4)
    fine = (count(bins, labels, K) + 4 * np.repeat(coarse, 8)) / (count(bins, None, K) + 4)
    return Model(np.rint(fine * 65535) / 65535, Counter(k for part in parts for k in part.inputs.raw),
                 Counter(k for part in parts for k, y in zip(part.inputs.raw, part.y, strict=True) if y))


def packet(model, validation):
    p = validation.inputs
    q, s = model.predict(p)
    masses = weight(p)
    a = count(p.bins, masses * (validation.y - q) * s, K)
    b = count(p.bins, masses * s**2, K)
    raw = encode(model.prior, a, b)
    check(np.array_equal(decode(raw)[0], model.prior), "quantization drift")
    return raw
