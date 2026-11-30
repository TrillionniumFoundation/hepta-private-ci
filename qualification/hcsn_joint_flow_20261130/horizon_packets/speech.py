"""Matched CDF-communication ablation on the official UCI spoken-digit split."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_limits

from horizon_packet import curvature_bound, hit, interpolate, quantize


def load_utterances(archive, name, n):
    signals=[]
    frames=[]
    for line in archive.read(name).splitlines()+[b""]:
        if line.strip():
            f=np.fromstring(line.decode(),sep=" ")
            if f.shape!=(13,):raise ValueError("bad MFCC row")
            frames.append(f)
        elif frames:
            v=np.stack(frames); pos=np.linspace(0,len(v)-1,16); lo=pos.astype(int)
            w=(pos-lo)[:,None]
            signals.append((1-w)*v[lo]+w*v[np.minimum(len(v)-1,lo+1)])
            frames=[]
    if len(signals)!=n:raise ValueError("wrong record count")
    return np.stack(signals),np.repeat(np.arange(10),n//10)


def feature_matrix(samples,times,mu,sigma):
    parts=[]
    for pos in range(0,len(samples),128):
        frames=samples[pos:pos+128].reshape(-1,4,4,13)
        margins=.01+.55*expit(frames)
        parts.append(hit(margins[...,None],times,mu,sigma).mean(axis=2))
    return np.concatenate(parts)


def ridge(xs,labels):
    ys=np.eye(10)[labels]
    x=xs.reshape((len(xs),-1)); xm=x.mean(axis=0); ym=ys.mean(axis=0)
    z=x-xm
    weights=np.linalg.solve(z.T@z+np.eye(z.shape[1]),z.T@(ys-ym))
    return weights,ym-xm@weights


def assess(x,targets,head):
    w,b=head
    scores=x.reshape((len(x),-1))@w+b
    return dict(correct=int((scores.argmax(axis=1)==targets).sum()),scores=scores)


def main():
    ap=argparse.ArgumentParser();ap.add_argument("archive",type=Path)
    ap.add_argument("--out",type=Path,default=Path("speech.json"));args=ap.parse_args()
    digest=hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if digest!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":raise ValueError("source hash")
    with ZipFile(args.archive) as archive:
        tr,y=load_utterances(archive,"Train_Arabic_Digit.txt",6600)
        te,z=load_utterances(archive,"Test_Arabic_Digit.txt",2200)
    mean=tr.mean(axis=(0,1)); sd=tr.std(axis=(0,1)); tr=(tr-mean)/sd; te=(te-mean)/sd
    sig=.23;mu=.08-.02-.5*sig**2; lo=.01;hi=1.
    tau=np.exp(np.log(lo)+(np.arange(19)+.5)*np.log(hi/lo)/19)
    with threadpool_limits(limits=1):
        tx=feature_matrix(tr,tau,mu,sig)
        ex=feature_matrix(te,tau,mu,sig)
        head=ridge(tx,y); full=assess(ex,z,head)
        correct=full['correct']; scores=full['scores']
        baseline={}
        for name,a,b in [('raw_16_frames',tr,te),('binned_means',tr.reshape(-1,4,4,13).mean(2),te.reshape(-1,4,4,13).mean(2))]:
            baseline[name]=assess(b,z,ridge(a,y))['correct']
        rows=[]
        for n in [None,3,5,9,17]:
            if n:
                knots=np.geomspace(lo,hi,n); packet=quantize(feature_matrix(te,knots,mu,sig),8)
                test=interpolate(packet,np.log(tau),lo,hi)
                j=np.clip(np.searchsorted(knots,tau,side="right")-1,0,n-2)
                bound=.5*curvature_bound(mu,sig,hi)*np.log(tau/knots[j])*np.log(knots[j+1]/tau)+.5/255
            else:
                test=quantize(ex,8);bound=np.full(19,.5/255)
            v=assess(test,z,head); s=v['scores']
            w=head[0]
            e=np.tile(bound,52)
            margins=np.einsum("i,ijk->jk",e,abs(w[:,:,None]-w[:,None,:]))
            choice=s.argmax(axis=1)
            gaps=np.take_along_axis(s,choice[:,None],axis=1)-s
            good=np.all((gaps>margins[choice]) | (np.arange(10)[None,:]==choice[:,None]),axis=1)
            if np.any(good & (choice!=scores.argmax(axis=1))):raise AssertionError("decision bound violated")
            rows.append(dict(mode="horizon_grid" if n else "direct_queried_probabilities",
                             packet_channels=n or 19,bytes_per_utterance=(n or 19)*52,
                             correct=v['correct'],prediction_changes=int((choice!=scores.argmax(axis=1)).sum()),
                             held_max_abs_feature_error=float(abs(test-ex).max()),
                             held_max_abs_logit_error=float(abs(s-scores).max()),
                             analytically_guaranteed_unchanged_using_packet_scores=int(good.sum())))
    result=dict(source_sha256=digest,script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                protocol_sha256=hashlib.sha256(Path(__file__).with_name("SPEECH_PROTOCOL.md").read_bytes()).hexdigest(),
                train=6600,test=2200,train_speakers=66,test_speakers=22,exact_correct=correct,
                simple_baselines=baseline,packets=rows)
    args.out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":main()
