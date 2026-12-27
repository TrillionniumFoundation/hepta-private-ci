import json
from .run import HERE


def read():
    return json.loads((HERE/"results.json").read_bytes())


def show():
    r = read()
    print(r["counts"])
    for name,p in r["panels"].items():
        print(name)
        for d,v in p.items():
            print(d,v["ceiling"])
            for key,item in v["slots"].items():
                m = item["menu"]
                good = [idx for idx,row in enumerate(m) if row["fee"]["live1"]["positive"]]
                winners = [i+1 for i,k in enumerate(item["by_release"]) if k in good]
                print(key,len(m),winners,[(m[i]["ceiling"],m[i]["fee"]["live1"]) for i in good])


if __name__=="__main__":
    show()
