"""Check the two-repository reference trail without any model, account or private sample."""
from hashlib import sha256
from datetime import datetime
from pathlib import Path
import json
import sys
from evidence_followup import join,read
from history_20h import history,check
import evidence_numeric as old
from menu_replay import NAMES,CHAIN,TOL,HERE


def payloads(folder,receipt):
    check(receipt["verified"]==len(receipt["files"])==9)
    check(not receipt["production"] and not receipt["settlement"] and not receipt["external_models"])
    out = {}
    for entry,name in zip(receipt["files"],NAMES,strict=True):
        check(name==entry["name"])
        raw = ((folder if name in CHAIN else HERE)/(name+".json")).read_bytes()
        check(sha256(raw).hexdigest()==entry["sha256"])
        check(list(TOL.get(name,()))==entry["numerical_tolerance"])
        check(entry["byte_identical"] or name in TOL)
        out[name] = json.loads(raw)
        check(not out[name].get("production") and not out[name].get("settlement"))
    return out


def verify(d):
    menu,proof = d["menu"],d["menu_check"]
    graph,labels = d["menu_graph"],d["menu_label"]
    peer,choice = d["calc_peer"],d["calc_choice"]
    check(menu["counts"]["union"][:2]==[proof["first"],proof["last"]])
    check(proof["reconstructed"]==proof["policies"]*(472+2320))
    for k in ("new","seen","dev"):
        a,b = menu["scores"][k]["rows"],proof["panels"][k]
        check(a["union"]["correct"]==b["full"]==b["oracle_menu"]-b["lost_menu"])
        check(a["union_whole"]["correct"]==b["whole"])
        check(a["union_whole"]["by_id"]==[b["adv"],b["loss"],b["ids"]-b["adv"]-b["loss"]])
        check(b["oracle_menu"]+b["lost_intent"]==b["n"])
    budget,value = d["menu_budget"],d["menu_value"]
    check(not budget["passed"] and not value["passed"])
    check(budget["rows"]["source"]["1000"]["contacts"]==proof["costs"]["ms"]["checks"])
    for r in budget["rows"].values():
        for b,v in r.items():
            gain = v["correct"]-proof["panels"]["new"]["whole"]
            check(gain==sum(v["at"])==v["added"]-v["lost"])
            check(v["net_cents"]==[100*gain-v["contacts"]*f for f in budget["prices"]])
    check(value["verified"]["solved"]==1084*56 and value["verified"]["comparisons"]==1084*(55+472))
    r = labels["results"]
    check(r["none_selected"]["new"]==value["results"]["dev"]["32"]["correct"])
    check(r["none_all"]["new"]==proof["panels"]["new"]["full"])
    check(labels["compared"]==labels["checks"]*2*2320)
    paths = graph["paths"]
    for k in ("local","all"):
        for drop,case in paths[k]["cases"].items():
            name = "local" if k=="local" else "out"+drop
            check(case["fresh"]==r[name]["new"] and case["total"]==r[name]["total"])
            check(case["by_owner"]==r[name]["receivers"] and case["novel_change"]==r[name]["new_receivers"])
    for name,z in paths.items():
        check(z["floor"]==min(v["diff"] for v in z["cases"].values()))
        for c in z["cases"].values():
            check(c["total"]-r["local"]["total"]==c["diff"]==sum(c["by_owner"])==c["new"]-c["lost"])
            check(c["fresh"]-r["local"]["new"]==sum(c["novel_change"]))
            check(c["arcs"]*28289==c["packets"])
    key = paths["learned"]
    check(graph["passed"] and key["floor"]>0 and key["personal_min"]>=0)
    bad = min(min(z["novel_change"]) for z in key["cases"].values())
    check(bad<0)
    for k,v in choice["counts"].items():
        check(all(peer["metrics"][k][j]==val for j,val in v.items()))
    fixed = d["calc_graph"]["settings"][1]
    check(fixed["reference"]=="local" and fixed["full"]["floor"]==peer["metrics"]["all"]["floor"])
    return dict(verified_actions=[proof["reconstructed"],graph["replayed_actions"],choice["choices"]],
        first=[proof["panels"]["new"]["whole"],proof["panels"]["new"]["full"],proof["panels"]["new"]["oracle_menu"]],
        feedback=[r[k]["new"] for k in ("none_selected","pick_whole","four_none","four_whole")],
        choices={name:z["cases"]["-1"]["total"] for name,z in paths.items()},
        worst_novel_owner=bad,static_safe=fixed["bounds"]["3"]["safe_count"],adaptive_safe=peer["metrics"]["online"]["all_safe"])


def report(folder,repos=()):
    past = old.report(folder)
    commits = join(join(join(read("commits_20h"),read("commits_after_20h")),read("commits_numeric")),read("commits_menu"))
    through = [p["tip"] for p in commits]
    check(through==["15235b954d0073ae729a312d233d59753c49220a","9b22925288319322929c75947a626235accadc17"])
    h = history(commits,repos)
    check(h["counts"]==[459,106])
    elapsed = int((datetime.fromisoformat(h["last"])-datetime.fromisoformat(h["first"])).total_seconds())
    snap = read("scan182")
    check(all(a["end"]==b["start"] and a["main"]==b["main"] for a,b in zip(read("scan172"),snap,strict=True)))
    receipts = read("menu_replayed")
    return dict(summary=verify(payloads(folder,receipts)),history=h,through=through,
        publication_seconds=elapsed,reproduced=receipts["verified"]+past["reproduced"],
        branch_heads=sum(r["heads"] for r in snap),production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1]),sys.argv[2:]),sort_keys=True,separators=(",",":")))
