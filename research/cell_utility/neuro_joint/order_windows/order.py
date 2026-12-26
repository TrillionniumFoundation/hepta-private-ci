"""A fixed cohort, no teacher/trial separation within a task, and fully measured policy changes."""
import numpy as np

from ..amplitude import signals as s, optimizer as opt
from ..cadence import stream
from ..native_edit import engine as en
from .worker import rule

SIZES = list(range(15,104,11))
METHODS = ("bp", "edit", "switch")
METRICS = ("hit","balanced","macro")


def corpus(archive):
    seq, y, ids, counts = s.source(archive)
    home = set(ids[:sum(counts[:2])])
    check = home & set(ids[sum(counts[:2]):])
    s.check(not check)
    offset = 0
    groups = {}
    for packet in seq:
        n = len(packet["features"])
        key = str(ids[offset])
        s.check(np.all(ids[offset:offset+n] == key))
        groups.setdefault(key, []).append((packet, y[offset:offset+n]))
        offset += n
    s.check(len(groups) == 103 and offset == len(y))
    return groups, home


def orders(groups, home):
    def sequence(seed):
        return sorted(groups, key=lambda k:s.root(["order-windows-v1",seed,k]))

    def weave(a,b):
        return [part[i] for i in range(max(len(a),len(b))) for part in (a,b) if i<len(part)]

    result = {"hash"+str(j):sequence(j) for j in range(4)}
    shared = sequence(4)
    airline = [k for k in shared if k in home]
    retail = [k for k in shared if k not in home]
    result.update(airline_first=airline+retail, retail_first=retail+airline,
                  alternate_airline=weave(airline,retail), alternate_retail=weave(retail,airline))
    s.check(all(len(keys)==103 and set(keys)==set(groups) for keys in result.values()))
    s.check(len({tuple(keys) for keys in result.values()})==8)
    return result


def sequence(groups, roster):
    packets, targets, counts = [], [], []
    for key in roster:
        n = 0
        for ep, y in groups[key]:
            packets.append(ep)
            targets.append(y)
            n += len(y)
        counts.append(n)
    return packets, (2*np.concatenate(targets)-1).astype(float), counts


def transform(binary, packets, edges):
    signals, checks, _ = s.decode(binary, packets, edges)
    current = s.simple(packets)
    x = np.stack((current["raw"],current["lag"],current["ema"], signals[s.MAIN]), axis=1)
    return np.ascontiguousarray(x/s.Q), checks[s.MAIN]["config"]


def inputs(binary, groups, roster, anchors):
    s.check(set(anchors).issubset(roster) and len(roster) == len(set(roster)))
    edge = s.earlier.edge_map(sequence(groups,anchors)[0])
    packets, y, lengths = sequence(groups,roster)
    x, config = transform(binary, packets, edge)
    return x, y, lengths, edge, config


def simulate(dll, x, y, stops, policy):
    stamp = en.mark()
    timing, params, info = [], [], []
    with en.Engine(dll) as app:
        left = 0
        for point, (right, tasks) in enumerate(zip(stops,SIZES,strict=True)):
            if point:
                stamp = en.mark()
                en.ok(dll.restart_fit(app.ptr))
            app.add(x[left:right], y[left:right])
            cache = en.duration(stamp)
            name = rule(tasks) if policy == "switch" else policy
            p, record = stream.gate(app, name)
            timing.append(dict(elapsed=en.duration(stamp),cache=cache))
            info.append(dict(record, method=name, bytes=app.stats()["array_bytes"]))
            params.append(p)
            left = right
    return dict(enumerate(timing)), params, info


def fit(dll, x, y, counts):
    stops = np.cumsum(counts)[np.asarray(SIZES)-1]
    times = {name:[] for name in METHODS}
    models, meta = {}, {}
    for idx in range(3):
        for name in METHODS[idx:]+METHODS[:idx]:
            log, params, record = simulate(dll, x, y, stops, name)
            if idx:
                s.check(np.array_equal(params, models[name]))
            times[name].append(log)
            models[name], meta[name] = params, record
    measured = {name:stream.collect(values) for name,values in times.items()}
    for i,n in enumerate(SIZES):
        s.check(np.array_equal(models["switch"][i],models[rule(n)][i]))
        s.check(abs(meta["edit"][i]["target"]-meta["bp"][i]["target"]) < 1e-7)
    return models, meta, measured


class Panel:
    def __init__(self, folder, teacher, groups):
        self.packets, self.labels, tasks = s.target(folder,teacher)
        s.check(not set(tasks) & set(groups))
        sheets, self.inverse, self.n = np.unique(tasks,return_inverse=True,return_counts=True)
        s.check(len(sheets)==114)
        rng = np.random.default_rng(24122612)
        draws = rng.integers(0,len(sheets),(4000,len(sheets)))
        w = np.zeros_like(draws,dtype=float)
        np.add.at(w,(np.arange(len(draws))[:,None],draws),1.)
        self.weights = np.vstack((np.ones(len(sheets)), w))
        self.size = self.weights @ self.n
        self.pos = self.weights @ np.bincount(self.inverse,weights=self.labels)

    def features(self,binary,edges):
        v, _ = transform(binary,self.packets,edges)
        return opt.Inputs(*(v[:,j] for j in range(4)))

    def score(self,predictions):
        ok = predictions == 2*self.labels-1
        hit = np.bincount(self.inverse,weights=ok)
        tp = self.weights @ np.bincount(self.inverse,weights=ok*self.labels)
        total = self.weights @ hit
        return np.vstack((total/self.size, .5*(tp/self.pos+(total-tp)/(self.size-self.pos)),
                          self.weights @ (hit/self.n)/len(self.n)))


def predict(v, p):
    h, _ = v.transform(p[:320].reshape(64,5))
    return np.sign(h @ p[320:-1]+p[-1])


def faster(record, baseline):
    return all(record[k]<baseline[k] for k in stream.CLOCKS)


def summarize(models, info, timing, panels, features):
    points, worst, last = [], None, {}
    switch_worst = None
    for i,tasks in enumerate(SIZES):
        valid = info["edit"][i]["reached"] and info["bp"][i]["reached"]
        win = valid and faster(timing["edit"]["steps"][i],timing["bp"]["steps"][i])
        details = {}
        margin = 1.
        for tag,panel in panels.items():
            rates = {k:panel.score(predict(features[tag], models[k][i])) for k in ("edit","bp")}
            gaps = rates["edit"]-rates["bp"]
            details[tag] = {k:r[:,0].tolist() for k,r in rates.items()}
            margin = min(margin,float(np.min(gaps[:,0])))
            if tasks==103:
                last[tag] = [np.quantile(row[1:],[.025,.975]).tolist() for row in gaps]
            for k,row in zip(METRICS,gaps,strict=True):
                value = float(row[0])
                if worst is None or value<worst["gap"]:
                    worst = dict(tasks=tasks,panel=tag,metric=k,gap=value,ci=np.quantile(row[1:],[.025,.975]).tolist())
                if rule(tasks)=="edit" and (switch_worst is None or value<switch_worst["gap"]):
                    switch_worst = dict(tasks=tasks,panel=tag,metric=k,gap=value,
                                        ci=np.quantile(row[1:],[.025,.975]).tolist())
        points.append(dict(tasks=tasks, objectives=[info[k][i]["objective"] for k in ("edit","bp")],
                           target=info["bp"][i]["target"], both=valid, edit_faster=win,
                           quality=margin>=-.01, joint=win and margin>=-.01, rates=details))
    switched = faster(timing["switch"]["total"],timing["bp"]["total"])
    inside = all(q["joint"] for q in points if rule(q["tasks"])=="edit")
    return dict(points=points, timings=timing, switch_faster=switched, window=inside, passes=switched and inside,
                worst=worst, worst_window=switch_worst, last_intervals=last,
                peak_buffers={k:max(item["bytes"] for item in v) for k,v in info.items()})
