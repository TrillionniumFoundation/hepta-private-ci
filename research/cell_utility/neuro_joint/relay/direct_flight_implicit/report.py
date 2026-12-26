import json
from .run import HERE
from .rule import SHAMS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    selected = read("selection")
    observed = selected["observed"]
    print("select", selected["physical"], "distinct policy days", observed["daily"])
    for name in ("primary", "lag", "cycle", "binary"):
        print(name, "patterns", len({tuple(x[name]["periods"]) for x in observed["panels"]}),
              "periods", observed["panels"][0][name]["periods"])
    print("changes", observed["panels"][0]["primary"]["changes"])
    print("drift patterns", len({tuple(x["primary"]["changes"]) for x in observed["panels"]}))
    output = read("results")
    result = output["experiment"]
    print("status", result["passed"], "score", output["physical"])
    for key, row in result["margins"].items():
        print(key, *(round(row[k]/10000, 6) for k in ("original", "minimum", "mean", "maximum")),
              "wins", row["wins"], "ties", row["ties"])
    print("primary fields", result["fields"], "original", result["rows"][0]["policies"]["primary"])
    for name in ("primary", "lag", "cycle", "binary"):
        mean = [sum(v)/16 for v in zip(*(r["policies"][name] for r in result["rows"][1:]))]
        print(name, "mean", mean)
    print("contrast", result["diff"])
    for i, k in enumerate(result["order"]):
        vals = [day[i] for r in result["rows"][1:] for day in r["daily"]]
        print(k, [sum(v)/16 for v in zip(*vals)], "day changes", sum(x[0]>0 for x in vals))
    for key in ("minimum", "maximum", "count"):
        print("permutation", key, sum(r["orders"][key] for r in result["rows"][1:])/16)
    print("distinct shams", len({tuple(obs[name]["periods"]) for obs in observed["panels"] for name in SHAMS}))
    for phase in ("select", "score"):
        for suffix in ("", "_repeat"):
            t = read(phase+"_time"+suffix)
            print(phase+suffix, t["total"], t["rollout"], t["schedule"]["primary"])


if __name__ == "__main__":
    display()
