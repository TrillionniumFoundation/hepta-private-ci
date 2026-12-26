import json
from .run import HERE


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    out = read("results.json")
    for d,panel in out["panels"].items():
        for key,v in panel.items():
            print(d,key,v["segments"])
            for name,info in v["contrasts"].items():
                print(name)
                for field,t in info.items():
                    print(field,t["least"],t["greatest"],len(t["span"]),*t["width"])
            print(v["ranges"])


if __name__=="__main__":
    show()
