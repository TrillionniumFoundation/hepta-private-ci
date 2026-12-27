from hashlib import sha256
from .run import HERE,lock,json,check


def read():
    frozen = (HERE/"selection.json").read_bytes()
    a = json.loads(frozen)
    b = json.loads((HERE/"results.json").read_bytes())
    check(a["source"]==b["source"]==lock(),"source")
    check(b["selection"]==sha256(frozen).hexdigest(),"decisions")
    return a["domains"],b["domains"]


if __name__=="__main__":
    train,held = read()
    for d,v in held.items():
        print(d,v["groups"],v["audit"])
        for name,item in v["rules"].items():
            optimum = item["optimum"]
            fitted = train[d]["rules"][name]["optimum"]
            print(name,item["success"],item["gain"],[optimum[k] for k in ("pointwise","adapt","minimum")],
                  "frozen fixed",fitted["fixed"],"table bytes",fitted["table_bytes"])
            for policy,row in item["deployed"].items():
                print(policy,row,item["ceilings"][policy])
