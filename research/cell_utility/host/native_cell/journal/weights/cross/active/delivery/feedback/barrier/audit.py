"""Direct reconciliation of every measured pipe and every action against the previous experiment."""
from collections import Counter
import json
from pathlib import Path
import sys

from stream_owner import require
from ..allocation.run import project_panel
from ..solo.audit import charge, shapes, size
from .codec import ARMS, CASES


BASE = Path(__file__).parent


def saved():
    return (json.loads((BASE/"results.json").read_text()),
            json.loads((BASE.parent/"solo"/"results.json").read_text()))


def geometry(archive):
    panel = {}
    for domain in ("airline", "retail"):
        groups, _ = project_panel(archive, domain, False)
        for name, stream in groups.items():
            costs = Counter()
            for j, key in enumerate(sorted(stream, key=lambda x: x[::-1])):
                n = sum(len(window)+1 for window in stream[key])
                bits = (3**(n-1)-1).bit_length()
                octets = (bits+7)//8
                costs.update(bits=bits, octets=octets, padding=8*octets-bits)
                if not j:
                    costs["lost"] += octets
            panel[domain+"_"+name] = costs
    shape = shapes(archive)
    require(shape["proof"] == sum(x["octets"] for x in panel.values()), "direct code")
    require(shape["loss_proof"] == sum(x["lost"] for x in panel.values()), "repeat proof")
    return dict(total=shape, lanes=panel)


def reconcile(panel, before, design, case):
    total = design["total"]
    streams = len(panel["services"])
    require(before["services"].keys() == panel["services"].keys() == design["lanes"].keys(), "coverage")
    clocks, usage = Counter(), Counter()
    reports = {k: Counter() for k in ARMS}
    margins = {}
    inactive = 0
    for key, lane in panel["services"].items():
        prior = before["services"][key]
        cost = design["lanes"][key]
        usage.update(lane["usage"])
        clocks["service_ns"] += lane["elapsed_ns"]
        require(all(lane["usage"][z] == prior["usage"][z] for z in ("trials", "steps", "windows")), "schedule")
        inactive += sum(n for flag, n in lane["routes"]["Xc"]["states"].items() if flag != "0")
        for k, observed in lane["routes"].items():
            source = prior["routes"]["D" if k == "T" else k]
            expected = source["costs"].copy()
            for z in ("bits", "padding", "octets"):
                if case == "H":
                    expected[z] = 0
                elif k == "T":
                    expected[z] = cost[z]
            require(observed == dict(source, costs=expected), "price, status or effect changed")
            reports[k].update(observed["costs"])
            reports[k]["learned"] += observed["learned"]
        margins[key] = lane["routes"]["T"]["costs"]["octets"]-lane["routes"]["Fc"]["costs"]["octets"]
    require(all(usage[k] == total[k] for k in ("trials", "steps", "windows")), "shape")
    n, proof = total["trials"], total["proof"]
    steps = n if case == "L" else total["steps"]
    bills = {}
    for k, link in panel["traffic"].items():
        first, repeat, lost = link["first"], link["repeat"], link["lost_retry"]
        require(first["n"] == n and lost["n"] == streams, "coverage of retries")
        for item in ("sent", "received", "n"):
            require(link["prepare"][item] == steps, "barriers")
            require(first[item] == repeat[item]+lost[item], "different retry")
            if case == "B" and k != "T":
                require(before["traffic"][k]["first"][item] == first[item], "reference")
        head = (n+(inactive if k == "Xc" else 0)) if case == "H" else 2*n
        require(first["sent"] == head+reports[k]["octets"], "request charge")
        require(first["received"] == n+proof, "no complete proof")
        require(lost["received"] == streams+total["loss_proof"], "first evidence lost")
        if case == "H":
            require(lost["sent"] == streams, "short end")
        elif k == "T":
            require(lost["sent"] == 2*streams+total["loss_proof"], "direct repeat")
        for leg in ("order", "incomplete", "denied", "attach", "close"):
            require(link[leg]["n"] == streams, "controls")
        if k == "Xc":
            for leg in ("expired_start", "expired", "withdraw", "unauthorized"):
                require(link[leg]["n"] == streams, "missing denial")
        require(("grant" in link) == (k in ("Fc", "Xc")), "grant scope")
        for method, addition in (("minimal", n*int(k in ("Fc", "Xc"))), ("full", first["sent"]+2*steps)):
            require(link[method]["sent"] == 2*n+first["received"]+addition, "unpaid audit bytes")
            require(link[method]["received"] == link[method]["n"] == n, "audit incomplete")
            require(size(link[method+"_close"]) == 3*streams, "close proof")
            if k == "Xc":
                require(size(link[method+"_retire"]) == 3*streams, "retirement proof")
        charges = dict(
            barrier=2*steps, deliver=size(first), recovery=size(lost),
            enrollment=charge(link, "attach", "grant"),
            finish=charge(link, "commit", "close", "read", "denied", "withdraw"),
            stress=charge(link, "pending", "order", "incomplete", "repeat", "unauthorized", "expired",
                          "expired_start"),
            minimal=charge(link, "minimal", "minimal_close", "minimal_retire"),
            full=charge(link, "full", "full_close", "full_retire"))
        actual = sum(charges.values())
        require(actual == sum(map(size, link.values())), "hidden IPC")
        hot = 2*steps+size(first)
        live = hot+size(lost)
        cold = live+charges["enrollment"]+charges["finish"]
        charges.update(all=actual, hot=hot, live=live, cold=cold)
        for level in ("hot", "live", "cold"):
            for method in ("minimal", "full"):
                charges[level+"_"+method] = charges[level]+charges[method]
        bills[k] = charges
        for leg, paid in link.items():
            kind = leg.split("_")[0]
            clocks[kind+"_ns"] += paid["ns"]
            clocks["sent"] += paid["sent"]
            clocks["received"] += paid["received"]
    require(clocks["sent"]+clocks["received"] == sum(p["all"] for p in bills.values()), "case total")
    return dict(clocks=clocks, sdk=usage, outcomes=reports, bills=bills, payload_T_less_F=margins)


def summarize(results, before, design):
    return {case: reconcile(results["runs"][case], before, design, case) for case in CASES}


if __name__ == "__main__":
    design = geometry(sys.argv[1])
    print(json.dumps(dict(geometry=design, analysis=summarize(*saved(), design)), separators=(",", ":"),
                     sort_keys=True))
