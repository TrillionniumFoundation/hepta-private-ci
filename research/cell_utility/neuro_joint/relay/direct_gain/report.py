from collections import Counter
import json
from pathlib import Path
from statistics import median


HERE = Path(__file__).resolve().parent
COMPARISONS = ("constant","local","mix16_risk")
ORDER = ("mix","mix_clipped","constant","local","source","mix_risk","mix16_risk","mix16","local16",
         "complement","always","never")


def read(name):
    return json.loads((HERE/name).read_bytes())


def summary(results):
    groups = results["panels"]
    print("all comparisons",results["success"])
    for name in COMPARISONS:
        contrasts = [v["compared"][name] for v in groups.values()]
        print(name,"wins/ties/losses and adjusted",*(sum(op(v["delta"]) for v in contrasts)
              for op in (lambda x:x>0,lambda x:x==0,lambda x:x<0)),sum(c["interval"][0]>0 for c in contrasts))
    for k,p in groups.items():
        z = p["outcomes"]["10"]["same"]
        a = z["mix"]
        print(k,"counts, switches, wins, losses, net assistant turns",p["trials"],a["count"],a["saved"],
              a["lost"],a["net_assistant_turns"],"net",*[round(z[name]["net"],6) for name in ORDER])
        print("same / shifted gross, Δ vs uniform global, within",round(a["gross"],6),
              round(p["outcomes"]["10"]["shift"]["mix"]["gross"],6),
              round(a["delta_uniform"],6),round(a["delta_within"],6))
    for price in ("0","1","10"):
        for case in ("same","shift"):
            print(price,case,"count, wins, losses, extra turns, aggregate net units")
            for name in (ORDER if price=="10" and case=="same" else ("mix",)):
                total = Counter()
                for p in groups.values():
                    item = p["outcomes"][price][case][name]
                    total.update({k:item[k] for k in ("count","saved","lost","net_assistant_turns")})
                print(name,*total.values(),total["saved"]-total["lost"]-int(price)*total["count"]/100)
    for case in ("same","shift"):
        for key in ("identical","same_bits","different_bits","unavailable"):
            strata = [p["prompts"][case][key] for p in groups.values()]
            print(case,key,*(sum(v[k] for v in strata) for k in ("trials","switches","wins","losses")))


def clock(times):
    print("wall, CPU s",*[round(v/1e9,4) for v in times["total"]])
    for band in ("32","64"):
        selected = [item for p in times["training"]["models"].values()
                    for k,item in p.items() if k.endswith("16")== (band=="64")]
        print(band,[(name,*[round(median(x[name][j] for x in selected)/1e3,3) for j in (0,1)])
              for name in selected[0]])


if __name__=="__main__":
    summary(read("results.json"))
    for item in ("timing.json","timing_repeat.json"):
        clock(read(item))
