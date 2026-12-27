from .run import HERE,json,check,lock


def read():
    data = json.loads((HERE/"results.json").read_bytes())
    timing = json.loads((HERE/"timings.json").read_bytes())
    check(data["source"]==timing["source"]==lock(),"versions")
    return data["domains"],timing["domains"]


if __name__=="__main__":
    counts,timing = read()
    for d,summary in counts.items():
        for rule,panel in summary["rules"].items():
            print(d,rule,panel["previous"]["state_queries"],
                  {m:(p["first"],p["counts"]["largest"],p["counts"]["larger_than_raw"])
                   for m,p in panel["modes"].items()})
        print("load",timing[d]["load"]["median_ns"],"index",timing[d]["index"]["median_ns"])
        for m,r in timing[d]["modes"].items():
            print(m,r["combined"]["median_ns"],r["break_even"])
