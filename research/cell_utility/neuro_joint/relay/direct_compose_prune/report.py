from hashlib import sha256
from .run import HERE,lock,json,check


def read():
    frozen = (HERE/"selection.json").read_bytes()
    first = json.loads(frozen)
    second = json.loads((HERE/"results.json").read_bytes())
    check(first["source"]==second["source"]==lock(),"source")
    check(sha256(frozen).hexdigest()==second["selection"],"decisions")
    return first["domains"],second["domains"]


if __name__=="__main__":
    a,b = read()
    for d,r in b.items():
        print(d,r["scope"])
        for base,p in r["panels"].items():
            print(base,a[d][base]["stats"],a[d][base]["filters"]["first"])
            print("all",p["all"])
            print("when all three states fail",p["unsolved"])
