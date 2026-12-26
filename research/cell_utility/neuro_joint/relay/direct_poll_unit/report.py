import json
from fractions import Fraction as F
from .run import HERE


def read():
    return json.loads((HERE/"results.json").read_bytes())


def show():
    for name,panel in read()["panels"].items():
        print(name)
        for field in ("fixed","shared","separate"):
            item = panel[field]
            print(field,len(item["vertices"]),item["threshold"],float(F(item["threshold"])),item["free_mean"])
        print("dual",panel["ratio"])
        for label,w in panel["checks"].items():
            print(label,*[float(F(w[k])) for k in ("price","gross","mean","wire","rounds","worst","best","activated")],
                  [float(F(v)) for v in w["share"]])


if __name__=="__main__":
    show()
