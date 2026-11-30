"""Apply the same pre-existing nonlinear readout to every study representation."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

from train import (HERE, SEEDS, build_model, digest, load_data, native_features, nystrom,
                   tanh_features, timer)
from score import direction, normalize


def main(args):
    sys.path[:0]=[str(args.runner),str(args.runner/'stage')]
    import linear_native as lin
    import study
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    times={};metadata={}
    for modality in ('vision','speech'):
        args.modality=modality
        times[modality]={};t=times[modality]
        with timer(t,'ingestion'):x,y,xt,_,_=load_data(args,study)
        with timer(t,'teacher_projection'):
            teacher=lin.ridge(x,y)
            width=x.shape[-1]
            slope,_=lin.raw_affine(teacher)
            A=slope.reshape(8,width,10).transpose(1,0,2).reshape(width,80)
            basis=lin.sign_fixed(np.linalg.svd(A,full_matrices=False)[0][:,:6])
            coords=x.reshape(-1,width)@basis
            scale=coords.std(0).clip(1e-6)
            projection=.6*basis/scale
            bias=-.6*coords.mean(0)/scale
        for rep in ('projected','tanh','off','american_put'):
            with timer(t,'feature_'+rep):
                if rep in ('american_put','off'):
                    model=build_model(width,projection,bias,rep)
                    f=native_features(model,x);ft=native_features(model,xt)
                elif rep=='tanh':
                    f=tanh_features(x,projection,bias);ft=tanh_features(xt,projection,bias)
                else:
                    f=x@projection+bias;ft=xt@projection+bias
            for seed in SEEDS:
                key=rep+'_rbf'+str(seed)
                t[key]={}
                pred,meta=nystrom(f,ft,y,seed,t[key])
                metadata[modality+'_'+key]=meta
                np.save(args.out/(modality+'_'+key+'.npy'),pred,allow_pickle=False)
            print(modality,rep,flush=True)
    a,v=[np.load(args.out/(m+'_labels.npy')) for m in ('speech','vision')]
    results={}
    for rep in ('projected','tanh','off','american_put'):
        for seed in SEEDS:
            key=rep+'_rbf'+str(seed)
            s,i=[np.load(args.out/(m+'_'+key+'.npy')) for m in ('speech','vision')]
            sim=normalize(s)@normalize(i).T
            si=direction(sim,a,v);iss=direction(sim.T,v,a)
            results[key]=dict(speech_to_image=si,image_to_speech=iss,symmetric_ap=(si['macro_ap']+iss['macro_ap'])/2,
                             speech_acc=float(np.mean(s.argmax(1)==a)),vision_acc=float(np.mean(i.argmax(1)==v)))
    (HERE/'crossed.json').write_text(json.dumps(dict(results=results,metadata=metadata,times=times,
                protocol_sha256=digest(HERE/'CROSSED_PROTOCOL.md')),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--runner',type=Path,required=True);p.add_argument('--speech-dir',type=Path,required=True)
    p.add_argument('--vision-zip',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    main(p.parse_args())
