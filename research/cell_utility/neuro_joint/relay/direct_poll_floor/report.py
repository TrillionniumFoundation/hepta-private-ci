from fractions import Fraction as F
from .run import HERE,root,json,lock,check


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"program")
    return v


if __name__=="__main__":
    for name,panel in read()["panels"].items():
        print(name,panel["classes"],panel["fixed"],panel["stop"],panel["local"],
              panel["control"]["size"],panel["source"])
        for delay,item in panel["delays"].items():
            print(delay,{k:v["bound"] for k,v in item.items()})
            if "proof" in item["live1"]:
                print(item["live1"])
