"""Replay all candidate policies using historical transcripts after constructing routes."""
from retrieval import extra_plans as create
from generate import HERE, ROOT, corpus, norm, payload, sha
from collections import Counter
import argparse
import csv
import io
import json
from pathlib import Path

OLD = {"plain1":"retention/answers.txt", "plain2":"second/second.txt",
       "r1":"augmented/r1.txt", "r2":"augmented/r2.txt"}
NEW = {k:"augmented/"+k+".txt" for k in ("active1","active2")}


def read_answers(paid,names,path):
    seq = sorted(paid)
    answers = set()
    for row in path.read_text().splitlines():
        if not row.strip():
            continue
        j, reason = row.split()
        assert 1<=int(j)<=len(seq) and reason in names
        i = seq[int(j)-1]
        assert i not in answers
        answers.add(i)
    return answers


def table(rows):
    data = io.StringIO()
    writer = csv.DictWriter(data,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return data.getvalue().encode()


def run(repo, extra=None):
    names,texts,z,caps,lift,plans = create(repo)
    a0,p0 = plans["original"]
    a1,p1 = plans["uncapped"]
    assert sha(payload(texts,p1)) == "d976e4f8f8f787dfb9b266ddc6487e9594f1c2edea9f77ab2cb1a5be9231d65c"
    orig = {k:read_answers(p0,names,ROOT/v) for k,v in OLD.items()}
    active = {k:read_answers(p1,names,ROOT/v) for k,v in NEW.items()}
    assert len(p0|p1) == 584 and len(lift) == 35
    # Test labels enter only here, after determining all positions and answers.
    full = corpus(repo,"data_full")
    lookup = {norm(t): y for s in ("test","oos_test") for t,y in full[s]}
    y = [lookup[t] for t in texts]
    totals = Counter(y)
    assert totals["oos"] == 1000 and all(totals[c]//10 == caps[c] for c in names)
    def count(group):
        return Counter(y[i] for i in group)
    def review(plan, tag, kept):
        a,p = plans[plan]
        assert kept <= p
        h = count(a|(p-kept))
        z_over = Counter(z[i] for i in a)-Counter(caps)
        unknown = totals["oos"] - h["oos"]
        bad = {k:h[k] for k in names if h[k]>caps[k]}
        return dict(plan=plan, record=tag, auto=len(a), paid=len(p), new_paid=len(p-p0),
                    released=len((a0|p0)-(a|p)), z_over_classes=len(z_over),
                    z_excess=sum(z_over.values()), kept=len(kept), missed=unknown,
                    denied=sum(h[k] for k in names), restaurant_reviews=h["restaurant_reviews"],
                    over_classes=len(bad), breached=json.dumps(bad,sort_keys=True),
                    worst=max(h[k]/totals[k] for k in names),
                    meets=int(not z_over and not bad and unknown<=248 and len(p)<=549)),h
    if extra:
        selected,path = extra
        row,h = review(selected,"fresh",read_answers(plans[selected][1],names,path))
        return dict(sha256=sha(path.read_bytes()),queue_sha256=sha(payload(texts,plans[selected][1])),
                    score=row,by_class={k:h[k] for k in names})
    rows,summary,positions = [],{},[]
    breakdown = {k:dict(label=k,n=totals[k],cap=caps[k]) for k in names}
    for plan,(a,p) in plans.items():
        assert p <= (p0 | p1)
        if plan == "original":
            transcripts = orig
        elif plan == "uncapped":
            transcripts = active
        else:
            transcripts = {j+"_"+k: (u & p)|(v & (p-p0))
                           for j,u in orig.items() for k,v in active.items()}
        z_auto = Counter(z[i] for i in a)
        for c in names:
            breakdown[c][plan+"_auto_Z"] = z_auto[c]
        for i in sorted((a^a0)|(p^p0)):
            positions.append(dict(plan=plan,position0=i,was="auto" if i in a0 else "paid",
                                  now="auto" if i in a else "paid" if i in p else "keep"))
        trials = []
        for tag,kept in transcripts.items():
            rec,h = review(plan,tag,kept)
            rows.append(rec)
            trials.append(rec)
            for c in names:
                breakdown[c][plan+"_"+tag] = h[c]
        summary[plan]=dict(
            queue_sha256=sha(payload(texts,p)),auto=len(a),paid=len(p),
            auto_Z_over=dict(sorted((z_auto-Counter(caps)).items())),added_paid=len(p-p0),
            removed_paid=len(p0-p),paid_to_auto=len(a&p0),auto_to_keep=len(a0-(a|p)),
            paid_to_keep=len(p0-(a|p)),new_unobserved=len(p-(p0|p1)),
            runs=len(trials),passed=sum(x["meets"] for x in trials),
            missed=[x["missed"] for x in trials],denied=[x["denied"] for x in trials],
            over=[x["over_classes"] for x in trials])
    assert len(rows)==4+2+19*8
    return {"retrieval_trials.csv":table(rows),"retrieval_changes.csv":table(positions),
            "retrieval_classes.csv":table(list(breakdown.values())),
            "retrieval_summary.json":(json.dumps(summary,indent=2,sort_keys=True)+"\n").encode()}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo",type=Path)
    ap.add_argument("--out",type=Path)
    ap.add_argument("--fresh",nargs=2,metavar=("PLAN","ANSWERS"))
    args=ap.parse_args()
    if args.fresh:
        print(json.dumps(run(args.repo,(args.fresh[0],Path(args.fresh[1]))),indent=2))
    else:
        files = run(args.repo)
        if args.out:
            args.out.mkdir(exist_ok=True,parents=True)
            assert not any((args.out/k).exists() for k in files)
        for k,v in files.items():
            if args.out:
                with (args.out/k).open("xb") as f:
                    f.write(v)
            else:
                assert (HERE/k).read_bytes()==v,k
            print(k,sha(v))
