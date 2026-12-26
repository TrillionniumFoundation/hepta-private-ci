import json
from pathlib import Path
from .game import score,graph,summarize,ORDERS,METRICS,MASKS

HERE = Path(__file__).resolve().parent


def stats(cases,key):
    rows = [p["methods"][key]["records"] for p in cases]
    metrics = [list(zip(*map(score,rec),strict=True)) for rec in rows]
    panel = [summarize(rec,key=="gate") for rec in rows]
    levels = []
    for n in range(9):
        rosters = [m for m in MASKS if m.bit_count()==n]
        selection = [table[m] for table in rows for m in rosters]
        utility = [score(r) for r in selection]
        values = [sum(v) for v in zip(*utility,strict=True)]
        wire,writes,questions,wasted = [sum(v) for v in list(zip(*selection,strict=True))[1:]]
        levels.append([len(selection),*values,wire,writes,questions,wasted])
    reports = {}
    for j,k in enumerate(METRICS):
        games = [p["games"][k] for p in panel]
        total = [sum(row[j][m] for row in metrics) for m in MASKS]
        reports[k] = dict(joint=graph(total),full=total[-1],
                          edge=[sum(g["edge"][u] for g in games) for u in range(3)],
                          pair=[sum(g["pair"][u] for g in games) for u in range(3)],
                          drops=sum(g["drops"] for g in games),orders=len(games)*ORDERS,
                          low=min([*g["low"],i] for i,g in enumerate(games)),
                          high=max([*g["high"],i] for i,g in enumerate(games)))
    positive = [p["guard"] for i,p in enumerate(panel) if rows[i][-1][0]]
    return dict(levels=levels,games=reports,positive=positive,
                union=sum(p["guard"][2] for p in panel),maximum=sum(p["guard"][3] for p in panel))


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for key in ("gate","learn2"):
            for start,end in ((0,1),(1,17)):
                stats_by_role = stats(data[role]["observed"]["panels"][start:end],key)
                print(role,key,start)
                for k,v in stats_by_role.items():
                    print(k,v)


if __name__=="__main__":
    report()
