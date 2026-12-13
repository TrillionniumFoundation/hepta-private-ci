"""Offline role ablation, deterministic audit replay and equivalence classes."""
import argparse
import collections
import concurrent.futures
import csv
import hashlib
import io
import json
import math
import statistics

from game import ALL, EXTRA, HERE, PANELS, ROLES, check_reference, data, read, reference, replay


def csv_text(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()


def table(path, text, generate):
    if generate:
        path.write_bytes(text.encode())
    assert path.read_bytes() == text.encode(), path


def analyze(item):
    group, name, windows = item
    assert len(windows) == 6
    actions, gate = check_reference(reference(), windows)
    for pms in range(7):
        actions.update(replay(windows, pms))
    for v in EXTRA:
        actions.update(replay(windows, 7, v))
    actions["gate"] = gate
    truth = [bytes(x >> 7 for x in bytes.fromhex(h)[n:]) for n, h, _, _ in windows]
    assert all(len(a) == len(b) for a, b in zip(gate, truth, strict=True))
    return group, name, truth, actions


def panel(name, series):
    mask_rows = []
    distributions = {}
    all_keys = list(range(128)) + EXTRA + ["gate"]
    groups = collections.defaultdict(list)
    for i, (group, _, _, _) in enumerate(series):
        groups[group].append(i)
    N = sum(sum(map(len, yy)) for _, _, yy, _ in series)
    for k in all_keys:
        rates = []
        hits = up = down = unsafe = 0
        floor = 0
        digest = hashlib.sha256()
        for _, _, truth, choices in series:
            accuracy = 0
            for yy, yhat, full, gate in zip(truth, choices[k], choices[ALL], choices["gate"], strict=True):
                assert len(yy) == len(yhat) == len(full) == len(gate)
                digest.update(yhat)
                score = low = balance = 0
                for y, a, f, b in zip(yy, yhat, full, gate):
                    ok = a == y
                    score += ok
                    balance += ok - (b == y)
                    if balance < low:
                        low = balance
                    if f != a:
                        up += not ok
                        down += ok
                unsafe += low < -1
                floor = min(floor, low)
                accuracy += score / len(yy)
                hits += score
            rates.append(accuracy / len(truth))
        if isinstance(k, int) and k & 32:
            assert floor >= -1
        macro = [statistics.fmean(rates[i] for i in members) for members in groups.values()]
        distributions[k] = macro
        roles = "".join(role for j, role in enumerate(ROLES) if k & (1 << j)) if type(k) is int else ""
        mask_rows.append(dict(panel=name, key=k, active=roles, clusters=len(groups), series=len(series),
                             observations=N, hits=hits, macro_pct="%.9f" % (100 * statistics.fmean(macro)),
                             gain_full=up, loss_full=down, unsafe_windows=unsafe, worst_prefix=floor,
                             action_sha256=digest.hexdigest()))
    full = mask_rows[ALL]
    for v in mask_rows:
        assert full["hits"] - v["hits"] == v["gain_full"] - v["loss_full"]
    effect = []
    for j, role in enumerate(ROLES):
        bit = 1 << j
        exclude = ALL ^ bit
        delta = [100 * (a - b) for a, b in zip(distributions[ALL], distributions[exclude])]
        mu = statistics.fmean(delta)
        leave = [(sum(delta) - z)/(len(delta)-1) for z in delta]
        phi = sum(100 * (statistics.fmean(distributions[k | bit]) - statistics.fmean(distributions[k]))
                  / (7 * math.comb(6, k.bit_count())) for k in range(128) if not k & bit)
        variant = mask_rows[128 + j]
        effect.append(dict(panel=name, role=role, full_minus_off_pp="%.9f" % mu,
                           min_leave1_pp="%.9f" % min(leave), max_leave1_pp="%.9f" % max(leave),
                           wins=sum(z>1e-13 for z in delta), ties=sum(abs(z)<=1e-13 for z in delta),
                           losses=sum(z< -1e-13 for z in delta),
                           full_gains=mask_rows[exclude]["gain_full"], full_losses=mask_rows[exclude]["loss_full"],
                           shapley_pp="%.9f" % phi, full_minus_perturbed_pp="%.9f" % (
                               100 * statistics.fmean(distributions[ALL]) -
                               100 * statistics.fmean(distributions[variant["key"]]))))
    budget = 100 * (statistics.fmean(distributions[ALL]) - statistics.fmean(distributions[0]))
    assert abs(sum(float(e["shapley_pp"]) for e in effect) - budget) < 1e-7
    # Equality of SHA256 is used for grouping only. Confirm identical schedules byte for byte.
    buckets = {}
    for r in mask_rows[:128]:
        k = r["key"]
        other = buckets.setdefault(r["action_sha256"], k)
        if other != k:
            assert all(y[k] == y[other] for _, _, _, y in series)
    reproducing = [r["key"] for r in mask_rows[:128] if r["action_sha256"] == full["action_sha256"]]
    outcome = dict(series=len(series), groups=len(groups), observations=N, full_hits=full["hits"],
                   gate_hits=mask_rows[-1]["hits"], distinct_schedules=len(buckets),
                   matches_full=reproducing, minimum_flags=min(k.bit_count() for k in reproducing))
    return mask_rows, effect, outcome


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    args = ap.parse_args()
    masks, effects, panels = [], [], {}
    def add(key, series):
        rows, roles, values = panel(key, series)
        masks.extend(rows)
        effects.extend(roles)
        panels[key] = values
        print(key, values, flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for key in PANELS:
            records = list(pool.map(analyze, data(key), chunksize=3))
            add(key, records)
            if key == "hour193":
                memberships = json.loads(read("clusters.json",
                    "beef62bbda14d7afcaa22aa289e725874e2bf0ef6841f7f4866d188a5cb8c759"))
                ids = memberships["membership"]["prefix180_0.9"]
                # In the pinned connected-component numbering the new clusters
                # are 122..226. Only 5 and 12 connect to historical rows.
                assert set(ids) == {5, 12, *range(122, 227)}
                filtered = [(i, name, truth, choices) for i, (_, name, truth, choices)
                            in zip(ids, records, strict=True) if i >= 122]
                assert len(filtered) == 107
                add("hour193_filtered", filtered)
    table(HERE / "masks.csv", csv_text(masks), args.generate)
    table(HERE / "effects.csv", csv_text(effects), args.generate)
    table(HERE / "counts.json", json.dumps(panels, sort_keys=True, indent=2) + "\n", args.generate)


if __name__ == "__main__":
    main()
