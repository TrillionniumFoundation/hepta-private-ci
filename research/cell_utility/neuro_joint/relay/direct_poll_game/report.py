import json
from .run import HERE,DOMAINS,MODES


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    result = read("results.json")
    print(result["examples"])
    table = result["panels"]
    for key in sorted(table[DOMAINS[0]]):
        for mode in MODES:
            items = [table[d][key][mode] for d in DOMAINS]
            print(key,mode,*[sum(v[k] for v in items) for k in
                             ("polls","wire","sum_local_polls","sum_local_bytes","extra_polls","extra_bytes","multiple")])


if __name__=="__main__":
    show()
