"""Finite positive checks for the ranked merge, owner quotas and wire accounting."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quartile import report


def require(test, what):
    if not test:
        raise ValueError(what)


def ranked(rows):
    # Stable score pass after a separate ID sort, independent of the heap order.
    return sorted(sorted(rows), key=lambda row: row[1], reverse=True)


def length(message):
    return 1 + len(json.dumps(message, ensure_ascii=True, separators=(",", ":")).encode("utf-8"))


def check_messages(shards, result, top):
    size = {name: len(rows) for name, rows in shards.items()}
    owner = {a: name for name, rows in shards.items() for a, _ in rows}
    selected = Counter(owner[a] for a, _ in top)
    last = owner[top[-1][0]]
    m, k, batch = len(shards), result["k"], result["batch_size"]
    for label, traffic in result["traffic"].items():
        prior = Counter()
        req = resp = rows = calls = 0
        kind = "sum" if label == "local_sums" else "rows"
        for round_index, wave in enumerate(traffic["trace"]):
            if round_index == 0:
                require([msg["owner"] for msg in wave] == sorted(shards), "initial fan-out")
            else:
                require(len(wave) == 1 and label == "merge", "serial continuation")
            for msg in wave:
                name, start, count = msg["owner"], msg["offset"], msg["count"]
                require(start == prior[name] and count > 0, "consecutive nonempty ranges")
                n = size[name]
                desired = {"full": n, "local_sums": n // 4, "local": n // 4,
                           "merge": min(batch, min(n, k) - start), "capped": min(n, k)}[label]
                require(desired == count, "page size")
                part = ranked(shards[name])[start:start + count]
                value = sum(v for _, v in part) if kind == "sum" else part
                sent = length([kind, name, start, count])
                received = length([name, start, value])
                records = count if kind == "rows" else 0
                require((sent, received, records) ==
                        (msg["request_bytes"], msg["response_bytes"], msg["rows"]), "wire message")
                prior[name] += count
                req += sent
                resp += received
                rows += records
                calls += 1
        require(calls == traffic["requests"] == traffic["responses"], "call count")
        require(req == traffic["request_bytes"] and resp == traffic["response_bytes"] and
                req + resp == traffic["wire_bytes"] and rows == traffic["rows"], "traffic")
        require(traffic["rounds"] == len(traffic["trace"]) == 1 + calls - m, "round count")
        if label == "merge":
            for name, n in size.items():
                consumed_before_last = selected[name] - int(last == name)
                pages = 1 + consumed_before_last // batch
                require(prior[name] == min(k, n, batch * pages), "exact selected-prefix cost")
            require(k <= rows <= min(sum(min(n, k) for n in size.values()), k + m * batch - 1),
                    "article bound")
            require(traffic["rounds"] <= 1 + (k - 1) // batch, "round bound")


def audit(shards, batch):
    all_rows = [row for rows in shards.values() for row in rows]
    k = len(all_rows) // 4
    target = ranked(all_rows)[:k]
    local = ranked([row for rows in shards.values() for row in ranked(rows)[:len(rows) // 4]])
    outcome = report(shards, batch)
    require(outcome["n"] == len(all_rows) and outcome["k"] == k, "sizes")
    for name, rows in (("global", target), ("local", local)):
        total = sum(v for _, v in rows)
        expect = dict(ids=[a for a, _ in rows], sum=total, mean_numerator=total, mean_denominator=k)
        require(outcome[name] == expect, "ranked summary")
    gap = outcome["global"]["sum"] - outcome["local"]["sum"]
    missing = len(set(target) - set(local))
    score_range = max(d for _, d in all_rows) - min(d for _, d in all_rows)
    require(0 <= gap <= missing * score_range and missing * 4 <= 3 * k, "bias bound")
    require((gap, k) == (outcome["bias_numerator"], outcome["bias_denominator"]), "bias sign")
    value = sum(Fraction(sum(v for _, v in ranked(rows)[:len(rows)//4]), len(rows)//4)
                for rows in shards.values()) / len(shards)
    expected = Fraction(outcome["global"]["sum"], k) - value
    require(outcome["unweighted_owner_mean"] ==
            dict(numerator=value.numerator, denominator=value.denominator), "equal owner mean")
    require(outcome["global_minus_unweighted"] ==
            dict(numerator=expected.numerator, denominator=expected.denominator), "equal owner gap")
    check_messages(shards, outcome, target)
    return outcome


def exhaustive():
    hist = Counter()
    tie_only = 0
    trials = 0
    for scores in product((-1, 0, 1), repeat=8):
        shards = {i: [(a, scores[a]) for a in reversed(range(i, 8, 2))] for i in (1, 0)}
        # Enumerate all 28 pairs, maximizing the sum and then minimizing IDs.
        winner = min(combinations(range(8), 2), key=lambda pair: (-(scores[pair[0]] + scores[pair[1]]), pair))
        for batch in (1, 2, 5):
            result = report(shards, batch)
            require(tuple(sorted(result["global"]["ids"])) == winner, "exact maximum over pairs")
            quota_ids = [min(range(i, 8, 2), key=lambda a: (-scores[a], a)) for i in (0, 1)]
            require(sorted(result["local"]["ids"]) == sorted(quota_ids), "one per owner")
            expected_gap = sum(scores[a] for a in winner) - sum(scores[a] for a in quota_ids)
            require(result["bias_numerator"] == expected_gap and result["bias_denominator"] == 2, "gap")
            trials += 1
        hist[expected_gap] += 1
        tie_only += int(expected_gap == 0 and sorted(quota_ids) != list(winner))
    return dict(assignments=sum(hist.values()), pairs_per_assignment=28, batch_trials=trials,
                gap_numerator_at_k2={str(g): hist[g] for g in sorted(hist)},
                equal_means_different_ids=tie_only)


def random_trials():
    rng = random.Random(253)
    checks = 0
    for i in range(128):
        shards = {}
        serial = 0
        for j in range(rng.randint(1, 7)):
            name = f"group-{j}" if i % 2 else j
            table = []
            for _ in range(4 * rng.randint(1, 6)):
                article = f"文-{serial:04d}" if i % 3 else serial
                table.append((article, rng.randint(-19, 19)))
                serial += 1
            rng.shuffle(table)
            shards[name] = table
        for batch in (1, 2, 3, 8, 256):
            audit(shards, batch)
            checks += 1
    return dict(seed=253, assignments=128, batch_trials=checks)


def compact(traffic):
    return {name: value for name, value in traffic.items() if name != "trace"}


def scenario(shards):
    demo = audit(shards, 2)
    traffic = demo.pop("traffic")
    demo["batch_2_trace"] = traffic["merge"]["trace"]
    demo["baselines"] = {name: compact(t) for name, t in traffic.items() if name != "merge"}
    demo["merge_by_batch"] = {str(b): compact(audit(shards, b)["traffic"]["merge"])
                              for b in (1, 2, 4, 8, 16, 64)}
    return demo


def verify():
    concentrated = {i: [(a, 100 if i == 0 else 0) for a in range(16*i, 16*i+16)] for i in range(4)}
    spread = {i: [(a, 100 - a // 4) for a in range(i, 64, 4)] for i in range(4)}
    unequal = {0: [(a, 10) for a in range(4)], 1: [(a, 0) for a in range(4, 40)]}
    unequal_result = audit(unequal, 2)
    unequal_result.pop("traffic")
    return dict(schema="article-upper-quarter-v1", synthetic=True, finite=exhaustive(),
                randomized=random_trials(), concentrated=scenario(concentrated), spread=scenario(spread),
                unequal=unequal_result)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
