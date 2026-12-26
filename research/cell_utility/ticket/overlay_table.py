"""Named fields only. Check both independently fitted and retrospective cuts."""
from pathlib import Path
import json
HERE = Path(__file__).parent
ORDER = ("old_only","new_only","both","neither")
WHY = ("impossible","excess","missed","correct")


def verify(a,old,mixed,anchor):
    p = a["previous"]
    for record in [p,a["at_best"]]+([a["held"]] if "held" in a else []):
        x = record["splits"]
        z = record["feasible"]
        assert set(x)==set(ORDER) and x==p["splits"]
        assert set(z)==set(WHY)
        assert all(type(i) is int and i>=0 for i in [*x.values(),*z.values()])
        assert sum(x.values())==mixed and sum(z.values())==x["neither"]
        assert z["correct"]==record["mixed"]["complete"]
        assert record["legacy"]["rows"]==old and record["mixed"]["rows"]==mixed
        assert record["legacy"]["complete"]+record["lost"]==anchor
        for k in record["all"]:
            assert record["legacy"][k]+record["mixed"][k]==record["all"][k]
    b = a["best"]
    assert b["cut"]==a["at_best"]["cut"] and b["budget"]==old//100
    assert b["retained"]==a["at_best"]["legacy"]["complete"]>=anchor-b["budget"]
    assert b["mixed"]==a["at_best"]["mixed"]["complete"]
    assert b["mixed"]<=b["maximum_mixed"]<=p["splits"]["neither"]-p["feasible"]["impossible"]
    assert anchor<=b["total"]==b["retained"]+b["mixed"]<=b["unconstrained_total"]


def rows():
    lock,score = [json.loads((HERE/f"overlay_{key}.json").read_text()) for key in ("lock","score")]
    guard = json.loads((HERE/"guard.json").read_text())
    assert set(lock)==set(score)=={"41","83","127"}
    for seed,base in zip(("41","83","127"),(1075,1127,1144)):
        assert set(lock[seed])==set(score[seed]) and len(score[seed])==8
        for name,a in sorted(score[seed].items()):
            mode,output = name.split("_")
            p = a["previous"]
            orig = guard[seed]["models"][mode]["scores"][output]["actual"]["2"]
            assert all(p[k]==orig[k] for k in ("all","legacy","correct","lost","false"))
            assert p["mixed"]==orig["novel"]
            cal = lock[seed][name]
            cp = cal["previous"]
            verify(cal,2081,279,cp["legacy"]["complete"]+cp["lost"])
            verify(a,4114,586,base)
            h,b = a["held"],a["best"]
            assert h["cut"]==cal["best"]["cut"]
            yield [seed,name,*[p["splits"][k] for k in ORDER],*[p["feasible"][k] for k in WHY],
                   p["lost"],b["maximum_mixed"],b["total"],h["lost"],h["mixed"]["complete"],h["all"]["complete"]]


def report():
    items=list(rows())
    headers=["种子","头","仅旧错","仅新错","均错","均对","无解","过低","过高","原通过","原损失","混合上限","总上限","校准损失","校准混合","校准总数"]
    assert len(items)==24 and all(len(row)==len(headers) for row in items)
    return "\n".join("|"+"|".join(map(str,row))+"|" for row in [headers,["---"]*len(headers),*items])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("checks require normal Python")
    print(report())
