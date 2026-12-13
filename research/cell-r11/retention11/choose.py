"""Construct a fixed-queue policy without reading outcomes or held-out labels."""
from routes import *
import argparse

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("repo",type=Path)
    args.add_argument("--rule",choices=["original_direct","direct_6","pair_three_2","swap_nearest_0.5"],default="original_direct")
    args.add_argument("--positions",action="store_true",help="Print zero-based indices, no requests or labels.")
    cfg=args.parse_args()
    data,rules,chosen,released=policies(cfg.repo)
    names,texts,z,w,ranks,caps,lift,base,scores=data
    a,p=rules[cfg.rule]
    assert p==base["original"][1]
    result=dict(rule=cfg.rule,automatic=len(a),paid=len(p),queue_sha256=gen.sha(gen.payload(texts,p)),
                auto_sha256=gen.sha(json.dumps(sorted(a)).encode()))
    if cfg.positions:
        result.update(automatic_positions=sorted(a),paid_positions=sorted(p))
    print(json.dumps(result,indent=2))
