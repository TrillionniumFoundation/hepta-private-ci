from fractions import Fraction as F
import json
from .run import HERE


if __name__=="__main__":
    data = json.loads((HERE/"results.json").read_bytes())
    for mode,experiment in data["games"].items():
        print(mode,experiment["lower"],experiment["upper"],experiment["iterations"],
              experiment["extra_cold"],experiment["span"],experiment["price_columns"])
        for goal,row in experiment["targets"].items():
            print(goal,*(float(F(row[v])) for v in ("minimum","joint","low","high")))
