import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
NAMES = ("correct","rows","frequent","correct_static","rows_static","worst_correct","worst_rows","official","uniform")


def read(k):
    return json.loads((HERE/k).read_bytes())


def summary():
    print("policies",NAMES)
    for d,v in read("results.json")["domains"].items():
        print(d,v["calibration"])
        for key,a in v["decisions"].items():
            print(key,a["drops"],*[round(a[k],6) for k in ("mean","gap")])
        for t,p in v["panels"].items():
            for metric,stage in (("charged","mean"),("rows","mean"),("charged","half")):
                print(t,stage,metric,*(round(p["records"][k][stage][metric],6) for k in NAMES))
            print(t,"held ceiling",p["hindsight"]["correct"])
    for file in ("timing.json","timing_repeat.json"):
        data = read(file)
        print(file,"total s",*(round(a/1e9,4) for a in data["total"]))
        for d in ("airline","retail"):
            print(d,"wall/CPU ms",[(k,*[round(a/1e6,3) for a in data[d][k]])
                                    for k in ("fit","calibration","solve","evaluation")])


if __name__=="__main__":
    summary()
