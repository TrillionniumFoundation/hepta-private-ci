import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    graph = read("training")["graph"]
    print("Observed target legs", graph["overlap"])
    for k, row in graph["uploads"].items():
        print(k, row["items"], row["root_items"], row["root_bytes"], row["total"])
    for k, row in graph["tables"].items():
        print(k, row["held_transfer"], row["total"], round(row["amortized"], 3))
    report = read("results")["report"]
    print("Witnesses", report["audit"])
    print("cheapest feasible scans net")
    for k, row in report["decisions"]["methods"].items():
        print(k, row["cheap"], row["feasible"], row["scans"], row["net_tenths"]/10)
    comparisons = report["comparisons"]
    for heading in ("primary", "removed"):
        for k, row in comparisons[heading].items():
            alternatives = {"full": row} if heading == "primary" else row
            for name, v in alternatives.items():
                print(heading, k, name, v["wins"], v["losses"], v["ties"],
                      *(round(v[f], 6) for f in ("delta", "low", "high")))
    for phase in ("train", "held"):
        for suffix in ("", "_repeat"):
            row = read(phase+"_time"+suffix)
            for key in ("through_build", "lookup_0", "lookup_1", "edge_extraction_0", "edge_extraction_1",
                        "compose_A", "compose_E", "form_tables", "total"):
                print(phase+suffix, key, *(round(i/1e6, 4) for i in row[key]))
            for key in ("up_A", "up_support", "down_full"):
                print(key, *(round(sum(v[i] for v in row[key].values())/1e6, 4) for i in (0, 1)))
            if phase == "held":
                for key in ("lookup", "end_to_end"):
                    t = row["replay"][key]
                    print(key, *(round(t[i]["total_ns"]/1e6, 4) for i in ("wall", "cpu")))


if __name__ == "__main__":
    display()
