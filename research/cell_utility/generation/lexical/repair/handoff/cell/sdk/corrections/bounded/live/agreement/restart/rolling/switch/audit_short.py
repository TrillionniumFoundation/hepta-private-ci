"""Audit receiver agreement, source attribution, version cost and exact paired balances."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

from prefix import Q
from stream_owner import require

HERE = Path(__file__).parent
STYLES = ("original","short","cached")


def total(entries):
    out = Counter()
    for item in entries:
        out.update(item)
    return out


def cost(entry):
    return entry["sent"] + entry["received"]


def envelope(groups, mode):
    entries = [g["costs"][mode] for g in groups]
    messages = {k:total(x["costs"][k] for x in entries) for k in entries[0]["costs"]}
    for entry in entries:
        observed = entry["receiver"]["processed"]
        prior = total(v for k,v in entry["costs"].items() if k != "close")
        require([observed[k] for k in ("n","sent","received")] ==
                [prior[k] for k in ("n","received","sent")], "wire counters")
    net = {}
    for name in ("L","M","B","X","fixed","direct"):
        if "use_"+name not in messages:
            continue
        static = name in ("fixed","direct")
        grant = messages["attach_"+("L" if static else name)]
        bind = messages["bind_"+("D" if static else name)]
        traffic = messages["use_"+name]
        startup, registration, uses = map(cost,(grant,bind,traffic))
        net[name] = dict(install=startup, bind=registration, uses=uses, total=startup+registration+uses,
                         bind_ns=bind["ns"], uses_ns=traffic["ns"], n=traffic["n"])
    return dict(applications=net, wire=cost(total(messages.values())), ns=total(messages.values())["ns"],
                audits=cost(messages["audit"]), repeats=cost(messages["repeat"]),
                rust=total(x["receiver"]["work"] for x in entries),
                reuse=total(x["reuse"] for x in entries))


def audit(data, original):
    output = {}
    require(set(data["domains"]) == set(original["domains"]) == {"airline","retail"}, "panel")
    for domain, item in data["domains"].items():
        require(all(item["check"]["controls"].values()), "withdrawal")
        base = original["domains"][domain]["primary"]["metrics"]
        for key in ("L","M","B","fixed","direct"):
            name = {"fixed":"L_fixed","direct":"L_packed"}.get(key,key)
            actual = item["full"]["metrics"][key]
            for field in ("payload","wrong","ideal_bits","prepared","brier_numerator","decisions"):
                require(actual.get(field) == base[name].get(field), "original outcomes")
        for branch in ("prior","full","check"):
            reference = item[branch]["costs"]["original"]["receiver"]["stats"]
            for style in STYLES:
                packet = item[branch]["costs"][style]
                require(packet["receiver"]["stats"] == reference, "different counts")
                if branch != "check":
                    n = 3 if branch == "prior" else 4
                    require(reference["deliveries"] == 12*(n+2), "counter mismatch")
                    require(packet["receiver"]["work"]["Score_processes"] == 12*n, "fresh read")
    for branch in ("prior","full","check"):
        groups = [g[branch] for g in data["domains"].values()]
        styles = {s:envelope(groups,s) for s in STYLES}
        metrics = {k:total(g["metrics"][k] for g in groups) for k in groups[0]["metrics"]}
        for key, met in metrics.items():
            if key == "host":
                continue
            if met["decisions"]:
                met["brier"] = float(Fraction(met["brier_numerator"], met["decisions"]*Q*Q))
            for style in STYLES:
                row = styles[style]["applications"][key]
                require(met["packets"] == row["n"], "lost primary")
                row["frame"] = row["uses"] - met["payload"]
                require(row["frame"] >= (17 if style=="original" else 6)*met["packets"], "frame")
        output[branch] = dict(metrics=metrics, transports=styles, wall_ns=sum(g["wall_ns"] for g in groups),
                              writer=total(v for g in groups for v in g["native"].values()))
    output["effect"] = {}
    for branch in ("L","M","B"):
        change = total(v["delta"][branch] for v in data["domains"].values())
        pre,post = [output[key]["metrics"][branch] for key in ("prior","full")]
        require(change["saved"] == pre["payload"] - post["payload"], "byte effect")
        require(change["corrected"] - change["lost"] == pre["wrong"] - post["wrong"], "choice effect")
        output["effect"][branch] = change
    return output


if __name__ == "__main__":
    print(json.dumps(audit(*(json.loads((HERE/file).read_text()) for file in ("short.json","results.json"))),
                     indent=2, sort_keys=True))
