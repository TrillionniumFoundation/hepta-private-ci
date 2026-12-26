import json
from .run import HERE
from .evidence import NAMES, SCALE, sign


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    result = read("results")
    for name in ("original", "exchanged"):
        data = result[name]
        print(name, data["physical"])
        for mode in ("original", "reordered"):
            r = data[mode]
            print(mode, {k: v for k, v in r.items() if k != "endpoints"})
            for k, key in enumerate(NAMES):
                unit = SCALE if key in ("gross", "exact_gross") else SCALE*10000
                intervals = [row[k] for row in r["endpoints"]]
                print(key, [sign(row) for row in intervals],
                      [[round(x/unit, 5) for x in row] for row in intervals])
        for item in ("time", "time_repeat"):
            times = read(item)
            print(item, times["total"], *[list(map(sum, zip(*times[name][k], strict=True)))
                                        for k in ("preparation", "audit")])


if __name__ == "__main__":
    display()
