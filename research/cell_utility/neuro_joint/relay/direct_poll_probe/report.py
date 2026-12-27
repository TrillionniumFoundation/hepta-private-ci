from fractions import Fraction as F
from .run import HERE,root,check,lock,json


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"sources")
    return v


if __name__=="__main__":
    records = read()["records"]
    for label,item in sorted(records.items(),key=lambda t:int(t[0].split("/")[1])
                             if t[0].startswith("fixed") else 100):
        prices = F(item["wire"])+F(item["rounds"])
        print(label,prices,item["net"][0],item["maximum"],item["minimum"],
              [(k,v["miss"],v["repetitions"],v["ambiguity"]["mass"])
               for k,v in item["observation"].items()])
