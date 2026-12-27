"""Aggregate validation without the SDK or trajectory access."""
import json
from pathlib import Path


def need(value):
    if not value:
        raise ValueError("aggregate discrepancy")


def load(name):
    return json.loads(Path(__file__).with_name(name+".json").read_bytes())


def bill(times, a):
    if a in "DAE":
        return 0
    phases = ["projection", "load", "fit"]
    if a != "T":
        phases.append("dev")
    if a in "HTV":
        phases.append("extra")
    if a == "H":
        phases.append("M")
    if a not in "HTV":
        phases.append(a)
    return sum(times[name][1] for name in phases)


def actions(a, train, empty):
    h, n = train["teaching"][empty]
    k, m = train["calibration"][empty]
    if a == "V":
        h, n = h+k, n+m
    if a in "TV":
        return 2*h > n
    if a == "H" and not m:
        return bool(empty)
    if a == "B":
        a = train["selected"]["B"]
    if a == "E":
        return bool(empty)
    if a in "AD":
        return a == "A"
    name = "M" if a == "H" else a
    if train["selected"][name] is None:
        return False
    return None


def check(data, training):
    need(data["sdk"] == "0.30.0" and len(data["results"]) == 30)
    need(len(data["diagnosis"]) == 12 and len(data["fourth"]) == 64)
    roster = {s: (n, c) for s, n, c in data["inventory"]}
    need(set(roster) == {s+t for s in "FCGO" for t in "01"})
    for s, (n, c) in roster.items():
        need(sum(c.values()) == (17 if s[1] == "0" else 51))
        need(n == sum(c.get(x, 0) for x in ("other", "different", "demand")))
    rows = {}
    for k, panel in data["results"].items():
        s, pool, wait, order = k.split("_")
        need(s[0] not in pool and "F" not in pool and len(panel) == 10)
        need(order in "01" and (wait == "2" or s == "F0" and wait == "0"))
        need(pool in (("C", "CO", "CGO") if s.startswith("F") else ("CGO".replace(s[0], ""),)))
        n, c = roster[s]
        y = c.get("demand", 0)
        train = training["frozen"][pool]
        for a, table in train["validation"].items():
            need(train["selected"][a] == max(table, key=lambda row: (2*row[2]-row[1], -row[1]))[0])
        ref = data["diagnosis"][s+"_"+pool]
        summary = ref["summary"]
        need(0 <= summary["earlier"] <= n == summary["n"] and y == summary["events"])
        for a in "DAEBCKMHTV":
            r = dict(zip(data["columns"], panel[a], strict=True))
            need(all(x >= 0 for x in r.values()))
            need(r["demand"] == r["delivered"] == y and r["n"] == n)
            need(r["hit"] == r["taken"] <= y and r["runners"] == n+y)
            need(r["scans"] == r["waste"]+y and r["pred"] == r["hit"]+r["dropped"])
            need(r["waste"] == r["dropped"] and r["early_hit"] <= r["hit"])
            need(r["clock"] <= r["see"] and r["output"] == r["lookup"]+r["dispatch"])
            need(r["service"] <= r["output"] <= r["terminal"])
            if wait == "0":
                need(r["early"] == 0 and r["stale"] == r["pred"])
            sent, hit, addition, missed = ref["counts"][a]
            need([sent, hit] == [r["pred"], r["hit"]])
            need(sent == r["empty"] + addition - missed)
            flags = [actions(a, train, i) for i in range(2)]
            if None not in flags:
                expected = [sum(x[j] for x, f in zip(summary["subgroup"], flags) if f)
                            for j in (0, 1)]
                need(expected == [hit, sent])
            r["cpu"] = sum(r[t+"_cpu"] for t in ("host", "desk", "gate"))
            r["bytes"] = r["desk_bytes"]+r["gate_bytes"]
            r["charged"] = r["cpu"]+bill(training["phases"][pool], a)
            r["net"] = 2*hit-sent
            rows[(s, pool, int(wait), int(order), a)] = r
    need(len(rows) == 300)
    return rows


def report():
    rows = check(load("results"), load("training"))
    print("test pool delay order arm n demand pred hit net before clock output wall cpu cpu_once bytes")
    for label, r in sorted(rows.items()):
        print(*label, *(r[k] for k in ("n", "demand", "pred", "hit", "net", "early_hit")),
              *(round(r[k]/1e6, 4) for k in ("clock", "output", "wall", "cpu", "charged")), r["bytes"])


if __name__ == "__main__":
    report()
