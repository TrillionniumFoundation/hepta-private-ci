import json
from .run import HERE
from .register import ARMS, TIMES, CAPS, CAPPED


def read(name="results"):
    return json.loads((HERE/(name+".json")).read_bytes())


def totals(rows):
    return list(map(sum,zip(*rows,strict=True)))


def summarize(items):
    rows = [r for p in items for r in p["notices"]]
    participants = totals(p["senders"] for p in items)
    firms = sum(k > 0 for p in items for k in p["senders"])
    return dict(senders=participants, firms=firms, notices=totals(rows),
                offer_counts=[sum(p[key] for p in items) for key in ("hidden", "tied","up","down")],
                applications=totals(p["route"]["wire"] for p in items),
                contests=sum(mask.bit_count() > 1 for p in items for mask in p["public"]),
                accounts={k:[sum(p["fees"][k] for p in items), max(p["details"][k]["background"] for p in items),
                             sum(p["details"][k]["net"] for p in items),
                             sum(p["details"][k]["net"] > 0 for p in items)] for k in items[0]["fees"]})


def display():
    result = read()
    for name in ("original","exchanged"):
        panels = result[name]["observed"]["panels"]
        for group in (panels[:1],panels[1:]):
            print(name,len(group))
            for arm in ARMS:
                items = [p[arm] for p in group]
                print(arm,*summarize(items).values())
                if arm in CAPPED:
                    for mode in TIMES:
                        block = [totals(p["details"]["context"]["funding"][mode][i] for p in items)
                                 for i in range(len(CAPS))]
                        print(mode,[row[8] for row in block],[row[16] for row in block])
    for k in ("time","time_repeat"):
        time = read(k)
        print(k,time["total"],*[totals(time[name]["registrations_and_subsets"]) for name in ("original","exchanged")])


if __name__ == "__main__":
    display()
