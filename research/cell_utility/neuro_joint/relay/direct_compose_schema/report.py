from .run import HERE,json,check,lock


def read():
    data = json.loads((HERE/"results.json").read_bytes())
    timing = json.loads((HERE/"timings.json").read_bytes())
    check(data["source"]==timing["source"]==lock(),"versions")
    return data["domains"],timing["domains"]



if __name__=="__main__":
    data,clocks = read()
    for d,v in data.items():
        print(d,v["fields"],v["book"],clocks[d]["setup"]["median_ns"])
        for mode,report in v["modes"].items():
            print(mode,report["averages"]["1"],report["frames"],clocks[d]["modes"][mode]["total"]["median_ns"])
