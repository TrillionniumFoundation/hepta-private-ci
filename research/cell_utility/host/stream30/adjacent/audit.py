"""Independent checks on public aggregates. No SDK or trajectories."""
import json
from pathlib import Path


def read(label):
    return json.loads(Path(__file__).with_name(label+".json").read_bytes())


def check(ok):
    if not ok:
        raise ValueError("budget mismatch")


def validate(doc, models):
    check(doc["sdk"] == "0.30.0")
    check(len(doc["results"]) == 64 and len(doc["cells"]) == 16)
    for mode, length in (("H", 66), ("U", 2), ("X", 2)):
        s = models["registered"][mode]
        check(s["trials"] == length*51 and s["targets"] == 51 and s["act"] <= s["cells"])
    parts = ("00", "10", "11", "20", "21", "22")
    patterns, same, rows = {}, {}, {}
    for name, raw in doc["results"].items():
        layer, pause, order, mode = name.split("_")
        check(layer in ("first", "repeat") and pause in ("0", "2") and order in ("0", "1"))
        check(len(mode) == 1 and mode in "DAEBFHUX" and all(type(n) is int and n >= 0 for n in raw))
        r = dict(zip(doc["columns"], raw, strict=True))
        check([r["idle"], r["runners"], r["calls"]] == doc["volumes"][layer][2:])
        check(r["idle"]+r["edge"] == r["runners"])
        check(r["prior"] == r["taken"] <= r["proposals"] and r["scans"]+r["prior"] == r["calls"])
        check(r["proposals"]-r["prior"] == r["waste"])
        check(r["available"] == r["misses"]+r["prior"] <= r["wanted"] <= r["positions"])
        check(r["early_taken"] <= r["early"] <= r["proposals"] and r["early_taken"] <= r["prior"])
        check(r["prep_cpu"]+r["lookup_cpu"]+r["prep_check_cpu"] <= r["desk_cpu"])
        check(r["query"] <= r["arrival"] <= r["completion"] <= r["wall"])
        check(r["gap"] <= r["visible"] <= r["wall"] and r["late"] <= r["proposals"])
        check(pause != "0" or r["early"] == 0)
        ceiling = doc["oracle"][layer]
        check(0 <= ceiling[0] <= ceiling[1] <= ceiling[2] <= r["available"])
        level = 2 if mode in "UX" else int(mode == "H")
        check(r["taken"]-r["waste"] <= ceiling[level])
        if mode == "D":
            check(not r["prep"] and not r["proposals"])
        cells = doc["cells"][layer+"_"+mode]
        check(set(cells) == set(parts))
        g = {k: dict(zip(doc["group"], v, strict=True)) for k, v in cells.items()}
        for key, m in g.items():
            b = m["batches"]
            check(0 <= m["taken"] <= m["issued"] <= b)
            check(m["gain"] == m["taken"]-m["waste"] == 2*m["taken"]-m["issued"])
            check(m["taken"] <= m["possible"] == b*(key[1] != "0"))
            check((m["candidates"] >= 2*b if key[0] == "2" else m["candidates"] == int(key[0])*b))
            check((m["wanted"] >= 2*b if key[1] == "2" else m["wanted"] == int(key[1])*b))
            if mode in "AB":
                check(m["issued"] == b*(key != "00"))
            if mode == "F" and key[0] == "2":
                check(not m["issued"])
            signature = tuple(m[c] for c in ("batches", "candidates", "wanted", "possible"))
            check(same.setdefault((layer, key), signature) == signature)
        for a, b in zip("batches candidates wanted possible issued taken waste".split(),
                        "runners positions wanted available proposals taken waste".split(), strict=True):
            check(sum(m[a] for m in g.values()) == r[b])
        decision = tuple(r[k] for k in "empty calls proposals taken positions wanted available".split())
        check(patterns.setdefault((layer, mode), decision) == decision)
        r.update(cpu=r["host_cpu"]+r["desk_cpu"]+r["timer_cpu"],
                 bytes=r["desk_bytes"]+r["timer_bytes"], searches=r["calls"]+r["waste"])
        rows[layer, int(pause), int(order), mode] = r
    check(len(rows) == 64)
    return rows


if __name__ == "__main__":
    table = validate(read("results"), read("training"))
    print("layer delay order mode paid used waste total_reads bytes service_ms arrival_ms complete_ms CPU_ms wall_ms")
    for key, row in sorted(table.items()):
        print(*key, *(row[k] for k in ("proposals", "taken", "waste", "searches", "bytes")),
              *(round(row[k]/1e6, 4) for k in ("query", "arrival", "completion", "cpu", "wall")))
