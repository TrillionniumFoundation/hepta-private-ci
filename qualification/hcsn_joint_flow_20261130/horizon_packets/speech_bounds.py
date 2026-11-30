"""Decision-specific continuous-margin bounds using the same frozen speech classifier."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import hashlib
import itertools
import json

import numpy as np
from threadpoolctl import threadpool_limits

from horizon_packet import hit, interpolation_coefficients, quantize
from speech import feature_matrix, load_utterances, ridge


def decision_intervals(head,query,knots,mu,sigma,mesh_size=4097):
    # For each margin interval, every F_t decreases in x and lies between its
    # two endpoint evaluations. Bound each signed linear combination on that
    # whole interval. Average over arbitrary mixtures independently in 52 groups.
    w,_=head
    order=list(itertools.combinations(range(w.shape[-1]),2))
    margins=np.linspace(.01,.56,mesh_size)
    probs=hit(margins[:,None],np.r_[query,knots],mu,sigma)
    middle=(probs[:-1]+probs[1:])/2
    rad=np.abs(probs[:-1]-probs[1:])/2
    interp=interpolation_coefficients(query,knots)
    lo=np.zeros(len(order)); hi=np.zeros(len(order))
    qw=w.reshape(52,len(query),-1)
    for group in qw:
        dif=group[:,[p[0] for p in order]]-group[:,[p[1] for p in order]]
        kw=interp.T@dif
        combined=np.row_stack((dif,-kw))
        center=middle@combined; uncert=rad@abs(combined)
        qerr=abs(kw).sum(axis=0)*(.5/255)
        lo+=(center-uncert).min(axis=0)-qerr
        hi+=(center+uncert).max(axis=0)+qerr
    return order,lo,hi,interp


def main():
    ap=argparse.ArgumentParser();ap.add_argument("archive",type=Path)
    ap.add_argument("--out",type=Path,default=Path("speech_bounds.json"));args=ap.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest()!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":
        raise ValueError("wrong source")
    with ZipFile(args.archive) as src:
        tr,y=load_utterances(src,"Train_Arabic_Digit.txt",6600)
        te,z=load_utterances(src,"Test_Arabic_Digit.txt",2200)
    mean=tr.mean(axis=(0,1)); sd=tr.std(axis=(0,1)); tr=(tr-mean)/sd;te=(te-mean)/sd
    lo=.01;hi=1.;sig=.23;mu=.08-.02-.5*sig**2
    query=np.exp(np.log(lo)+(np.arange(19)+.5)*np.log(hi/lo)/19)
    rows=[]
    with threadpool_limits(limits=1):
        hx=feature_matrix(tr,query,mu,sig)
        head=ridge(hx,y);w,b=head
        exact=feature_matrix(te,query,mu,sig).reshape(2200,-1)@w+b
        for n in (3,5,9,17):
            knots=np.geomspace(lo,hi,n)
            pairs,lower,upper,interp=decision_intervals(head,query,knots,mu,sig)
            packet=quantize(feature_matrix(te,knots,mu,sig),8)
            packet_scores=(packet@interp.T).reshape(2200,-1)@w+b
            guess=packet_scores.argmax(axis=1)
            guaranteed=np.ones(2200,dtype=bool)
            min_slack=np.inf
            for idx,(a,b_) in enumerate(pairs):
                pred=packet_scores[:,a]-packet_scores[:,b_]
                correction=exact[:,a]-exact[:,b_]-pred
                min_slack=min(min_slack,float(min((correction-lower[idx]).min(),(upper[idx]-correction).min())))
                guaranteed &= ~(((guess==a)&(pred+lower[idx]<=0)) | ((guess==b_)&(pred+upper[idx]>=0)))
            if np.any(guaranteed & (guess!=exact.argmax(axis=1))) or min_slack < -1e-12:
                raise AssertionError("incorrect bound")
            rows.append(dict(n=n,payload_bytes=n*52,correct=int((guess==z).sum()),
                             changed=int((guess!=exact.argmax(axis=1)).sum()),
                             guaranteed_top1_unchanged=int(guaranteed.sum()),
                             minimum_observed_slack=min_slack,maximum_pair_interval_width=float((upper-lower).max()),
                             median_pair_interval_width=float(np.median(upper-lower))))
    output=dict(script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),mesh_intervals=4096,
                source_independent_of_held_data="pair envelopes use only training head, kernel, and known margin range",rows=rows)
    args.out.write_text(json.dumps(output,indent=2)+"\n")


if __name__=="__main__":main()
