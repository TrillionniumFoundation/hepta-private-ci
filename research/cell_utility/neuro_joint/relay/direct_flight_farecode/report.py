import json
from .run import HERE


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def sums(items,labels):
    return dict(zip(labels,map(sum,zip(*items,strict=True)),strict=True))


def display():
    data = read()
    fields = data["fields"]
    base = fields.index("net")
    for name in ("original","exchanged"):
        for rows in (data[name][:1],data[name][1:]):
            print(name,len(rows))
            for rule in data["rules"]:
                for codec in data["codes"]:
                    totals = sums([p[rule][codec] for p in rows],fields)
                    gains = [p[rule][codec][base]-p[rule]["legacy"][base] for p in rows]
                    print(rule,codec,totals,"versus legacy",sum(gains),min(gains),max(gains),
                          sum(k>0 for k in gains),sum(k<0 for k in gains))
    for file in ("time","time_repeat"):
        times = read(file)
        print(file,times["total"])
        for codec in data["codes"]:
            values = times["original"]["market"][codec]+times["exchanged"]["market"][codec]
            print(codec,len(values),list(map(sum,zip(*values,strict=True))))


if __name__ == "__main__":
    display()
