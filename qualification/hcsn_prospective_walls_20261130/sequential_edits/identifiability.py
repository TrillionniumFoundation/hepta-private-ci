"""Matched old packet laws under sender rotation, with an exact minimax floor."""
import argparse
import json
import math
import subprocess
from pathlib import Path

import torch

from libras import HERE, constants, fit, mass, metrics


def features(rows):
    # A constant sample repeated within each of the six bins has RMS |mean|.
    mean = torch.tensor(rows, dtype=torch.float64)
    return torch.stack((mean, mean.abs()), dim=-1)


def histories():
    anchors = [
        [.15, -.2, .25, -.15, .20, -.25],
        [-.15, .20, -.25, .15, -.20, .25],
        [.31, .23, -.12, -.31, -.23, .12],
        [-.31, -.23, .12, .31, .23, -.12],
    ]
    missing = [[.55+.04*j]*6 for j in range(8)]
    zeros = [[.5*(-1)**(t+s) for t in range(6)] for s in range(2)]
    old_labels = torch.tensor([0,0,1,1]+[0]*8+[1]*8)
    new_labels = torch.tensor([2]*len(zeros))
    yold = torch.nn.functional.one_hot(old_labels,3).double()
    ynew = torch.nn.functional.one_hot(new_labels,3).double()
    flipped = [[-q for q in row] for row in missing]
    return (features(anchors+missing+flipped), features(anchors+flipped+missing),
            yold, features(zeros), ynew)


@torch.no_grad()
def evaluate():
    receiver = HERE.parent/"bit_channel"/"study.cjs"
    js = "console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))"
    f = torch.tensor(json.loads(subprocess.check_output(["node","-e",js,str(receiver)])),
                     dtype=torch.float64)
    x1, x2, yold, new_x, ynew = histories()
    bits, _, reg = constants(x1, f)
    old_w = x1.new_tensor([0.,1.,0.])
    q1, q2 = (mass(x,old_w,bits) for x in (x1,x2))
    c1, c2 = (q.T @ yold for q in (q1,q2))
    h1, h2 = (fit(c,f,reg)[0] for c in (c1,c2))
    old = {
        "identical_old_word_law_by_row_and_label": bool(torch.equal(q1,q2)),
        "identical_complete_old_word_by_class_counts": bool(torch.equal(c1,c2)),
        "identical_old_optimal_head": bool(torch.equal(h1,h2)),
        "identical_raw_anchors": bool(torch.equal(x1[:4],x2[:4])),
        "unique_old_sequences_per_world": len(torch.unique(x1.flatten(1),dim=0)),
    }
    assert all(old[key] for key in old if key.startswith("identical_"))
    result = []
    for angle in (0,1,5,15,45,90):
        a = math.radians(angle)
        w = x1.new_tensor([math.sin(a), math.cos(a), 0.])
        incoming = mass(new_x,w,bits).T @ ynew
        true_counts = [mass(x,w,bits).T @ yold + incoming for x in (x1,x2)]
        pairs = [fit(c,f,reg) for c in true_counts]
        A, G = pairs[0]
        B, G2 = pairs[1]
        gram_error = float((G-G2).abs().max())
        marginal_error = float((true_counts[0].sum(1)-true_counts[1].sum(1)).abs().max())
        delta, midpoint = A-B, (A+B)/2
        floor = float((delta*(G@delta)).sum())/4
        def excess(h,c,ref):
            return metrics(c,f,h)["obj"]-metrics(c,f,ref)["obj"]
        mid_errors = [excess(midpoint,c,ref) for c,ref in zip(true_counts,(A,B))]
        stale_head = fit(c1+incoming,f,reg)[0]
        stale_gap = [excess(stale_head,c,ref) for c,ref in zip(true_counts,(A,B))]
        assert gram_error<1e-12 and marginal_error<1e-12
        assert max(abs(q-floor) for q in mid_errors)<1e-12
        assert max(stale_gap)+1e-12>=floor>=0 and (floor>0 if angle else floor==0)
        result.append({"degrees":angle,"target_head_word_score_max_gap":float((f@delta).abs().max()),
                       "current_unlabeled_marginal_max_diff":marginal_error,
                       "current_gram_max_diff":gram_error,"minimax_excess_risk":floor,
                       "actual_midpoint_excess":mid_errors,"actual_arrival_law_excess":stale_gap,
                       "current_class_joint_total_variation":float((true_counts[0]-true_counts[1]).abs().sum())/(2*len(torch.cat((yold,ynew))))})
    return {"old_state":old,"train_old_rows":len(yold),"common_new_rows":len(ynew),
            "old_classes":2,"new_class":1,"angles":result,"torch":torch.__version__}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    torch.set_num_threads(1)
    args.out.write_text(json.dumps(evaluate(),sort_keys=True,indent=2,allow_nan=False)+"\n")
