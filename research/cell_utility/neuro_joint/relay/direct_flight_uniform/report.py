from fractions import Fraction as F
import json
from .run import HERE


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    print(json.dumps(data["index"],indent=2))
    for token,row in data["tables"].items():
        print("n,m,k,Y,x",token)
        print("fixed",[(k,round(float(F(v)),6)) for k,v in row["controls"].items()])
        for key in ("hidden","paid"):
            sol = row[key]
            print(key,len(sol["weights"]),sol["columns"],
                  *[float(F(sol[k])) for k in ("lower","upper")])
        for key,t in row["transfer"].items():
            print(key,t["beats_controls"],t["beats_stop"],t["nonnegative"])
            for goal,result in t["targets"].items():
                print(goal,*[round(float(F(result[k])),6) for k in
                             ("worst","delta","min_increment","max_increment","min_full","max_full")],
                      result["below_stop"],result["costs"]["uses"])
                if goal==token:
                    print(result["costs"])


if __name__=="__main__":
    report()
