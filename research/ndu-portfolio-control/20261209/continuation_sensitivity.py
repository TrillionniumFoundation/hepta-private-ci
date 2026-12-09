"""Reprice the same 4992 deliveries at four stated values of continuation utility."""
from collections import Counter
import argparse
import json
from pathlib import Path
import math
import sys
import tempfile

from replay_joint_portfolio import digest, read, require, unpack


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    project = Path(__file__).resolve().parent
    data, head = project/"full-action-tree", project/"joint-head-control"
    sys.path.insert(0, str(head))
    from model import Model
    from solve import joint, profile

    with tempfile.TemporaryDirectory(prefix="hepta-ndu-flow-") as tmp:
        root = Path(tmp)
        unpack(root, data, {v["file"]:v for v in read(data/"PORTABLE-MANIFEST.json")})
        logits = head/"portable"
        pins = {"fit":"d607604d09035cd1ace86a9399fe599668526309aa7cbc375d0d9b77b0ba8710",
                "test":"69892f5b5527d4115c203d6781b103583a1f54beb16ab982469b32a0214955bd"}
        for fold, sha in pins.items():
            require(digest(logits/(fold+".npz")) == sha, fold)
        results = []
        for flow in [0.,1/64,1/32,1/16]:
            fit = Model(root/"run",logits,"fit",continuation_utility=flow)
            cert, pi = joint(fit)
            gain = cert["gain"]
            test = Model(root/"run",logits,"test",continuation_utility=flow)
            run = {"continuation_utility":flow,"gain":gain,"empirical_global_inverse_gap":cert["inverse_gap"],
                   "global_inverse_bounds":[cert["W_lower"],cert["W_upper"]],"complete":cert["complete"]}
            for fold, model in [("fit",fit),("frozen_test",test)]:
                prof = profile(model,gain,pi)
                words = Counter(",".join(model.words[i]) or "stop" for i in prof["terminals"])
                run[fold] = dict(W=prof["W_interval"],U=prof["U_interval"],R=prof["R_interval"],
                                 reached_words=dict(words),credits=sum(prof["costs"])/16)
            if flow in (0., 1/16):
                # Bound the disjoint set of policies choosing the opposite first decision,
                # while optimizing the continuous head gain throughout the entire range.
                opposite, alternative = (joint(fit, allow_initial_stop=False) if flow == 0.
                                         else joint(fit, word=()))
                run["opposite_initial_decision"] = {
                    "class": "must continue" if flow == 0. else "must stop",
                    "best_gain": opposite["gain"],
                    "inverse_bounds": [opposite["W_lower"], opposite["W_upper"]],
                    "lower_inverse_penalty": math.nextafter(opposite["W_lower"]-cert["W_upper"], -math.inf),
                    "lower_utility_penalty": math.nextafter(
                        math.nextafter(1/cert["W_upper"],-math.inf)
                        - math.nextafter(1/opposite["W_lower"],math.inf),-math.inf),
                    "complete": opposite["complete"],
                }
            results.append(run)
            print(json.dumps(run),flush=True)
        original = read(head/"FIT.json")
        assert results[-1]["global_inverse_bounds"] == [original["W_lower"],original["W_upper"]]
        with args.output.open("x") as out:
            json.dump(results,out,indent=2)
            out.write("\n")


if __name__ == "__main__":
    main()
