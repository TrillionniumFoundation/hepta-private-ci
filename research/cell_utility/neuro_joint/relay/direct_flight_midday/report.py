import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected = read("selection")
    data = selected["observed"]
    print("select", selected["physical"], "segments", data["segments"])
    for name in ("fresh", "delayed", "clock"):
        print(name, "patterns", len({tuple(p[name][0]) for p in data["panels"]}), data["panels"][0][name])
    out = read("results")
    ex = out["experiment"]
    print("pass", ex["passed"], "score", out["physical"])
    for name, item in ex["summary"].items():
        print(name, *(round(item[t]/10000, 6) for t in ("original", "mean", "minimum", "maximum")),
              "wins", item["wins"], "ties", item["ties"])
    rows = ex["rows"]
    print("segments", sum(row["segments"]+row["extra_segments"] for row in rows))
    print("diagnostic counts, original, total, maximum")
    for item in rows[0]["diagnostics"]:
        vals = [row["diagnostics"][item] for row in rows]
        print(item, vals[0], sum(vals), max(vals))
    print("ceilings original", rows[0]["ceilings"])
    print("fields", ex["fields"])
    for name in rows[0]["policies"]:
        vals = [row["policies"][name] for row in rows[1:]]
        print(name, rows[0]["policies"][name], [sum(v)/16 for v in zip(*vals)])
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["observe"], t.get("audit"), t["decision"]["fresh"])


if __name__ == "__main__":
    display()
