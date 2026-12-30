"""Locality proof witnesses, complete one/two-token replay and known validate files only."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import numpy as np
from certificate import ROOT, F, bounds, check, stable
from intent.weights import drive, load
from intent.route import state_scores, select
from intent_field.field import features, weights, route, CHILDREN, RESERVE, SCREEN, WORK

HERE = Path(__file__).resolve().parent
MODEL = load()
K, W = weights()
KEEP = [i for i in range(7) if i != WORK]


def pins(validation):
    names = ["intent/weights.py", "intent/WEIGHTS.json", "intent/route.py",
             "intent_field/field.py", "intent_field/WEIGHTS.json", "stem.py",
             "hia_theta.py", "intent_proof/certificate.py", "intent_proof/verify.py"]
    if validation:
        names += ["intent/evaluate.py", "intent/SOURCES.json", "intent/RESULTS.json",
                  "intent_field/DEVELOPMENT.json"]
    return {k:sha256((ROOT/k).read_bytes()).hexdigest() for k in names}


def score(x, errors):
    # Check both the production matrix-vector path and the transposed
    # multiply used for parallel diagnostic heads against coordinate deletion.
    r, m = (int(max(x[:, j]) >= 12) for j in (RESERVE, SCREEN))
    active = (0, r*(1-m), m*(1-r), r^m)
    readings = []
    cert = []
    for arm in ("clock", "hia48"):
        s, calls = state_scores(x, MODEL, arm)
        check(calls == (0 if arm == "clock" else len(x)*2*7*27))
        check(np.isfinite(s).all())
        phi = features(x, s, K)
        out = W @ phi
        check(np.array_equal(out, (phi[None,:] @ W.transpose(0,2,1))[:,0,:]))
        for v, g in enumerate(active):
            ref = s.copy()
            if g:
                ref[WORK] = 0.
            check(np.array_equal(out[v], ref))
        check(np.array_equal(out[3], out[1] if active[1] else out[2]))
        decisions = [select(a) for a in out]
        if decisions[0] in KEEP:
            check(len(set(decisions)) == 1)
        if arm == "clock":
            cert = [stable(a, errors[len(x)]) for a in out]
        if arm == "hia48":
            check(all(a is None or a == b for a,b in zip(cert,decisions,strict=True)))
        readings.append((out,decisions,phi))
    f, q = readings
    err = np.abs(f[0] - q[0])
    check(np.all(err <= err[0]))
    check(max(abs(F(a)-F(b)) for a,b in zip(f[0][0],q[0][0],strict=True)) <= errors[len(x)])
    return readings, dict(gate=f"{r}{m}", certified=cert, calls=calls,
                          errors=err.max(1).tolist())


def summarize(xs, errors):
    gates = Counter()
    calls = 0
    changed_scores = [0]*4
    changes = [0]*4
    uncertain = [0]*4
    diffs = [0]*4
    maxima = [0.]*4
    predictions = []
    for x in xs:
        (f,q), info = score(x, errors)
        calls += info["calls"]
        gates[info["gate"]] += 1
        predictions.append(q[1])
        for i in range(4):
            maxima[i] = max(maxima[i], info["errors"][i])
            uncertain[i] += int(info["certified"][i] is None)
            diffs[i] += int(f[1][i] != q[1][i])
            changes[i] += int(q[1][0] != q[1][i])
            changed_scores[i] += int(q[0][0,WORK] != q[0][i,WORK])
    check(changes[3] == changes[1]+changes[2])
    check(changed_scores[3] == changed_scores[1]+changed_scores[2])
    return dict(count=len(predictions), gates=dict(gates), hia_calls=calls,
                hia_changes=changes, hia_score_changes=changed_scores,
                uncertified=uncertain, numerical_flips=diffs,
                observed_max_errors=maxima), np.array(predictions, dtype="i1")


def short_cases(errors):
    # Tokens outside the phrase alphabet all have the same behavior.
    lex = MODEL["lexicon"]
    alphabet = sorted(set(" ".join(lex).split()))
    check("zz" not in alphabet)
    alphabet.append("zz")
    zero = (0,)*7
    one = {k:tuple(lex.get(k, zero)) for k in alphabet}
    first = {v:k for k,v in one.items()}
    second = {}
    for a,u in one.items():
        for b,v in one.items():
            phrase = a + " " + b
            if phrase in lex:
                v = tuple(map(max,v,lex[phrase]))
            second.setdefault(u+v,phrase)
    merged = {**first, **second}
    def matrices():
        for flat, phrase in merged.items():
            x = drive(phrase, MODEL)
            check(tuple(x.ravel()) == flat)
            yield x
    rows = {tuple(drive(k,MODEL)[-1]) for k in lex} | {zero}
    check(all(v[:7] in rows and v[-7:] in rows for v in merged))
    thresholds = {j:sorted({int(v[j]) for v in rows}) for j in (RESERVE, SCREEN)}
    check(thresholds == {1:[0,4,8,12,16], 6:[0,4,9,13,16]})
    stats,_ = summarize(matrices(), errors)
    return dict(token_classes=len(alphabet), one_token_matrices=len(first),
                two_token_matrices=len(second), all_possible_terminal_rows=len(rows),
                normalized_strings=len(alphabet)+len(alphabet)**2,
                reachable_guard_values=thresholds, **stats)


def span():
    words = ["insert", "serving", "windy", "stream", "textbook", "work",
             "screen", "tavern work", "tickets work"]
    ans = {}
    for arm in ("clock","hia48"):
        rows = []
        for s in words:
            x = drive(s,MODEL)
            h,_ = state_scores(x,MODEL,arm)
            rows.append(features(x,h,K))
        mat = np.array(rows)
        check(np.count_nonzero(np.triu(mat,1)) == 0 and (mat.diagonal()>0).all())
        ans[arm] = mat.diagonal().tolist()
    return dict(phrases=words, nonzero_diagonals=ans, independent_functions=9)


def boundary(errors):
    # A deliberately sought stress case. The first three words, trigger and
    # weak pulses occupy disjoint positions, all other tokens are unknown.
    words = ["zz"]*512
    words[:3] = ["titled"]*3
    words[54],words[65],words[66] = "tavern","windy","stream"
    for i in (173,258,339,432):
        words[i] = "weekend"
    for i in (145,231,344,437):
        words[i] = "latest"
    result = {}
    for name in ("active", "untouched"):
        if name == "untouched":
            words[:3] = ["zz"]*3
            words[54] = "zz"
        x = drive(" ".join(words),MODEL)
        readings, info = score(x,errors)
        for arm,(out,decisions,_) in zip(("clock","hia48"),readings,strict=True):
            info[arm] = dict(predictions=decisions, relevant_gap=abs(out[3,2]-out[3,3]),
                             parent=out[0].tolist(), both=out[3].tolist())
        direct = route(" ".join(words), "both")
        check(np.array_equal(direct["scores"], readings[1][0][3]))
        check(direct["authority"] == "DENY_ALL" and not direct["executed"])
        info["child_disagrees"] = readings[0][1][3] != readings[1][1][3]
        result[name] = info
    return result


def known(directory,errors):
    # Only the public validate files listed in intent/SOURCES.json.
    from intent.evaluate import read
    data,_ = read(directory)
    old = json.loads((ROOT/"intent/RESULTS.json").read_bytes())
    dev = json.loads((ROOT/"intent_field/DEVELOPMENT.json").read_bytes())
    check(dev["known"] and len(data) == old["rows"] == dev["stats"]["n"] == 700)
    stats,pred = summarize((drive(s,MODEL) for s,_ in data),errors)
    y = np.array([i for _,i in data])
    gains, losses, correct = [], [], []
    for i,tag in enumerate(CHILDREN):
        record = dev["stats"]["outcomes"]["hia48"][tag]
        check(sha256(pred[:,i].tobytes()).hexdigest() == record["prediction_digest"])
        good = pred[:,i]==y
        base = pred[:,0]==y
        gains.append(int((good & ~base).sum()))
        losses.append(int((base & ~good).sum()))
        correct.append(int(good.sum()))
        check((gains[i],losses[i],correct[i]) ==
              (record["improved"],record["regressed"],record["correct"]))
    check(old["max_abs_score_error"] == stats["observed_max_errors"][0])
    check(stats["hia_calls"] == old["calls"])
    check(stats["hia_score_changes"][1:3] ==
          [dev["stats"][k] for k in ("active_reserve","active_screen")])
    return dict(panel="known_700_validate_only",correct=correct,improved=gains,regressed=losses,
                matches_prior_digests=True, **stats)


def run(directory=None):
    check(K == 12 and (RESERVE,SCREEN,WORK) == (1,6,5))
    check(CHILDREN == ("base","reserve","screen","both"))
    expected = np.repeat(np.eye(7,9)[None,:,:],4,axis=0)
    expected[1,5,7] = expected[2,5,8] = -1
    expected[3,5,7:] = -1
    check(np.array_equal(expected,W))
    errors,report = bounds()
    result = dict(inputs=pins(directory is not None), order=CHILDREN)
    if directory is None:
        result.update(certificate=report, span=span(), short=short_cases(errors),
                      constructed_boundary=boundary(errors))
    else:
        result["development"] = known(directory,errors)
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        tempfile.tempdir = tmp
        result = run(*map(Path,sys.argv[1:]))
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
