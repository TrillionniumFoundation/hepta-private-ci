from .run import HERE,lock,json,check
from ..direct_repeated.study import TEACHERS


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"source")
    return v


if __name__=="__main__":
    for domain,records in read()["domains"].items():
        print(domain,records["summary"])
        for split in ("train","held"):
            panel = records[split]
            matched = panel["matched"]["/".join(TEACHERS)]
            print(split,matched)
            for label in ("matched","within","all_trials"):
                print(label,{name:(v["totals"]["n"],v["totals"]["single"],v["totals"]["extra"])
                    for name,v in panel[label].items()})
