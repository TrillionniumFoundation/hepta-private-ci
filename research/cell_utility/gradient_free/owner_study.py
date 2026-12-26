"""Local serialized replay with overlapping classes and two independent withdrawals."""
from collections import Counter
import copy
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from sklearn.preprocessing import normalize

from . import class_stream as s, clinc as c, owner_wire as w, representation as r, sparse_core as sc
from . import sparse_full as source

HERE = Path(__file__).parent


def partition(chunks):
    counts = np.zeros(w.NCLASS, dtype=int)
    pieces = {i: ([], []) for i in range(w.NOWNER)}
    for texts, labels in chunks:
        for text, label in zip(texts, labels, strict=True):
            index = (int(counts[label])+int(label)) % w.NOWNER
            pieces[index][0].append(text)
            pieces[index][1].append(int(label))
            counts[label] += 1
    if np.any(counts != 100) or any(len(v[0]) != 1000 for v in pieces.values()):
        raise ValueError("distribution drift")
    return {k: (v[0], np.asarray(v[1])) for k, v in pieces.items()}


def revised(rows, scope):
    changed = rows.copy()
    if scope == "row":
        changed[0] = rows[0][0][1:], rows[0][1][1:]
    elif scope == "owner":
        del changed[0]
    elif scope != "initial":
        raise ValueError("invalid scope")
    return changed


def flatten(data):
    return [t for texts, _ in data.values() for t in texts], np.concatenate([y for _, y in data.values()])


def snapshot_space(data, shared, epoch, previous, cost, rebuild):
    if not shared:
        return w.Space.fixed(), {}
    packets = {} if previous is None or rebuild else {i: msg for i, msg in previous.items() if i in data and i != 0}
    for i, (texts, _) in data.items():
        if i not in packets:
            cost["df_request"] += len(w.pack("upload_df", i, epoch, "lexicon"))
            msg = w.df_packet(i, epoch, texts)
            cost["df_upload"] += len(msg)
            cost["df_ack"] += len(w.ack(msg))
            packets[i] = msg
    space = w.merge_df(packets, data, epoch)
    for i in data:
        out = w.pack("map", i, epoch, space.identity, (space.message,))
        cost["map_download"] += len(out)
        cost["map_ack"] += len(w.ack(out))
    return space, packets


def reference(data, shared, space, test):
    texts, labels = flatten(data)
    # Rebuild IDF state from a single raw corpus, independent of local counters.
    if shared:
        counts = sc.vectorizer(0)
        matrix = counts.fit_transform(texts)
        names = counts.get_feature_names_out()
        df = np.asarray((matrix > 0.).sum(axis=0)).ravel()
        if (dict(zip(names, df, strict=True)) != space.terms or space.rows != len(texts)):
            raise ArithmeticError("global frequencies disagree")
    x = space.transform(texts)
    stats = sc.Stats.build(x, labels)
    model = normalize(stats.sums)
    z = normalize(space.transform(test[0]))
    pred = (z @ model.T).toarray()
    acc = r.per_class(pred, test[1], stats.ids)
    return dict(counts=stats.counts, model=model, z=z, scores=pred,
                accuracy=r.summary(acc, stats.ids), x=x, labels=labels)


def stale(data, old, current, truth_data, test):
    texts, labels = flatten(data)
    x = old.transform(texts)
    stats = sc.Stats.build(x, labels)
    scores = (normalize(old.transform(test[0])) @ normalize(stats.sums).T).toarray()
    diff = np.abs(scores-truth_data["scores"])
    mismatch = np.sum(scores.argmax(axis=1) != truth_data["scores"].argmax(axis=1))
    idx = {name: i for i, name in enumerate(old.terms)}
    keep = np.array([idx[name] for name in current.terms], dtype=int)
    aligned = x[:, keep] if old.terms else x
    displacement = aligned-truth_data["x"]
    norm = np.sqrt(np.asarray(displacement.multiply(displacement).sum(axis=1)).ravel())
    idf_changed = int(np.sum(np.abs(old.idf()[keep]-current.idf()) > 1e-12)) if old.terms else 0
    return dict(obsolete_terms=len(old.terms)-len(current.terms),
                changed_df=sum(old.terms[name] != value for name, value in current.terms.items()),
                changed_idf=idf_changed, affected_training_rows=int(np.sum(norm > 1e-10)),
                max_row_change=float(norm.max()), max_score_error=float(diff.max()),
                changed_winners=int(mismatch),
                accuracy=r.summary(r.per_class(scores, test[1], stats.ids), stats.ids))


def branch_receiver(prior):
    # Independent experimental branches share an immutable initial snapshot.
    replica = copy.copy(prior)
    replica.messages = prior.messages.copy()
    return replica


def traffic(cost):
    central = sum(size for k, size in cost.items() if not k.startswith("replica_"))
    return dict(messages=dict(cost), central=central, replicas=sum(cost.values()))


def operate(data, scope, mode, shared, space, common, old, payloads, cached, ref):
    epoch = int(scope != "initial")
    cost = Counter(common)
    start = perf_counter_ns()
    previous = None
    if epoch:
        previous = branch_receiver(old)
        request = w.pack("withdraw", 0, 0, previous.space.identity, scope=scope,
                         prior=c.digest(previous.messages[0]))
        cost["withdraw"] += len(request)
        cost["withdraw_ack"] += len(previous.revoke(request))
    keep = previous if cached and not shared else None
    receiver = w.Receiver(mode, epoch, space, data, keep)
    for i in sorted(data):
        if i in receiver.messages:
            continue
        request = w.pack("submit", i, epoch, space.identity, mode=mode)
        cost["request"] += len(request)
        packet = w.contribution(mode, i, epoch, space.identity, payloads[i], data[i][1])
        cost["upload"] += len(packet)
        cost["ack"] += len(receiver.accept(packet))
    upload_ms = s.elapsed(start)
    start = perf_counter_ns()
    counts, model = receiver.publish()
    merge_ms = s.elapsed(start)
    start = perf_counter_ns()
    model_size = 0
    for i in sorted(data):
        packet = w.matrix_packet("model", i, epoch, space.identity, model, counts)
        cost["replica_download"] += len(packet)
        cost["replica_ack"] += len(w.ack(packet))
        model_size = len(packet)
    encode_ms = s.elapsed(start)
    sent_counts, sent_model = w.decode(packet, "model", space)
    if not np.array_equal(sent_counts, counts) or (sent_model-model).nnz:
        raise ArithmeticError("replica serialization drift")
    # The local reference never supplies inputs to the protocol.
    actual = (ref["z"] @ model.T).toarray()
    score_error = float(np.max(np.abs(actual-ref["scores"])))
    param_error = float(np.abs((model-ref["model"]).data).max(initial=0.))
    errors = int(np.sum(actual.argmax(axis=1) != ref["scores"].argmax(axis=1)))
    if not np.array_equal(counts, ref["counts"]) or not max(score_error, param_error) < 1e-7 or errors:
        raise ArithmeticError("central reconstruction mismatch")
    item = dict(traffic=traffic(cost), submit_ms=upload_ms, merge_ms=merge_ms, replica_ms=encode_ms,
                received_bytes=sum(map(len, receiver.messages.values())), model_wire_bytes=model_size,
                score_error=score_error, parameter_error=param_error, decision_errors=errors)
    return receiver, item


def one(data, shared, scope, test, initial=None, cached=True):
    epoch = int(scope != "initial")
    owners = revised(data, scope)
    common = Counter()
    start = perf_counter_ns()
    space, df = snapshot_space(owners, shared, epoch, initial["df"] if initial else None, common, not cached)
    map_ms = s.elapsed(start)
    start = perf_counter_ns()
    payloads = {i: space.transform(texts) for i, (texts, _) in owners.items()
                if not epoch or shared or not cached or i == 0}
    features_ms = s.elapsed(start)
    start = perf_counter_ns()
    ref = reference(owners, shared, space, test)
    check_ms = s.elapsed(start)
    report = dict(map_ms=map_ms, features_ms=features_ms, check_ms=check_ms, width=space.width(),
                  df_bytes=sum(map(len, df.values())), mapping_bytes=len(space.message), accuracy=ref["accuracy"],
                  raw_utf8_bytes=sum(len(t.encode()) for rows, _ in owners.values() for t in rows),
                  methods={})
    if epoch and cached:
        report["stale"] = stale(owners, initial["space"], space, ref, test)
    state = dict(df=df, space=space)
    for mode in ("sums", "rows"):
        prior = initial[mode] if initial else None
        server, details = operate(owners, scope, mode, shared, space, common, prior,
                                  payloads, cached, ref)
        state[mode] = server
        report["methods"][mode] = details
    return state, report


def budgets(reports):
    output = {}
    for deployment in ("central", "replicas"):
        totals = {}
        for scenario, report in reports.items():
            paths = {}
            for method in ("sums", "rows"):
                base = reports["initial"]["methods"][method]["traffic"][deployment]
                addition = report["methods"][method]["traffic"][deployment]
                paths[method] = addition if scenario == "initial" else base+addition
            totals[scenario] = paths
        output[deployment] = dict(paths=totals, passes=all(totals[k]["sums"] < totals[k]["rows"]
                                                          for k in ("initial", "row", "owner")))
    return output


def run(root):
    chunks, test, _, setup = source.panel(root)
    data = partition(chunks)
    experiments = {}
    for name, shared in (("fixed", False), ("idf", True)):
        state, initial = one(data, shared, "initial", test)
        reports = dict(initial=initial)
        for scope in ("row", "owner"):
            _, reports[scope] = one(data, shared, scope, test, state)
            _, reports[scope+"_recollect"] = one(data, shared, scope, test, state, cached=False)
        experiments[name] = dict(stages=reports, budgets=budgets(reports))
    paths = [__file__, w.__file__, sc.__file__, c.__file__, s.__file__, r.__file__, source.__file__,
             HERE/"study_stream.py", HERE/"study_representation.py"]
    return dict(sources={Path(p).name: c.digest(Path(p).read_bytes()) for p in paths}, setup=setup,
                experiments=experiments, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    import argparse
    from threadpoolctl import threadpool_limits
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
