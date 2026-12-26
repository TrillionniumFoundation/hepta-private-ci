from .run import HERE
import json


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    for d,table in read("results.json")["outcomes"].items():
        for key,r in table.items():
            c = r["disclosed"]
            print(d,key,r["returned"],r["causal"],r["previous_lower"],c["lower"],c["upper"],
                  c["nodes"],r["direct"])


if __name__=="__main__":
    show()
