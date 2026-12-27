"""Count legal windows by group lengths and split at the first reply. No rank-code dependency."""
from math import comb
import json
from pathlib import Path
import sys

from prefix import DOMAINS
from stream_owner import require
from ..capacity.audit import ARMS, STAGES, check, project, roster, width


def cardinality(k, m):
    # For t tools in i groups, each of length 1..16, discard compositions with a part >=17.
    windows = [1]
    sequences = [1]
    for t in range(1, k+1):
        ways = 0
        for i in range(1, min(64, t)+1):
            ways += sum((-1)**j*comb(i, j)*comb(t-1-16*j, i-1)
                        for j in range(min(i, (t-i)//16)+1))
        windows.append(ways*m**t)
        # Prefix of length t, implicit final reply. No interior reply, or first is at offset l.
        sequences.append(windows[t]+sum(windows[l]*sequences[t-l-1] for l in range(t)))
    return sequences


def audit(path):
    result = json.loads(Path(__file__).with_name("results.json").read_bytes())
    out = {}
    for domain in DOMAINS:
        m, samples, _, logs = roster(path, domain)
        rows = result["runs"][domain]
        require(logs == rows["screen"] and set(rows["cases"]) == set("CUJ"), "coverage")
        bound = max(x["sdk"]["trials"] for x in rows["cases"].values())
        terms = project(domain, m, samples, bound)
        sizes = [len(x) for group in STAGES for x in samples[group]][:bound]
        grammar = cardinality(max(sizes), m)
        curves, receipts = {}, {}
        for mode, service in rows["cases"].items():
            fees, receipts[mode] = {}, {}
            for k in ARMS:
                prices = []
                for (s, edge, flag, d, c, f), n in zip(terms[k], sizes, strict=True):
                    code = dict(U=2+width((2*m+1)**n), J=2+width(grammar[n]), C=c)[mode]
                    prices.append((s, edge, flag, d, code, f))
                row = service["routes"][k]
                fees[k], receipts[mode][k] = check("C16384", k, row, prices)
            curves[mode] = fees
            require(max(u+v+int(short > 0) for u, v, _, short in receipts[mode].values()) ==
                    service["sdk"]["trials"], "unexpected suffix")
        for k in ARMS:
            n = min(len(curves[q][k]) for q in curves)
            charge = {q: rows["cases"][q]["routes"][k]["fixed"]+sum(curves[q][k][:n]) for q in curves}
            require(rows["paired"][k] == dict(n=n, charged=charge), "paired total")
        out[domain] = receipts
    return out


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), sort_keys=True, separators=(",", ":")))
