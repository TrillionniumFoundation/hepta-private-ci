from .run import HERE,DOMAINS
import json


def read():
    return json.loads((HERE/"results.json").read_bytes())


def show():
    table = read()["panels"]
    for key in sorted(table[DOMAINS[0]]):
        items = [table[d][key] for d in DOMAINS]
        print(key,*(sum(r[k] for r in items) for k in ("active","multi_peer","unrestricted_byte_ceiling")))
        for mode in ("observed","recorded","ready"):
            print(mode,[[leg,*[sum(r[mode][leg][k] for r in items)
                        for k in ("positive","sum_polls","paying","sum_bytes")]] for leg in items[0][mode]])
    flat = [v for panel in table.values() for v in panel.values()]
    print("worlds",*(sum(r["worlds"][i] for r in flat) for i in (0,1)))
    print("totals",*(sum(r[k] for r in flat) for k in ("active","multi_peer","unrestricted_byte_ceiling")))
    for mode in ("observed","recorded","ready"):
        print(mode,[[leg,*[f(r[mode][leg][k] for r in flat) for f,k in (
            (sum,"positive"),(sum,"sum_polls"),(sum,"paying"),(sum,"sum_bytes"),
            (max,"peak_polls"),(max,"peak_bytes"))]] for leg in flat[0][mode]])


if __name__=="__main__":
    show()
