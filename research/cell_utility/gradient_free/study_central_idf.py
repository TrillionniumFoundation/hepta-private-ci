"""Compare exact per-row reweighting to a local-normalization surrogate."""
import argparse
from collections import Counter
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from . import central_idf as central, class_stream as s, clinc as c
from . import owner_study as prior, owner_wire as w, representation as r, sparse_full as source

HERE = Path(__file__).parent
SCOPES = ("initial", "row", "owner")


def proxy(data, scope, snapshot=None):
    cost = Counter()
    start = perf_counter_ns()
    if snapshot is not None:
        previous = snapshot.copy_for_test()
        packet = previous.records[0][1]
        request = w.pack("withdraw", 0, 0, w.unpack(packet)[0]["space"], scope=scope, prior=c.digest(packet))
        ledger, reply = previous.advance(request)
        cost["withdraw"] += len(request)
        cost["withdraw_ack"] += len(reply)
    else:
        ledger = central.Ledger(data)
    withdrawal_ms = s.elapsed(start)
    local_ms = 0.
    start = perf_counter_ns()
    for owner in sorted(data):
        if owner in ledger.records:
            continue
        active = perf_counter_ns()
        df, packet = central.messages(owner, ledger.epoch, *data[owner])
        local_ms += s.elapsed(active)
        identity, df_ack, msg_ack = ledger.accept(owner, df, packet)
        cost["df_request"] += len(w.pack("upload_df", owner, ledger.epoch, "lexicon"))
        cost["df_upload"] += len(df)
        cost["df_ack"] += len(df_ack)
        cost["request"] += len(w.pack("submit", owner, ledger.epoch, identity, mode="sums"))
        cost["upload"] += len(packet)
        cost["ack"] += len(msg_ack)
    submit_ms = s.elapsed(start)
    start = perf_counter_ns()
    space, counts, head = ledger.publish()
    fusion_ms = s.elapsed(start)
    start = perf_counter_ns()
    for i in data:
        mapping = w.pack("map", i, ledger.epoch, space.identity, (space.message,))
        packet = w.matrix_packet("model", i, ledger.epoch, space.identity, head, counts)
        cost["replica_map"] += len(mapping)
        cost["replica_map_ack"] += len(w.ack(mapping))
        cost["replica_download"] += len(packet)
        cost["replica_ack"] += len(w.ack(packet))
    replica_ms = s.elapsed(start)
    sent_counts, sent_head = w.decode(packet, "model", space)
    if not np.array_equal(sent_counts, counts) or (sent_head-head).nnz:
        raise ArithmeticError("replica drift")
    report = dict(traffic=prior.traffic(cost), source_ms=local_ms, submit_ms=submit_ms,
                  merge_ms=fusion_ms, revoke_ms=withdrawal_ms, replica_ms=replica_ms,
                  total_ms=withdrawal_ms+submit_ms+fusion_ms, archive_bytes=ledger.size(),
                  mapping_bytes=len(space.message), model_bytes=len(packet))
    return ledger, (space, counts, head), report


def verify(data, test, domains, release, reference):
    space, counts, head = release
    texts, labels = prior.flatten(data)
    cv = CountVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    raw = cv.fit_transform(texts)
    terms = dict(zip(cv.get_feature_names_out(), np.asarray((raw > 0).sum(axis=0)).ravel(), strict=True))
    if terms != space.terms or space.rows != len(texts):
        raise ArithmeticError("global dictionary drift")
    n, full, expected, bound, exact = central.direct_moments(texts, labels, space)
    if not np.array_equal(n, counts):
        raise ArithmeticError("label frequencies")
    z = normalize(space.transform(test[0]))
    old = (z @ full.T).toarray()
    pred = (z @ head.T).toarray()
    rebuilt = (z @ expected.T).toarray()
    param_delta = float(np.abs((expected-head).data).max(initial=0.))
    max_abs = float(np.max(np.abs(pred-rebuilt)))
    mismatch = int(np.sum(pred.argmax(axis=1) != rebuilt.argmax(axis=1)))
    if not max(param_delta, max_abs) < 1e-7 or mismatch:
        raise ArithmeticError("proxy and centralized recomputation disagree")
    ids = np.arange(w.NCLASS)
    x = r.per_class(old, test[1], ids)
    y = r.per_class(pred, test[1], ids)
    if r.summary(x, ids) != reference:
        raise ArithmeticError("original method score changed")
    return dict(original=r.summary(x, ids), proxy=r.summary(y, ids), delta=r.summary(y-x, ids),
                paired=r.resample(y-x, domains), direct_score_error=max_abs,
                direct_head_error=param_delta, direct_changed=mismatch,
                analytical=central.certificate(old, pred, bound), realized=central.certificate(old, pred, exact))


def compare(results):
    traffic = {}
    for deployment in ("central", "replicas"):
        bills = {}
        for scope in SCOPES:
            bills[scope] = {}
            for key in ("proxy", "idf", "fixed"):
                price = results[scope][key]["traffic"][deployment]
                if scope != "initial":
                    price += results["initial"][key]["traffic"][deployment]
                bills[scope][key] = price
        traffic[deployment] = dict(bills=bills, passes=all(v["proxy"] < v["idf"] for v in bills.values()))
    delta = {k: v["quality"]["delta"]["total"] for k, v in results.items()}
    return dict(traffic=traffic, accuracy_passes=min(delta.values()) >= -.01,
                improved={k: value > 0. for k, value in delta.items()})


def reference_branch(data, scope, test, initial):
    # prior.one consumes the original snapshot and performs its own revision.
    rows = prior.revised(data, scope)
    old, entry = prior.one(data, True, scope, test, initial)
    if old["space"].rows != sum(len(texts) for texts, _ in rows.values()):
        raise ArithmeticError("different withdrawal populations")
    return rows, old, entry


def run(root):
    chunks, test, domains, setup = source.panel(root)
    data = prior.partition(chunks)
    saved = json.loads((HERE/"owner_results.json").read_bytes())["experiments"]
    new_state, old_state = None, None
    results = {}
    for scope in SCOPES:
        rows, old, entry = reference_branch(data, scope, test, old_state)
        official = saved["idf"]["stages"][scope]
        if (entry["accuracy"] != official["accuracy"]
                or entry["methods"]["sums"]["traffic"] != official["methods"]["sums"]["traffic"]):
            raise ArithmeticError("baseline replay drift")
        new, released, report = proxy(rows, scope, new_state)
        begin = perf_counter_ns()
        quality = verify(rows, test, domains, released, entry["accuracy"])
        quality["verify_ms"] = s.elapsed(begin)
        if scope == "initial":
            new_state, old_state = new, old
        sums = entry["methods"]["sums"]
        original = dict(traffic=sums["traffic"], archive_bytes=entry["df_bytes"]+sums["received_bytes"],
                        total_ms=entry["map_ms"]+entry["features_ms"]+sums["submit_ms"]+sums["merge_ms"],
                        replica_ms=sums["replica_ms"])
        fixed = saved["fixed"]["stages"][scope]["methods"]["sums"]
        results[scope] = dict(proxy=report, idf=original, fixed=dict(traffic=fixed["traffic"]), quality=quality)
    paths = [__file__, central.__file__, prior.__file__, w.__file__, s.__file__, c.__file__,
             r.__file__, source.__file__, HERE/"sparse_core.py", HERE/"owner_results.json"]
    return dict(setup=setup, results=results, summary=compare(results),
                sources={Path(p).name: c.digest(Path(p).read_bytes()) for p in paths},
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
