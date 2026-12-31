"""Audit the sealed aggregate event panels. Reads no media or per-example data."""
import argparse, hashlib, json, math, pathlib
ROOT = pathlib.Path(__file__).resolve().parent
LOCK = "bf4c62438b691be40d47922659c1661e40d85175"
CONTROL = "2b4b7078da9e20894ac7bd366128fba6aa1aa5c079d8bed101cf62a8cd7dc668"
OLD = "e2e13f67557f7697f92b12db709cc6c13b5e590b391dc97a9afa4bcdaa776cb8"
PUBLIC = ["fdcf4b04cf0c58e7bf1291424fabcc9fb3bf450a1e06d651ed82ac00fbf6fcf9","8cecb8d8e2d628fbf0935be57c438c7eeaf5b651c66c7af24c49e7c2291cdaab","05cafb69d13cf04c73286882322e25604b6da9328aa0545f9336a37f11c9a2e8","68e576f1438bc007064f91eb5d4551b821f9b17e2ad9152956610e5b682b3b0d"]
TESTS = {"match_chance":("match",None),"match_reverse":("match","reverse"),
         "event_chance":("event",None),"event_swap":("event","swap")}


def check(x):
    if not x:
        raise ValueError("event summary")


def sealed(name,digest):
    data = (ROOT/name).read_bytes()
    check(hashlib.sha256(data).hexdigest()==digest)
    return json.loads(data)


def merge(groups,primary):
    n = sum(g["n"] for g in groups)
    check(n==(20 if primary else 16))
    check(len(groups)==(4 if primary else 2) and all(g["n"]==n//len(groups) for g in groups))
    means = {k:math.fsum(g["sums"][k] for g in groups)/n for k in groups[0]["sums"]}
    check(all(0<=x<=1 for x in means.values()))
    def delta(items,a,b):
        num = sum(g["sums"][a]-(.5*g["n"] if not b else g["sums"][b]) for g in items)
        return num/sum(g["n"] for g in items)
    half = len(groups)//2
    tests = {}
    for key,(a,b) in TESTS.items():
        pos,neg,tie = [sum(g["tests"][key][i] for g in groups) for i in range(3)]
        check(pos+neg+tie==n and min(pos,neg,tie)>=0)
        p = sum(math.comb(pos+neg,j) for j in range(pos,pos+neg+1))/2**(pos+neg)
        left = delta(groups[:half],a,b)
        right = delta(groups[half:],a,b)
        d = delta(groups,a,b)
        check(abs(d-(left+right)/2)<1e-12)
        tests[key] = dict(wins=pos,losses=neg,ties=tie,delta=d,first=left,last=right,p_sign=p,
                          passes=bool(primary and left>0 and right>0 and p<=.05/4))
    report = dict(actors=n,means=means,tests=tests)
    if primary:
        check(means["clock"]==.5)
        t = tests["match_chance"]
        check(abs(means["match"]-(t["wins"]+.5*t["ties"])/n)<1e-12)
        report["claims"] = dict(assignment=tests["match_chance"]["passes"] and tests["match_reverse"]["passes"],
                                order=tests["event_chance"]["passes"] and tests["event_swap"]["passes"])
    return report


def report():
    ctrl = sealed("history_av_control.json",CONTROL)
    def verify(x):
        check(x["script_sha256"]==ctrl["script_sha256"])
        h = x["HIA"]
        check(all(h[k]==ctrl["HIA"][k] for k in ("compiler","program","weights","public")))
        check(h["steps"]==9*h["calls"])
    old = sealed("history_av_old_result.json",OLD)
    verify(old)
    check(old["dev_statistics"]["rows"]==1147)
    check(old["hand"]["pairs"]==old["dev_ridge"]["pairs"])
    # Each legacy clip pair uses two four-bin assignments and four six-pair event scores.
    check(old["HIA"]["calls"]==5+2*32*old["hand"]["pairs"])
    result = dict(lock=LOCK,legacy_seal=OLD,old={})
    for k in ("hand","dev_ridge"):
        row = old[k]
        result["old"][k] = dict(pairs=row["pairs"],ties=row["match_ties"],
                                invariant_streams=row["invariant_streams"],**merge(row["groups"],False))
    if PUBLIC:
        check(len(PUBLIC)==4)
        groups = []
        total = 0
        for i,digest in enumerate(PUBLIC):
            panel = sealed("history_av_public_%d.json"%i,digest)
            verify(panel)
            check(panel["block"]==i and panel["segments"]==10 and panel["summary"]["n"]==5)
            # Per actor: 2*24 + 4*276 primary computations plus 4+24+24 controls.
            check(panel["HIA"]["calls"]==5+5*(2*24+4*276+4+24+24))
            meta = panel["source"]
            check(meta["tail_and_member_checks"] and not meta["physical_archive_digests_verified"])
            check(meta["requests"]<=180 and meta["requested_bytes"]<48*1024**2)
            check(len(meta["ordered_member_digest"])==64)
            total += panel["member_request_bytes"]
            groups.append(panel["summary"])
        result.update(public=merge(groups,True),public_seals=PUBLIC,member_range_bytes=total)
    return result


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    b = json.dumps(report(),sort_keys=True,separators=(",",":")).encode()+b"\n"
    out = pathlib.Path(__file__).with_suffix(".json")
    if args.check:
        check(out.read_bytes()==b)
    else:
        with out.open("xb") as f:
            f.write(b)
    print(b.decode())
