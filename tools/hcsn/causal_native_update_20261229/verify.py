"""Recheck archived observations, Q61 recurrence and the CPU edit effect."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def truncate(num, den):
    return (1 if num >= 0 else -1) * (abs(num) // den)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("results", type=Path)
    ap.add_argument("composition", type=Path, help="causal_native_composition_20261229/RESULTS.json")
    args = ap.parse_args()
    raw = args.composition.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == "4a7f7b177f2ef2d5171504c013c9b568c189b2eaf9c9828d7f1aaff4e5735352", "independent run")
    previous = json.loads(raw)
    trial = json.loads(args.results.read_bytes())
    need(trial["shards_sha256"] == previous["shards_sha256"], "PFT identity")
    summary = []
    for tag, row, base in zip(["0.1B", "0.5B", "1B"], trial["rows"], previous["rows"], strict=True):
        need(row["size"] == base["size"] == tag and row["metadata"]["files"] == base["metadata"]["files"], "payload")
        need(row["metadata"]["package"]["composition_model"] == base["metadata"]["package"]["model"], "identity")
        dispatch = []
        for mode in ("frozen", "proposal"):
            data = row["roles"][mode]
            first, second, cold = (data[k] for k in ("first", "second", "cold"))
            need(first["receipt"] == second["replayed"] and second["receipt"] == cold["replayed"] and
                 second["frontier"] == cold["frontier"] and cold["new_model_calls"] == 0, "recovery")
            need(cold["receipt"]["checkpoint"] == cold["frontier"]["checkpoint"], "checkpoint")
            trace = [0] * 4
            scale = 1 << 37
            for t, frame in enumerate((first, second)):
                receipt, stamp = frame["receipt"], frame["frontier"]
                need(stamp["sequence"] == t+1 and frame["new_model_calls"] == 1 and
                     receipt["checkpoint"] == stamp["checkpoint"] and receipt["deny_all"], "cell commit")
                prior = base["steps"][t]["payload"]
                need(stamp["key"] == prior["key_sha256"] and stamp["physical"] == prior["pairs_sha256"],
                     "independent physical state")
                # The older Sparse control stores the affine transform 2*PRED-Q on its next-frame wire.
                need([2*x-(1 << 24) for x in receipt["drive_q24"]] == prior["next_q24"][:4], "PRED")
                need(receipt["prediction_q24"] == [truncate(x, scale) for x in trace], "lag")
                drives = [x * scale for x in receipt["drive_q24"]]
                trace = drives if t == 0 else [truncate(7_000_003*x + 1_000_000*y, 8_000_003)
                                               for x, y in zip(trace, drives, strict=True)]
                need(trace == list(map(int, stamp["trace_q61"])) and
                     [truncate(x, scale) for x in trace] == stamp["trace_q24"], "trace")
            need(any(x % scale for x in trace), "fractional state")
            need(len(data["refusal"]) == (5 if mode == "frozen" else 7), "negative cases")
            for step in (first, second, cold):
                u = step["update"]
                need(u["live_generation"] == 1 and u["snapshot_unchanged"] and u["pre_dispatch_refusals"] == 3 and
                     u["port_calls"] == int(mode == "proposal"), "proposal gate")
            if mode == "frozen":
                need(all(k["update"]["outcome"] == "inference_only_refused" for k in (first, second, cold)), "frozen")
                need(not any(s.startswith("proposal/") for s in data["files"]), "unwanted proposal")
            else:
                report = second["update"]["proposal"]
                art = report["artifact"]
                need(report["generation"] == 2 and report["dataset"] == data["files"]["proposal/dataset"] and
                     art["candidate"] == data["files"]["proposal/candidate"], "binding")
                need(cold["update"]["proposal"] == art and art["different_scalars"] == 1, "cold proposal")
                old, new = data["candidate_check"]["old"], data["candidate_check"]["new"]
                need(f32(art["old_score"]) == old and f32(art["new_score"]) == new and
                     abs(new-.75) < abs(old-.75), "local fixture")
                need(art["index"] == 9*row["metadata"]["width"]+8 and
                     f32(f32(art["old_bias"])+max(-.125, min(.125, f32(.75-old)))) == f32(art["new_bias"]),
                     "bias edit")
            dispatch.append([x["update"]["port_calls"] for x in (first, second, cold)])
        summary.append(dict(size=tag, negative_copies=12, request_refusals=18, predictor_frames=4,
                            candidate_old=old, candidate_new=new, learner_dispatch=dispatch,
                            live_generation=1, candidate_generation=2, adoptions=0))
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
