"""Paired, budgeted evaluations on delivered clips. No ASR data enter either selector."""
import hashlib
import json
import re

import numpy as np

from corpus import inputs, facts, ROOT
from draft import digest, params
from speech import BASE, lines
from slots import allocate, parse
from inspect_media import visible

TEXT, WAV, AAC, IMAGE, BOTH, STRICT, COMPRESSED = range(7)
FIELDS = ("text", "wav", "aac", "picture", "joint", "both_asr", "joint_aac")
PANEL = inputs()


def records(name):
    return list(map(json.loads, (ROOT / name).read_text().splitlines()))


def read(part):
    media = records(f"{part}_media.jsonl")
    header, *asr = records(f"{part}_asr.jsonl")
    acoustic = records(f"{part}_aac.jsonl")
    assert header["whisper_base_sha1"] == BASE and header["voice"] == "slt"
    evidence = []
    comments = {"raw": [], "wav": [], "aac": []}
    for row, text, clip, spoken, heard in zip(PANEL, lines(part), media, asr, acoustic, strict=True):
        i = row["id"]
        assert spoken[:2] == heard[:2] == [part, i]
        assert (clip["part"], clip["row"]) == (part, i)
        h = clip["hashes"]
        assert h["text.txt"] == hashlib.sha256((text + "\n").encode()).hexdigest()
        assert h["speech.wav"] == spoken[3] and h["motion.mp4"] == heard[3]
        assert clip["read"] == [visible(row, v) for v in clip["ocr"]]
        assert len(clip["read"]) == 2
        slots = [parse(row, s) for s in (text, spoken[2], heard[2])]
        for k, result in zip(comments, slots, strict=True):
            comments[k].append(result)
        words, wav, aac = map(all, slots)
        picture = all(clip["read"]) and clip["geometry"] and clip["sync"]
        entire = words and wav and picture
        evidence.append([words, wav, aac, picture, entire, entire and aac, words and aac and picture])
    array = np.array(evidence, float)
    return array, dict(n=len(evidence), frames=sum(r["frames"] for r in media),
                       min_audio_corr=min(r["corr"] for r in media),
                       max_bar_error=max(r["error_px"] for r in media),
                       slots={key: np.sum(value, 0).tolist() for key, value in comments.items()},
                       misses={k: np.where(~v.astype(bool))[0].tolist()
                               for k, v in zip(FIELDS, array.T, strict=True)})


def verify_language():
    timing = []
    costs = []
    for part in ("draft", "edit"):
        header, *log = records(part + "s.jsonl")
        assert header == {"model": "qwen3:8b", "sha256": "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"}
        magnitude = []
        for row, (i, (text, sha, tokens, seconds, reason)), base in zip(PANEL, log, lines("draft"), strict=True):
            assert i == row["id"] and reason == "stop"
            assert digest(params(row, base if part == "edit" else None)) == sha
            sign, pct = facts(row)
            magnitude.append(re.findall(r"\b(\d+)%", text) == [str(pct)]
                             and re.findall(r"\b(rose|fell)\b", text) == [sign])
        token_counts = np.array([[a[2], a[3]] for _, a in log])
        costs.append(token_counts)
        timing.append(dict(part=part, seconds=float(np.sum(token_counts[:, 1]).round(4)),
                           completion_tokens=int(np.sum(token_counts[:, 0])),
                           signed_percent=sum(magnitude)))
    return timing, costs


def ce(rate):
    return np.log1p(np.expm1(3.) * (1 - rate)) / 3.


def summary(a):
    counts = a.sum(0)
    return dict(passes={k: float(n) for k, n in zip(FIELDS, counts, strict=True)},
                ce=float(ce(a[:, BOTH].mean())), ce_aac=float(ce(a[:, COMPRESSED].mean())))


def paired(a, b):
    rng = np.random.default_rng(21102)
    ix = rng.integers(0, len(PANEL) // 6, (9999, len(PANEL) // 6))
    def samples(val):
        return val.reshape(-1, 6, val.shape[1]).mean(1)[ix].mean(1)
    def entry(delta, boot):
        return [float(delta)] + np.quantile(boot, [.025, .975]).tolist()
    r, s = samples(a), samples(b)
    result = {}
    for index in (TEXT, BOTH, COMPRESSED):
        result[FIELDS[index]] = entry((a[:, index] - b[:, index]).mean(), r[:, index] - s[:, index])
    result["ce"] = entry(ce(a[:, BOTH].mean()) - ce(b[:, BOTH].mean()),
                         ce(r[:, BOTH]) - ce(s[:, BOTH]))
    return result


def language_selector():
    initial = lines("draft")
    return np.array([x for i in range(0, 60, 6)
                     for x in allocate(PANEL[i:i+6], initial[i:i+6])], float)


def event_selector():
    table = json.loads((ROOT / "numerical.json").read_text())
    p = table["event"]
    from event import order, rounded
    pred = np.array([r["pred"] for r in p["individual"]])
    assert rounded(pred.mean(0)).tolist() == p["predicted"] and order(pred) == p["review"]
    return np.isin(np.arange(60), p["review"]).astype(float)


def report(a, b, choice, label, costs=None):
    ones = np.ones(len(PANEL))
    quotas = choice.reshape(-1, 6).sum(1)
    assert quotas.max() <= 3.
    scheduled = np.tile([1., 1., 1., 0., 0., 0.], 10)
    uniform = ones * .5
    plans = dict(base=ones * 0, first_three=scheduled, random_three=uniform)
    if quotas.min() < 3:
        plans["first_matched"] = (np.arange(6)[None, :] < quotas[:, None]).astype(float).ravel()
        plans["random_matched"] = np.repeat(quotas / 6, 6)
    plans[label] = choice
    plans["all_edits"] = ones
    if label == "disagreement":
        invalid = 1. - a[:, TEXT]
        plans["truth_reference"] = invalid * (np.cumsum(invalid.reshape(-1, 6), 1) <= 3).ravel()
    outcome = {k: a + (b - a) * q[:, None] for k, q in plans.items()}
    details = {}
    for k, q in plans.items():
        details[k] = dict(summary(outcome[k]), revisions=float(q.sum().round(5)))
        if costs is not None:
            used = (costs[0] + q[:, None] * costs[1]).sum(0)
            details[k].update(completion_tokens=float(used[0]), generation_seconds=float(used[1].round(4)))
    contrasts = {k: paired(outcome[label], v) for k, v in outcome.items() if k != label}
    return dict(method=label, selected=np.where(choice == 1)[0].tolist(),
                by_policy=details, paired_against=contrasts)


def run():
    from types import SimpleNamespace
    selected, events = language_selector(), event_selector()
    timing, costs = verify_language()
    data, diagnostics = {}, {}
    for name in ("draft", "edit", "template", "event", "exact", "patch", "location"):
        data[name], diagnostics[name] = read(name)
    a = SimpleNamespace(**data)
    return dict(language=timing, unchanged=sum(x == y for x, y in zip(lines("draft"), lines("edit"), strict=True)),
                cases=diagnostics, summary={name: summary(rows) for name, rows in data.items()},
                qwen=report(a.draft, a.edit, selected, "feedback", costs),
                event=report(a.event, a.exact, events, "disagreement"),
                patch=report(a.draft, a.patch, selected, "feedback"),
                feedback_minus_template=paired(a.draft + (a.edit - a.draft) * selected[:, None], a.template))


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
