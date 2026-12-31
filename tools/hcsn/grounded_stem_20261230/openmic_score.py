"""Post-seal checks and stratified acoustic scoring. No audio model imports."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from kcycle_cases import load, digest, need
from openmic_panel import ALIAS, VOICES, WORDS

HEADS = ["main","absolute","order","static"]


def metrics(y, proposed, masks):
    n = len(y)
    need(len(proposed) == len(masks) == n)
    result = {}
    for i,head in enumerate(["none",*HEADS]):
        z = [p if i == 0 or a[i-1] else -1 for p,a in zip(proposed,masks,strict=True)]
        correct = sum(b == a >= 0 for a,b in zip(y,z,strict=True))
        wrong = sum(b != a and b >= 0 for a,b in zip(y,z,strict=True))
        result[head] = dict(correct=correct,wrong=wrong,abstain=n-correct-wrong)
    return result


def score(readout, truth, folder, seal):
    data = load(readout)
    b = load(folder/"predictions.json")
    proof = load(seal)
    need(proof["predictions"] == digest(b) and b["source"] == digest(data))
    need(b["schema"] == "openmic.v1" and b["heads"] == HEADS)
    old,neg,fresh = b["old"],b["neg"],b["fresh"]
    need(len(old) == 600 and len(neg) == 8 and len(fresh) == 2 and
         all(len(s) == 74 for s in fresh) and b["invalid"] == 5 and b["vm"]["calls"] == 761)
    need([x[3] for x in neg] == data["other"])
    ids = [x[0] for x in old]
    order = sorted(range(600),key=ids.__getitem__)
    need(len(set(ids)) == 600 and len(b["cut"]) == 5)
    def check(z,cut):
        q,flag = z[1:3]
        need(len(q) == len(flag) == len(cut) == 4 and
             all(type(t) is int and 0 <= t < 2**32 for t in q+cut) and
             all(type(t) is bool for t in flag) and
             flag == [x <= y for x,y in zip(q,cut,strict=True)])
    for i,j in enumerate(order):
        check(old[j],b["cut"][i%5])
    for rows in (neg,*fresh):
        for z in rows:
            check(z,b["cut"][0])
            need(len(z[3]) == 2 and all(type(t) is int and -1 <= t <= 9 for t in z[3]))
    filtered = {}
    for i,h in enumerate(HEADS):
        def mask(key, rows):
            return [p if z[2][i] else [-1,-1] for p,z in zip(data[key],rows,strict=True)]
        want = dict(data,audio=mask("audio",old),other=mask("other",neg))
        need(digest(load(folder/(h+".json"))) == digest(want))
        filtered[h] = digest(want)
    labels = load(truth)["audio"]
    need(len(labels) == 600 and all(type(t) is int for t in labels)
         and all(labels.count(i) == 60 for i in range(10)))
    def panel(y,z):
        return metrics(y,[r[3][0] for r in z],[r[2] for r in z])
    def seen(idx):
        return metrics([labels[i] for i in idx],[data["audio"][i][0] for i in idx],
                       [old[i][2] for i in idx])
    aliases = {}
    strata = {}
    for voice,rows in zip(VOICES,fresh,strict=True):
        strata[voice] = dict(digits=panel(range(10),rows[:10]),
                             other=panel([-1]*60,rows[10:70]),
                             homophones=panel([-1]*4,rows[70:]))
        same_pcm = 0
        for k,(word,d) in enumerate(ALIAS.items()):
            a,b0 = rows[70+k],rows[d]
            need(WORDS[70+k] == word)
            if a[0] == b0[0]:
                need(a[:3] == b0[:3])
                same_pcm += 1
        aliases[voice] = same_pcm
    def totals(kind,head,key):
        return sum(s[kind][head][key] for s in strata.values())
    comparisons = {}
    for h in HEADS:
        c = totals("digits",h,"correct")
        u = totals("other",h,"wrong")
        cb = totals("digits","none","correct")
        ub = totals("other","none","wrong")
        need(c <= cb and u <= ub)
        # Independent random thinning at equal expected number of correct digits.
        comparisons[h] = dict(kept_correct=[c,cb],kept_unsafe=[u,ub],
            unsafe_expected_random=None if not cb else ub*c/cb,
            passed=bool(cb and ub and c*2 >= cb and u*cb < ub*c and
                        all(s["digits"][h]["correct"] > 0 for s in strata.values())))
    return dict(schema="openmic.score.v1",provenance=proof,filtered=filtered,
                old_oof=seen(range(600)),old_fold0=seen(order[::5]),old_neg=panel([-1]*8,neg),
                fresh=strata,alias_equal_pcm=aliases,comparison=comparisons)


if __name__ == "__main__":
    print(json.dumps(score(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
