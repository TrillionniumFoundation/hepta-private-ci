"""After-seal scoring only. Does not import the estimator, emitter or consumer."""
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audcard_blind import key, require, sha, sources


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
    raw = sys.stdin.buffer.read(1300001)
    require(len(raw) <= 1300000, "size")
    signals, (speech, indices, rows) = sources(raw)
    require(sha(signals) == prediction["blind"], "source agreement")
    labels = [Decimal(row.rsplit(b",",1)[1].decode("ascii")) for row in rows]
    require(Counter(labels) == dict(enumerate([178,182,177,183,181,182,181,179,174,180])), "distribution")
    truth = [[r["digit"], int(labels[i])+1] for r, i in zip(speech, indices, strict=True)]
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
                image_rows=len(set(indices)), image_bank_previously_evaluated=True, public_training_takes=True)


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 4, "use -IB PRED MEDIA REPLY")
    sys.stdout.buffer.write(key(evaluate(*sys.argv[1:]))+b"\n")
