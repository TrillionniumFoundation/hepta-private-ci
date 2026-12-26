import json
from .run import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    r = read("results")
    data = r["analysis"]
    print(r["evaluator"])
    print(data["columns"])
    print("private", data["private"])
    print("empty", data["true"][0])
    print("all", data["true"][-1])
    print("naive", data["invalid_effect"])
    print("pass", data["passed"])
    for k, result in data["rates"].items():
        credit = result["actual"]
        print("rate", int(k)/10000, "total", credit["full"]/10000, "private", result["private"]/10000)
        print("best", credit["hindsight"]/10000, len(credit["maximizing"]), credit["maximizing"][:10])
        print("vs local", result["full_vs_private"], "second", credit["second"])
        for i, row in enumerate(credit["players"]):
            m = row["marginal"]
            alt = result["invalid"]["players"][i]
            print(i, round(row["numerator"]/credit["denominator"], 6),
                  round(alt["numerator"]/credit["denominator"], 6),
                  row["last"]/10000, m["minimum"]/10000, m["maximum"]/10000,
                  m["negative"], m["zero"], m["positive"])
    for name in ("time", "time_repeat"):
        print(name, read(name))


if __name__ == "__main__":
    display()
