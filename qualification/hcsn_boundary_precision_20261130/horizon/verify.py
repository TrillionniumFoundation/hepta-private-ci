"""Exact receptive field of the four published six-tick wall blocks; one-head copy counterexample."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import torch


def main(study_path):
    source=study_path.read_bytes()
    sha=hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()
    if sha!='4997b5bef91d5b678c646995676fb6ede46414d0':raise ValueError("unrecognized study.py")
    sys.path.insert(0,str(study_path.parent));from study import Model,D,LAYERS
    here=Path(__file__).resolve().parent
    tables=json.loads((here.parent/"margin_spectrum"/"tables.json").read_text())
    torch.manual_seed(991);torch.set_num_threads(1)
    model=Model("full",tables).eval();history=1+LAYERS*(6-1)
    # The published positional table has only 21 entries. Feed embedded positions directly
    # to the original blocks with fixed zero positional bias so both tests have 22 tokens.
    seq=torch.randn(1,history+1,D,requires_grad=True)
    other=seq.detach().clone();other[:,0]*=-1
    def forecast(value):
        return model.head(model.norm(model.blocks(value)))[:,-1]
    y1=forecast(seq)
    with torch.no_grad(): y2=forecast(other)
    grad=torch.autograd.grad(y1[0,3],seq)[0].abs().amax(2)[0]
    if float((y1-y2).abs().max())!=0 or grad[0].item()!=0:raise ValueError("outside-field effect")
    if not grad[-1].item()>0:raise ValueError("trivial constant check")
    # A causal head uses publicly known relative-to-start position keys. Candidate values are ±1.
    # Put log(2*(n-1)) on the first key and 0 elsewhere; its attention mass is 2/3.
    n=history+1
    weights=torch.zeros(n,dtype=torch.float64);weights[0]=math.log(2*(n-1))
    att=weights.softmax(0)
    worst=(att[0]-att[1:].sum()).item()
    result=dict(source_git_blob=sha,seed=991,published_position_entries=21,experiment_positions=n,
        layer_count=LAYERS,window=6,reachable_lags=list(range(history)),unseen_lag=history,
        different_bit_equal_last_21_max_native_logit_diff=float((y1-y2).abs().max().detach()),
        input_gradient_linf_by_lag_newest_first=grad.flip(0).tolist(),
        copy_task_best_population_accuracy_within_field=.5,copy_task_conditional_entropy_bits=1.,
        one_causal_head_first_weight=att[0].item(),minimal_signed_output_over_all_suffixes=worst,
        one_causal_head_classifier_population_accuracy=1.)
    (here/"results.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("study",type=Path)
    main(parser.parse_args().study)
