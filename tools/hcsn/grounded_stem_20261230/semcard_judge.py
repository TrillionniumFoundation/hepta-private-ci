"""After-seal scoring only. Does not import the estimator, emitter or consumer."""
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from semcard_custody import key, require, sha, collect


def line(seal, limit):
    b = sys.stdin.buffer.readline(limit+1)
    require(len(b) <= limit and sha(b) == seal, "seal mismatch")
    obj = json.loads(b)
    require(key(obj)+b"\n" == b, "canonical")
    return obj


def evaluate(anchor, seal, receive):
    prediction = line(anchor, 50000)
    media = line(seal, 4000000)
    observations = line(receive, 120000)
    names = {"main","no_audio","no_image","silence","empty","swap_audio","swap_image"}
    require(set(prediction["arms"]) == set(media["arms"]) == set(observations["replies"]) == names, "tasks")
    require(media["anchor"] == observations["anchor"] == anchor and observations["bundle"] == seal, "lineage")
    signals, (speech, indices, rows) = collect()
    require(sha(signals) == prediction["blind"], "source agreement")
    gate = prediction["gate"]
    require(gate["profile"] in ("full", "joint") and
            gate["permille"] == ([0,0] if gate["profile"] == "full" else [35,120]) and
            gate["audio_limit"] == 11408507 and
            gate["source"] == "c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb" and
            gate["adapter"] == "b0dfb79e93a1509fcad5e535f67eaf8389dfae76d9df9a8b2da93be9d8eb14ac" and
            gate["program"] == "09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e", "frozen settings")
    labels = []
    for row in rows:
        bits = [Decimal(x.decode("ascii")) for x in row.split()[256:]]
        require(len(bits) == 10 and all(x in (0,1) for x in bits) and sum(bits) == 1, "one-hot")
        labels.append(bits.index(1))
    digits = prediction["digits"]
    require(len(digits) == len(indices) == len(set(indices)) == 1593, "all images")
    matrix = [[0]*11 for _ in range(10)]
    wrong, withheld = [], []
    for j, (d,i) in enumerate(zip(digits, indices, strict=True)):
        require(type(d) is int and 0 <= d <= 10, "digit")
        matrix[labels[i]][d] += 1
        if d == 10:
            withheld.append(j)
        elif d != labels[i]:
            wrong.append(j)
    optical = dict(n=1593, correct=sum(matrix[d][d] for d in range(10)), errors=len(wrong),
                   abstain=len(withheld), confusion=matrix, failure_positions=wrong, abstentions=withheld)
    require(optical["correct"]+len(wrong)+len(withheld) == 1593, "coverage")
    truth = [[r["digit"], labels[i]+1] for r,i in zip(speech, indices[:40], strict=True)]
    require(Counter(r["digit"] for r in speech) == dict.fromkeys(range(10),4), "speech balance")
    require([q for _,q in prediction["arms"]["main"]] ==
            [None if x == 10 else x+1 for x in digits[:40]], "same images")
    expected = prediction["arms"]["main"]
    require(len(expected) == 40, "predictions")
    records = {}
    for mode in sorted(names):
        tally = Counter()
        failures = []
        for j, (proposal, pair, reply, answer) in enumerate(zip(prediction["arms"][mode], media["arms"][mode],
                                                                 observations["replies"][mode], truth, strict=True)):
            u, v = proposal
            a, b = expected[j]
            c, d = expected[(j+1) % 40]
            require(proposal == dict(main=[a,b], no_audio=[None,b], no_image=[a,None], silence=[None,b],
                                     empty=[a,None], swap_audio=[c,b], swap_image=[a,d])[mode], "arm")
            tally["slot_correct"] += int(u == answer[0])
            tally["quantity_correct"] += int(v == answer[1])
            if u is None or v is None:
                require(pair == [] and reply is None, "missing signal caused action")
                state = "abstain"
            else:
                require(len(pair) == 2, "media")
                head = sha(key([anchor, mode, j]))
                chain = []
                for phase, event in enumerate(pair, 1):
                    require(event[0] == phase and event[1] == head, "link")
                    head = sha(key(event))
                    chain.append(head)
                table = [100]*10
                table[u] += v
                if type(reply) is dict and set(reply) == {"error"}:
                    state = "reader_error"
                elif reply != [u, v, *chain, sha(key(table))]:
                    state = "inconsistent"
                else:
                    tally["saved_and_reversed"] += 1
                    state = "success" if proposal == answer else "wrong_delivery"
            tally[state] += 1
            if state != "success":
                failures.append([j, state])
        require(len(failures)+tally["success"] == 40, "loss of cases")
        records[mode] = dict(n=40, failures=failures, **{k:tally[k] for k in
                ("slot_correct","quantity_correct","success","wrong_delivery","abstain",
                 "reader_error","inconsistent","saved_and_reversed")})
    controls = {"undo_first":"order","byte":"pause","replay_fork":"conflict","detached":"predecessor"}
    for lane in ("txt","wav","png","apng"):
        controls["drop_"+lane] = "missing"
        controls["swap_"+lane] = "different"
    checked = observations["controls"] == controls
    passed = bool(checked and records["main"]["success"] == 40 and
                  all(records[m]["abstain"] == 40 for m in ("no_audio","no_image","silence","empty"))
                  and all(not r["reader_error"] and not r["inconsistent"] for r in records.values()))
    return dict(anchor=anchor, bundle=seal, receipt=receive, blind=sha(signals), control_ok=checked,
                tasks=records, strict_pass=passed, unique_pairs=len(set(map(tuple, truth))),
                profile=gate["profile"], optical=optical, public_training_takes=True)


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 4, "use -IB PRED MEDIA REPLY")
    sys.stdout.buffer.write(key(evaluate(*sys.argv[1:]))+b"\n")
