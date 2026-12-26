"""Masked ties and a retrospective single-stage counterfactual on frozen public task tapes."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import struct
import sys

from share_core import HERE,digest,encode,require
from terminal_oracle import rational,word,terminal
from terminal_boxes import Decoder,robust,winner
from terminal_test import inputs

PIN = "a540b0b6b9a4ee4f67ba454b9cb5e2501f9c784b6a9974286bbe758bbfff314e"
TAPE = struct.Struct(">8HQQ")


def disagreements(decoder):
    causes = Counter()
    examples = {}
    for p,c,t in inputs():
        point = list(map(rational,map(word,(p,c,t))))
        real = (0,*terminal(*point)[2:])
        _,native = decoder.sequential(p,c,t,7)
        actual = (0,*map(rational,native[2:]))
        for mask in range(1,8):
            i,j = winner(real,mask),winner(actual,mask)
            if i==j:
                continue
            require(robust(decoder.vertices(*[(x,x) for x in point]),mask) is None,"ambiguous")
            reason = "real_tie" if real[i]==real[j] else (
                     "float_tie" if actual[i]==actual[j] else "reversed")
            causes[reason] += 1
            if reason not in examples:
                examples[reason] = [[a.hex() for a in (p,c,t)],mask,i,j]
    return dict(causes=dict(causes),first=examples)


def value(triple):
    low,zero,high = triple
    n = low+zero+high
    require(n>0,"empty")
    mean = F(high-low,n)
    # Worst 5% of loss, including a fractional split at the threshold atom.
    first = min(n,20*low)
    last = max(0,n-20*(low+zero))
    cvar = F(first-last,n)
    answer = mean-cvar/4-F(1,100)
    support = [mean-5*sum(F(w,n)*max(-r-eta,0) for r,w in zip((-1,0,1),triple,strict=True))
               -F(eta,4)-F(1,100) for eta in (-1,0,1)]
    require(answer==max(support),"fractional tail")
    return dict(counts=triple,mean=float(mean),cvar=float(cvar),
                optimum=[answer.numerator,answer.denominator],J=float(answer))


def simulate(decoder,root):
    scores = HERE/"share_results.json"
    require(digest(scores)==PIN,"source")
    doc = json.loads(scores.read_bytes())
    bank = root/"bank"
    require(digest(bank/"bank.json")==doc["bank"],"questions")
    tasks = json.loads((bank/"bank.json").read_bytes())["tasks"]
    result = []
    for meta,row in zip(tasks,doc["results"],strict=True):
        key = meta["tag"]
        tape = root/"marks"/(key+".raw")
        truth = bank/(key+".answers")
        require(key==row["tag"] and digest(tape)==row["tape"]
                and digest(truth)==meta["pins"]["answers"],"readback")
        rewards = {n:[0,0,0] for n in ("always_stop","no_bias","hinge","hist","hist_hinge")}
        changes = Counter()
        def choose(num,den):
            v = F(num,den)
            raw = 0 if v==F(1,2) else 1+int(2*num>den)
            # C=eta=0. Check the actual Q30 certificate against an exact decision.
            vote = robust(decoder.vertices((v,v),(0,0),(0,0)),7)
            exact = 1 if 7*num<den else 2 if 7*num>6*den else 0
            if vote is not None:
                require(vote==exact,"terminal")
            return raw,vote
        for fields,y in zip(TAPE.iter_unpack(tape.read_bytes()),truth.read_bytes(),strict=True):
            raw,cert = choose(*fields[-2:])
            h0,h1 = choose(fields[6],16384)
            choices = (0,raw,raw if cert is None else cert,h0,h0 if h1 is None else h1)
            for k,j in zip(rewards,choices,strict=True):
                z = 0 if y==2 or j==0 else (1 if y+1==j else -1)
                rewards[k][1+z] += 1
            changes["uncertain"] += int(cert is None)
            changes["hist_uncertain"] += int(h1 is None)
            changes["stop_instead"] += int(raw!=0 and cert==0)
        scored = {k:value(r) for k,r in rewards.items()}
        result.append(dict(tag=key,methods=scored,counts=dict(changes)))
    return result


def results(folder,root):
    decoder = Decoder(folder)
    cases = disagreements(decoder)
    require(sum(cases["causes"].values())==36,"discrepancies")
    before = decoder.calls
    trials = simulate(decoder,root)
    totals = {}
    for region in ("bj","it"):
        group = [r for r in trials if r["tag"].startswith(region)]
        totals[region] = dict(aggregate={k:value([sum(t["methods"][k]["counts"][i] for t in group)
            for i in range(3)]) for k in group[0]["methods"]},
            counts={k:sum(t["counts"][k] for t in group) for k in group[0]["counts"]},
            wins={k:sum(F(*t["methods"]["hinge"]["optimum"])>F(*t["methods"][k]["optimum"])
                  for t in group) for k in ("no_bias","hist","hist_hinge")})
    return dict(counterfactual=True,full_feedback=True,shared_task_tapes=True,
                source=PIN,historical=cases,hia_calls=decoder.calls-before,
                groups=totals,trials=trials)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(results(*map(Path,sys.argv[1:]))))
