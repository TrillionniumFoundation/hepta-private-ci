from .run import HERE,lock,json,check


def read():
    data = json.loads((HERE/"results.json").read_bytes())
    timing = json.loads((HERE/"timings.json").read_bytes())
    check(data["source"]==timing["source"]==lock(),"source")
    return data["domains"],timing["domains"]


if __name__=="__main__":
    counts,clocks = read()
    for d,x in counts.items():
        print(d,x["requests"],x["endpoints"],x["distinct_per_index"])
        for name,v in x["modes"].items():
            print(name,v["first_bytes"])
            if "1" in v:
                for step in ("1","2"):
                    print(step,{k:sum(item[k] for item in v[step]) for k in v[step][0]})
            r = clocks[d]["modes"][name]
            print([r[k]["median_ns"] for k in ("setup","first","second")],r["scenario"])
