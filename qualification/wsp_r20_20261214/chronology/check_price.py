"""Independent old-date and algebra checks. Never reads the test date or writes a model."""
from price_transfer import (np, Path, sys, ROOT, require, source_check, freeze, raw_day,
                            SUPPORT, classify, predict, expand, metrics, HISTORY, HISTORY_HASH,
                            REQUEST_SHA, LOCK_HASH, digest, PINS, b, DECODER_HASH)
from bisect import bisect_left, bisect_right
import csv
import itertools
import json
import math


def check_labels():
    rows = [(j*10000, 99999, 100001) for j in range(31)]
    require(classify(rows, [x[0] for x in rows], 0) == (3, "ok"), "flat")
    # At +1 bp exactly, binary64 evaluation can disagree with exact arithmetic.
    rows[-1] = (300000, 100009, 100011)
    require(classify(rows, [x[0] for x in rows], 0) == (3, "boundary"), "edge convention")
    rows[-1] = (305001, 100009, 100011)
    require(classify(rows, [x[0] for x in rows], 0) == (-1, "outcome_wait"), "late")
    rows[-1] = (305000, 100009, 100011)
    rows[12] = (120000, 0, 0)
    require(classify(rows, [x[0] for x in rows], 0) == (-1, "conflict"), "conflict")
    del rows[11:15]
    require(classify(rows, [x[0] for x in rows], 0) == (-1, "path_gap"), "gap")


def check_public():
    """Consistency checks only. Does not certify scores without the private inputs."""
    check_labels()
    require(digest(ROOT/"PRICE_LOCK.md") == LOCK_HASH, "protocol")
    require(digest(Path(b.__file__)) == DECODER_HASH, "decoder")
    require(digest(HISTORY) == HISTORY_HASH, "historical readouts")
    if not (ROOT/"price_audit.json").exists() and not (ROOT/"price_dec14.csv").exists():
        print("Synthetic classifications and historical source pins passed. No Dec 14 scores.")
        return
    audit = json.loads((ROOT/"price_audit.json").read_text())
    require(audit["verified_after"] is True and audit["request_sha256"] == REQUEST_SHA, "binding")
    require(audit["lock_sha256"] == digest(ROOT/"PRICE_LOCK.md") == LOCK_HASH, "lock")
    require(audit["history_sha256"] == digest(HISTORY) == HISTORY_HASH, "history")
    with HISTORY.open() as f:
        old = {r["arm"]: r for r in csv.DictReader(f)}
    names = {s+suffix for s in ("keep8", "free7")
             for suffix in ("", "_adam_pair", "_adam_ce", "_adam_energy")}
    require(set(audit["registry"]) == names, "arm registry")
    for arm in names:
        record = audit["registry"][arm]
        require(record["sha256"] == old[arm]["hash"] and record["words"] == int(old[arm]["words"]),
                "unregistered word image")
    names.update(("source", "early177", "external_eighth", "external_quarter"))
    with (ROOT/"price_dec14.csv").open() as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == 60 and set(audit["dec11"]) == set("YWXZ"), "coverage")
    for panel in audit["dec11"].values():
        require(panel["source_max_abs"] < 1e-4 and
                panel["archived_hits"] == panel["reproduced_hits"], "old gate")
    require(audit["dec11"]["Y"]["max_over_eight_edits"] < 1e-4, "old readout")
    for clock in "YWXZA":
        block = {r["arm"]: r for r in rows if r["clock"] == clock}
        require(set(block) == names, "clock arm set")
        panel = audit["dec14"][clock]
        n = panel["known"]
        require(sum(panel["label_outcomes"].values()) == panel["states"] and
                panel["reconstructed_max_abs"] < 1e-4, "state coverage")
        for arm, record in block.items():
            hits = int(record["hits"])
            require(int(record["known"]) == n and 0 <= hits <= n and
                    math.isclose(float(record["top1"]), hits/n), "hit rate")
            require(float(record["nll"]) >= 0 and 0 <= int(record["flips_known"]) <=
                    int(record["flips_all"]) <= panel["states"], "classification totals")
            if arm.startswith("external_") or arm == "source":
                require(int(record["flips_all"]) == 0, "positive temperature changed argmax")
            require(record["pairs"] == block["source"]["pairs"], "pair support changed")
        if int(block["source"]["pairs"]) > 0:
            require(abs(float(block["early177"]["pair_loss"])-math.log(2.)) < 1e-12, "flat loss")
    print("Aggregate PRICE checks passed for 60 rows and eight historical edit digests")


def original_contract(ref, ticks, day):
    key = "WSP12/hold/public_tick_contract.py"
    path = (ref/key).resolve()
    require(digest(path) == PINS[key], "sampling contract")
    sys.path.insert(0, str(path.parent))
    import public_tick_contract as contract
    require(Path(contract.__file__).resolve() == path, "contract module")
    groups = []
    zero = int(np.datetime64("2026-12-11", "ms").astype(int))
    for h in range(5, 16):
        raw = (ticks/"2026/11/11"/f"{h:02}h_ticks.bi5").read_bytes()
        decoded, _ = contract.decode_hour(raw, zero+h*b.HOUR)
        groups.extend(contract.group_timestamps(decoded))
    times = [g.event_ms for g in groups]
    count = 0
    for panel, anchors, labels in day.values():
        for q, ref_anchor, y in zip(panel["t"][panel["ix"]], anchors, labels, strict=True):
            q = int(q)
            i = bisect_left(times, q-900000)
            path = groups[i:bisect_right(times, q+360000)]
            history = contract.select_history(groups[i:bisect_right(times, q)], q)
            require(history[-1].event_ms == ref_anchor, "original anchor")
            try:
                value = contract.label_outcome(path, history)["primary_operational_class"]
            except contract.ContractError:
                value = -1
            require(value == y, "original class")
            count += 1
    return count


def old_completion(outputs, labels):
    """Exact sensitivity over the sole missing old Y label, without changing an edit."""
    missing = labels < 0
    require(int(missing.sum()) == 1, "old Y label coverage")
    scores = []
    for cl in range(7):
        completed = labels.copy()
        completed[missing] = cl
        scores.append({r["arm"]:r for r in metrics("Y", completed, outputs)})
    result = {}
    for name in ("keep8", "free7"):
        result[name] = {}
        for base in ("source", "early177", "external_quarter", "external_eighth",
                     name+"_adam_pair", name+"_adam_energy", name+"_adam_ce"):
            spans = {}
            for metric in ("nll", "pair_loss"):
                diff = [s[name][metric]-s[base][metric] for s in scores]
                spans[metric] = [min(diff), max(diff)]
            result[name][base] = spans
    return result


def check(ref, ticks, report=None):
    check_labels()
    c, registry, edits = freeze(ref)
    day, _ = raw_day(ticks, 11, "YWXZ")
    old = source_check(ref, day)
    original = original_contract(ref, ticks, day)
    p, anchors, labels = day["Y"]
    mask = c.a.day == c.a.days[-1]
    # Existing archived activations, used only as a unit test of the compressed data layout.
    x = c.a.Hcur[mask].astype("f4")
    cache = dict(support=SUPPORT, Y_ix=p["ix"], Y_anchor_ms=anchors, Y_H=x[:, :, SUPPORT],
                 Y_z=old["Y"].astype("f4"), Y_HA=x @ c.A, Y_base=x @ (c.a.w-c.a.p)+c.a.bias)
    z, _, err = predict(cache, "Y", p, anchors, c, edits)
    full = {arm: x @ (c.a.w-c.a.p+beta*(c.A+expand(delta)))+c.a.bias
            for arm, (delta, beta) in edits.items()}
    discrepancy = max(float(np.max(abs(z[k]-v))) for k, v in full.items())
    require(discrepancy < 1e-11 and len(registry) == 8, "compressed transfer")
    negative = {"support": SUPPORT[::-1], "Y_ix": p["ix"]+1,
                "Y_anchor_ms": anchors-1, "Y_HA": cache["Y_HA"].astype("f4"),
                "Y_base": cache["Y_base"]+.01}
    for key, bad in negative.items():
        try:
            predict({**cache, key:bad}, "Y", p, anchors, c, edits)
        except ValueError:
            continue
        raise ValueError("cache perturbation accepted "+key)
    scores = metrics("Y", labels, z)
    ix = np.flatnonzero(labels >= 0)
    worst = 0.
    for row in scores:
        u = z[row["arm"]]
        ce = math.fsum(math.log(sum(math.exp(a) for a in u[i])) - u[i, labels[i]] for i in ix)/len(ix)
        pairs = []
        for i, j in itertools.combinations(ix, 2):
            a, b = labels[i], labels[j]
            if a != b:
                m = u[i,a]+u[j,b]-u[j,a]-u[i,b]
                pairs.append(math.log1p(math.exp(-m)))
        require(len(pairs) == row["pairs"], "pairs")
        worst = max(worst, abs(ce-row["nll"]), abs(math.fsum(pairs)/len(pairs)-row["pair_loss"]))
    require(worst < 1e-12, "score")
    if report is not None:
        with report.open("w", newline="") as f:
            w = csv.DictWriter(f, ["evaluation", "date", *scores[0]])
            w.writeheader()
            for row in scores:
                w.writerow(dict(evaluation="archived_hidden_readout_only", date="2026-12-11", **row))
    print(json.dumps(dict(verification="old_labels_and_archived_hidden_tensor_only",
                         matched_historical_edit_sha256=len(registry),
                         old_11Y_all7_label_completions_edit_minus_reference=old_completion(z, labels),
                         old_12arm_loss_check_max_abs=worst,
                         old_8edit_compression_max_abs=discrepancy,
                         old_rounded_forward_max_abs=err,
                         negative_cache_checks=len(negative), synthetic_labels=5,
                         original_contract_matches=original), indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        check_public()
    else:
        check(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv)>3 else None)
