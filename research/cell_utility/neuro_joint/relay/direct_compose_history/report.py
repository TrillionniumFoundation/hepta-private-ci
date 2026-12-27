from .run import HERE,check,json,lock


def read():
    a = json.loads((HERE/"results.json").read_bytes())
    b = json.loads((HERE/"timings.json").read_bytes())
    check(a["source"]==b["source"]==lock(),"source")
    return a["domains"],b["domains"]


if __name__=="__main__":
    counts,times = read()
    for d,x in counts.items():
        print(d,"earlier independent zlib",x["original"])
        for policy,study in x["policies"].items():
            for name,result in study.items():
                data,available,resets = zip(*result["randomized"],strict=True)
                print(policy,name,result["cost"],result["strata"],min(data),max(data),min(available),max(available))
                if policy=="task":
                    print("clock",times[d][name]["median_ns"])
                if "faults" in result:
                    print("isolated failures",result["faults"])
