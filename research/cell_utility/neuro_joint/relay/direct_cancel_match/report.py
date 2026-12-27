import json
from fractions import Fraction
from .run import HERE

data = json.loads((HERE/"results.json").read_bytes())
print(data["choice"])
for name,panels in data["evaluation"]["panels"].items():
    for key,modes in panels.items():
        print(name,key,"min",modes["local"]["lower"]/1e12)
        for mode,row in modes.items():
            print(mode,"actual",row["calls"],row["bytes"],"matches",row.get("pair_matches"),row.get("pairs"),
                  "E(calls,B),saving vs local, variance,loss pairs,excess,mean,sample",
                  *(round(row[k]/1e12,8) for k in ("expected_calls","expected_bytes","saved_local",
                                                    "variance","loss_pairs","loss_covariance","expected","sample")),
                  "losses",row["losses"],"unit cap local,ind",
                  *(float(Fraction(row[k])) if row[k] else None for k in ("break_local","break_even")))
