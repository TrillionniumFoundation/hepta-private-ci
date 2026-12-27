from .run import HERE,lock,json,check


def read():
    result = json.loads((HERE/"results.json").read_bytes())
    check(result["source"]==lock(),"source")
    return result["domains"]


if __name__=="__main__":
    for d,domain in read().items():
        for rule,methods in domain.items():
            for name,item in methods.items():
                base = item["baseline"]
                print(d,rule,name,"calls",base["calls"],"queries",base["query"],"bytes",base["exact_bytes"])
                for mode,values in item["cost"].items():
                    print(mode,values)
