from .run import HERE,json,lock,root,check
from fractions import Fraction as F


def read():
    v = json.loads((HERE/"results.json").read_bytes())
    check(v["source"]==lock(),"program")
    return v


if __name__=="__main__":
    for label,item in read()["scenarios"].items():
        print(label,item["n"],*(float(F(item[k])) for k in
            ("mean","shared","boundary","threshold","spent","pass_rate")))
