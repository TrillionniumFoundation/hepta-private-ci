"""Independent replay from pinned CLINC git blobs. No import from the experiment."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMMIT = "828f8093932c8fe6ca7936c3d2e52903b1c523de"
BLOBS = {"data_full": "7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa",
         "data_oos_plus": "35f422a52317d413b366d7a4dd8fbf6e56aca826",
         "domains": "60a74358e52060e60b6128ae4efe679e9d6ba69c"}
RISK = "57a5f2438a266ff3800700729f0b0bd5d75bc6db58488db9e4c6fa751392c07f"
SHIFTED = "d976e4f8f8f787dfb9b266ddc6487e9594f1c2edea9f77ab2cb1a5be9231d65c"
SHORT = {"user_name", "where_are_you_from"}   # Published aggregate counts only.
ANS = {"plain1": "retention/answers.txt", "plain2": "second/second.txt",
       "r1": "augmented/r1.txt", "r2": "augmented/r2.txt",
       "active1": "augmented/active1.txt", "active2": "augmented/active2.txt"}
OLD, NEW = list(ANS)[:4], list(ANS)[4:]
N, K = 5498, 549


def sha(data):
    return hashlib.sha256(data).hexdigest()


def corpus(repo, stem):
    obj = COMMIT + ":data/" + stem + ".json"
    data = subprocess.check_output(["git", "-C", repo, "cat-file", "blob", obj])
    ident = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    assert ident == BLOBS[stem]
    return json.loads(data)


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s).lower().split())


def project(repo):
    """Use validation/test text only. Merge test partitions before sorting."""
    vocab = sorted(v for group in corpus(repo, "domains").values() for v in group)
    assert len(vocab) == len(set(vocab)) == 150
    full = corpus(repo, "data_full")
    groups = {s: [norm(row[0]) for key in (s, "oos_" + s) for row in full[key]]
              for s in ("train", "val", "test")}
    tr, va, te = [set(groups[s]) for s in ("train", "val", "test")]
    assert "" not in tr | va | te
    assert all(len(set(g)) == len(g) for g in groups.values())
    texts = sorted(te - tr - va, key=lambda x: sha(x.encode()))
    assert len(texts) == N
    train = {}
    excludes = va | te
    for key in ("train", "oos_train"):
        for t, y in full[key]:
            if norm(t) not in excludes:
                train[norm(t)] = y
    extra = {norm(row[0]) for row in corpus(repo, "data_oos_plus")["oos_train"]}
    extra -= tr | va | te | {""}
    assert len(extra) == 151
    train.update(dict.fromkeys(extra, "oos"))
    return vocab, texts, train


def frame(text):
    # Enumerate nonempty contiguous gaps [start, stop) with both endpoints fixed.
    t = tuple(re.findall("[a-z0-9']+|[^ ]", text))
    for start in range(1, len(t) - 1):
        for stop in range(start + 1, len(t)):
            yield t[:start], t[stop:]


def match(train, texts, auto):
    # Index the candidates instead of all training phrases.
    requests = defaultdict(list)
    for i in auto:
        for pair in frame(texts[i]):
            requests[pair].append(i)
    hits = defaultdict(Counter)
    for text, label in train.items():
        for pair in frame(text):
            if pair in requests:
                hits[pair][label] += 1
    return sorted((i, len(key[0]), len(key[1]), sum(m.values()))
                  for key, m in hits.items() if len(m) == 1 and "oos" not in m
                  for i in requests[key])


def plan(vocab, texts, train, risk):
    assert sha(risk) == RISK and len(risk) == 4 * N
    ranks, z, w = zip(*struct.iter_unpack(">HBB", risk))
    assert sorted(ranks) == list(range(N)) and max(z + w) < 150
    order = sorted(range(N), key=ranks.__getitem__)
    preds = [vocab[j] for j in z], [vocab[j] for j in w]
    left = {c: 2 if c in SHORT else 3 for c in vocab}
    auto = set()
    for i in order[:1220]:
        key = preds[0][i]
        if left[key]:
            left[key] -= 1
            auto.add(i)
    eligible = [i for i in order if i not in auto]
    paid = set(eligible[:K])
    support = match(train, texts, auto)
    incoming = {i for i, l, r, n in support if l + r >= 3}
    outgoing = set(eligible[:len(incoming)])
    final_auto = (auto - incoming) | outgoing
    final_paid = (paid - outgoing) | incoming
    assert len(auto) == len(final_auto) == 394
    assert len(incoming) == len(outgoing) == 35
    assert len(paid) == len(final_paid) == K and len(paid & final_paid) == 514
    assert auto | paid == final_auto | final_paid and not final_auto & final_paid
    return ranks, preds, auto, paid, final_auto, final_paid, support


def compare_prior(folder, texts, ranks, preds, auto, paid):
    """Optional cross-check against score columns. No access to target field."""
    files = ["cl-dual.csv.gz", "cl-small.csv.gz"]
    ids = [sha(t.encode()) for t in texts]
    for name, digest in zip(files, [
            "835fb94154803e0d5bd3e905b330a53217fbcaa2a69b1ce7f225840b21a0f9ea",
            "2ff72be30fa31b175f6c6c7532cddfa2494594d5b114770adc9c6a724d5d37a7"]):
        assert sha((folder / name).read_bytes()) == digest
    with gzip.open(folder / files[0], "rt") as f:
        score = [(r["id"], float(r["local_score"]), r["zclass"], r["wclass"],
                  int(r["local_free"])) for r in csv.DictReader(f)]
    assert [r[0] for r in score] == ids
    for place, i in enumerate(sorted(range(N), key=lambda i: (score[i][1], ids[i]))):
        assert ranks[i] == place
        assert score[i][2:] == (preds[0][i], preds[1][i], int(place < 1220))
    with gzip.open(folder / files[1], "rt") as f:
        assert [(row["id"], int(row["local"])) for row in csv.DictReader(f)] == [
            (ids[i], int(i in auto) + 2 * int(i in paid)) for i in range(N)]


def responses(raw, paid, vocab):
    order = sorted(paid)
    keep = {}
    for line in raw.decode().splitlines():
        if not line.strip():
            continue
        slot, label = line.split()
        j = int(slot)
        assert 1 <= j <= K and label in vocab and order[j-1] not in keep
        keep[order[j-1]] = label
    return keep


def as_csv(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode()


def audit(args):
    names, texts, train = project(args.repo)
    rr, preds, a, p, b, q, hits = plan(names, texts, train,
                                       (ROOT / "retention/incumbent.bin").read_bytes())
    common, enter, leave = p & q, q - p, p - q
    oldpos = {i: j for j, i in enumerate(sorted(p), 1)}
    newpos = {i: j for j, i in enumerate(sorted(q), 1)}
    shifted = "".join(f"{j} {texts[i]}\n" for i, j in newpos.items()).encode()
    assert sha(shifted) == SHIFTED
    if args.shifted:
        assert shifted == args.shifted.read_bytes()
    if args.r9:
        compare_prior(args.r9, texts, rr, preds, a, p)
    swaps = [dict(direction="enter" if i in enter else "leave", position0=i,
                  risk_rank0=rr[i], old_slot1=oldpos.get(i, ""), new_slot1=newpos.get(i, ""))
             for i in sorted(enter | leave)]
    records = {k: (ROOT / v).read_bytes() for k, v in ANS.items()}
    answers = {k: responses(raw, p if k in OLD else q, names) for k, raw in records.items()}
    support_file = ROOT / "augmented/support.csv"
    with support_file.open() as f:
        assert hits == [tuple(map(int, row)) for row in list(csv.reader(f))[1:]]

    # Only here are target labels projected. Do not read observations.bin or classes.csv.
    full = corpus(args.repo, "data_full")
    mapping = {norm(t): y for s in ("test", "oos_test") for t, y in full[s]}
    gold = [mapping[t] for t in texts]
    count = Counter(gold)
    assert count == Counter({c: 29 if c in SHORT else 30 for c in names} | {"oos": 1000})
    budget = {c: count[c] // 10 for c in names}
    def hist(indices):
        return Counter(gold[i] for i in indices)
    def unknown(indices):
        return hist(indices)["oos"]
    def profile(indices):
        h = hist(indices)
        return dict(n=len(indices), unknown=h["oos"], known=len(indices)-h["oos"],
                    restaurant_reviews=h["restaurant_reviews"],
                    min_rank0=min(map(rr.__getitem__, indices)),
                    max_rank0=max(map(rr.__getitem__, indices)))
    class_cols = {"old_auto": hist(a), "old_paid": hist(p), "new_auto": hist(b),
                  "new_paid": hist(q), "paid_enter": hist(enter), "paid_leave": hist(leave),
                  "old_auto_Z": Counter(preds[0][i] for i in a),
                  "new_auto_Z": Counter(preds[0][i] for i in b)}
    def over(h):
        return {c: h[c] for c in names if h[c] > budget[c]}
    assert not over(class_cols["old_auto_Z"])
    z_excess = over(class_cols["new_auto_Z"])

    def evaluate(auto, queue, keep, key=None):
        assert set(keep) <= queue and not auto & queue and len(queue) == K
        denied = auto | (queue - set(keep))
        h = hist(denied)
        miss = count["oos"] - h["oos"]
        extra = over(h)
        if key is not None:
            class_cols[key + "_denied"] = h
        return dict(slots=len(queue), kept=len(keep), known_kept=len(keep)-unknown(keep),
                    unknown_kept=unknown(keep), exact=sum(v == gold[i] for i,v in keep.items()),
                    unknown_missed=miss, known_denied=len(denied)-h["oos"],
                    restaurant_reviews=h["restaurant_reviews"], breaches=extra,
                    worst_rate=max(h[c]/count[c] for c in names),
                    at_limit=[c for c in names if h[c] == budget[c]],
                    correct_Z_denied=sum(preds[0][i] == gold[i] for i in denied),
                    correct_W_denied=sum(preds[1][i] == gold[i] for i in denied),
                    meets=not extra and miss <= 248 and len(queue) <= K)

    results = {k: evaluate(a if k in OLD else b, p if k in OLD else q, answers[k], k)
               for k in ANS}
    # Verify all 24 previous no-swap template sensitivity scores.
    checks = []
    for width, nmin, left in [(3,1,1), (2,1,1), (4,1,1), (5,1,1), (3,2,1), (3,1,2)]:
        restored = {i for i,l,r,n in hits if l+r >= width and n >= nmin and l >= left}
        for j,k in enumerate(OLD):
            x = evaluate(a-restored, p, answers[k])
            checks.append([width,nmin,left,j,len(restored),unknown(restored),
                           x["unknown_missed"], x["known_denied"], len(x["breaches"]),
                           int(x["meets"])])
    with (ROOT / "augmented/templates.csv").open() as f:
        assert checks == [list(map(int, row)) for row in list(csv.reader(f))[1:]]
    scores = json.loads((ROOT / "augmented/scores.json").read_text())
    for k in ("r1", "r2"):
        v = results[k]
        assert scores[k + ".txt"] == dict(missed=v["unknown_missed"], old=v["known_denied"],
            over=v["breaches"], pass_both=v["meets"], retained=v["kept"],
            worst=max(class_cols[k + "_denied"][c] for c in names))
    expected = []
    for k in NEW:
        v = results[k]
        expected.append(f"{k}.txt {v['kept']} {v['unknown_missed']} {v['known_denied']} "
                        + str(v["breaches"]) + (" ok" if v["meets"] else " no"))
    assert expected == (ROOT / "augmented/reroute.log").read_text().splitlines()

    def changes(first, second, scope):
        plus = (second.keys() - first.keys()) & scope
        minus = (first.keys() - second.keys()) & scope
        return dict(accept_to_reject_unknown=unknown(minus),
                    reject_to_accept_unknown=unknown(plus),
                    accept_to_reject_known=len(minus)-unknown(minus),
                    reject_to_accept_known=len(plus)-unknown(plus),
                    both_accept_different_reasons=sum(first[i] != second[i]
                        for i in scope & first.keys() & second.keys()))

    def select(dct, indices):
        return {i: v for i,v in dct.items() if i in indices}

    counterfactual = []
    for j in OLD:
        for k in NEW:
            first, second = answers[j], answers[k]
            mix = select(first, common) | select(second, enter)
            old, new = results[j], results[k]
            cf = evaluate(b, q, mix, j + "_with_" + k)
            row = dict(original=j, shifted=k, old_missed=old["unknown_missed"],
                       old_known_denied=old["known_denied"], leave_kept=len(leave & first.keys()),
                       leave_kept_unknown=unknown(leave & first.keys()),
                       enter_kept=len(enter & second.keys()),
                       enter_kept_unknown=unknown(enter & second.keys()),
                       frozen_missed=cf["unknown_missed"], frozen_known_denied=cf["known_denied"],
                       frozen_restaurant_reviews=cf["restaurant_reviews"],
                       frozen_breaches=len(cf["breaches"]), frozen_meets=int(cf["meets"]),
                       actual_missed=new["unknown_missed"], actual_known_denied=new["known_denied"],
                       **changes(first, second, common))
            for key, suffix in [("unknown_missed", "missed"), ("known_denied", "known_denied")]:
                row["swap_delta_" + suffix] = cf[key] - old[key]
                row["common_delta_" + suffix] = new[key] - cf[key]
            # Distinct position sets make this decomposition additive in both counts.
            assert row["swap_delta_missed"] == row["enter_kept_unknown"] - row["leave_kept_unknown"]
            assert row["swap_delta_known_denied"] == row["leave_kept"] - row["enter_kept"] + row["swap_delta_missed"]
            assert row["common_delta_missed"] == row["reject_to_accept_unknown"] - row["accept_to_reject_unknown"]
            assert row["common_delta_known_denied"] == row["accept_to_reject_known"] - row["reject_to_accept_known"]
            counterfactual.append(row)

    budget_rows = [dict(label=c, count=count[c], max_denied=budget[c],
                        **{k: h[c] for k,h in class_cols.items()}) for c in names]
    summary = dict(commit=COMMIT, risk_sha256=RISK, shifted_sha256=SHIFTED,
                   answer_sha256={ANS[k]: sha(v) for k,v in records.items()},
                   training_known=len(train)-list(train.values()).count("oos"),
                   training_unknown=list(train.values()).count("oos"),
                   test_known=N-count["oos"], test_unknown=count["oos"],
                   matching_frames=len(hits), template_score_rows_verified=len(checks),
                   template_only_meets=sum(row[-1] for row in checks),
                   groups={key: profile(idx) for key,idx in [
                       ("old_auto",a), ("old_paid",p), ("new_auto",b), ("new_paid",q),
                       ("paid_enter",enter), ("paid_leave",leave), ("paid_common",common),
                       ("outside_both",set(range(N)) - a - p)]},
                   new_auto_predicted_Z_over=z_excess,
                   new_auto_predicted_Z_excess=sum(v-budget[k] for k,v in z_excess.items()),
                   new_auto_true_over=over(hist(b)), results=results,
                   active_disagreement=changes(answers[NEW[0]], answers[NEW[1]], q),
                   frozen_common_meets=sum(r["frozen_meets"] for r in counterfactual),
                   paid_union_size=len(p | q), combined_two_transcripts_slots=2*K)
    return {"summary.json": (json.dumps(summary, sort_keys=True, indent=2)+"\n").encode(),
            "class_budget.csv": as_csv(budget_rows), "swaps.csv": as_csv(swaps),
            "attribution.csv": as_csv(counterfactual)}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so all checks are active")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", type=Path, help="CLINC oos-eval git checkout containing pinned commit")
    ap.add_argument("--shifted", type=Path, help="Optional private shifted transcript for byte comparison")
    ap.add_argument("--r9", type=Path, help="Optional R9 protect folder to verify every rank and action")
    ap.add_argument("--out", type=Path, help="Write fresh outputs to an empty directory. Default verifies.")
    args = ap.parse_args()
    files = audit(args)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        assert not any((args.out / k).exists() for k in files)
    for name, data in files.items():
        if args.out:
            with (args.out / name).open("xb") as f:
                f.write(data)
        else:
            assert (HERE / name).read_bytes() == data, name
        print(name, sha(data))
    print("OK", "with R9 cross-check" if args.r9 else "", "and private byte comparison" if args.shifted else "")
