"""Check a frozen replay via rational candidate scores and a prefix excess identity.

Uses the same public input projection and prior tables. Does not invoke Monitor, its
threshold implementation or the pipe to compute the independent counts.
"""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from ..telemetry import corpus
from .data import HERE, load, prepare, totals
from .limits import limits, prefix, random_order

HALF = Fraction(1, 2)


def selected(rule, version, method, repeated, history, prior):
    if rule == "first":
        return True
    if rule == "none":
        return False
    if rule == "unknown":
        return method == 13
    if rule == "repeat":
        return repeated
    if rule == "either":
        return repeated or method == 13
    if rule == "role" and version in range(8):
        return repeated or (method == 13 and version % 2 == 0)
    if rule != "open" and not repeated and method != 13:
        return False
    failures, normal = (history[method, repeated, flag] for flag in (True, False))
    rate = Fraction(2*failures+1, 2*(normal+failures+1))
    if prior:
        pos = 4*method+2*int(repeated)
        n, e = prior[pos:pos+2]
        source = Fraction(2*e+1, 2*(n+1))
        weight = normal+failures+1
        rate = source if rule == "static" else (weight*rate+8*source)/(weight+8)
    return rate >= HALF


def candidates(stream, rule, version, prior):
    history = Counter()
    for task in stream:
        for trial in task:
            previous, guess = set(), None
            count = errors = 0
            first = False
            for batch in trial:
                flags = tuple(selected(rule, version, m, m in previous, history, prior)
                              for m, _ in batch) if guess is None else (False,)*len(batch)
                for (method, label), flag in zip(batch, flags, strict=True):
                    bad = label == 0
                    if flag and guess is None:
                        guess = bad
                        first = bad and errors == 0
                    history[method, method in previous, bad] += 1
                    count += 1
                    errors += bad
                previous.update(m for m, y in batch if y == 0)
            yield guess, first, count, errors


def checked(rows, step, reference):
    flags = tuple(v[0] for v in rows)
    offers, misses, t = flags.count(True), flags.count(False), len(flags)
    cap = tuple(1+i//step for i in range(t))
    counts = prefix(flags, cap)
    f, k, denied, blocked = counts[-1]
    low, high = limits(t, offers, misses, step)[f]
    assert low <= k <= high
    check = dict(
        trials=t, empty=sum(v[2] == 0 for v in rows), opportunity=sum(v[3] > 0 for v in rows),
        calls=sum(v[2] for v in rows), errors=sum(v[3] for v in rows), alerts=f+k, hits=k,
        false=f, blocked=denied+blocked, blocked_hit=blocked,
        first_error_hit=sum(v[1] and counts[i][1] > (counts[i-1][1] if i else 0) for i, v in enumerate(rows)),
        prefix_peak=int(any(result[0] == b for result, b in zip(counts, cap, strict=True))))
    assert check == dict(reference)
    return dict(eligible_hit=offers, eligible_false=misses, low=low, high=high,
                quota_loss=blocked, wrong_candidate_or_no_hit=check["opportunity"]-offers,
                excess_errors=check["errors"]-check["opportunity"])


def validate(data, training, codes, results):
    assert set(data) == set(training) == set(results)
    checks, groups = 0, {}
    for owner, report in results.items():
        src, version = data[owner], codes[owner]
        output = {}
        for rule, row in report["main"].items():
            prior = totals(prepare(owner, training, codes, rule))
            raw = tuple(candidates(src, rule, version, prior))
            item = checked(raw, 16, row["counts"])
            t = len(raw)
            dist = random_order(t, item["eligible_hit"], item["eligible_false"], 16)
            item["permuted_hit"] = round(float(sum(p*k for p, k in dist.values())), 6)
            item["permuted_false"] = round(float(sum(p*f for f, (p, k) in dist.items())), 6)
            output[rule] = item
            checks += 1
            for condition, d in (("unlimited", 1), ("wide", 8), ("tight", 32), ("reverse", 16)):
                panel = report["controls"][condition]
                if rule in panel:
                    sequence = tuple(candidates(reversed(src), rule, version, prior)) if condition == "reverse" else raw
                    checked(sequence, d, panel[rule])
                    checks += 1
            for size in (3, 4):
                panel = report["controls"]["matched"+str(size)]
                if rule in panel:
                    prior_ = totals(prepare(owner, training, codes, rule, size))
                    assert panel[rule]["rows"] == sum(prior_[::2])
                    checked(tuple(candidates(src, rule, version, prior_)), 16, panel[rule]["counts"])
                    checks += 1
        groups[owner] = output
    return {"checks": checks, "main": groups}


def run(repo):
    results = json.loads((HERE/"results.json").read_text())["targets"]
    train, codes, lock = load(repo)
    assert lock == json.loads((HERE/"lock.json").read_text())
    data, _ = corpus.load(repo, False)
    return validate(data, train, codes, results)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True))
