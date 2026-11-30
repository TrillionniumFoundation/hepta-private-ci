"""Cross-fitted, task-supervised, nonlinear two-layer transition writes on public UCI HAR."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from scipy.interpolate import BSpline

from ordinary_label_write import (blocks, compile_graph, deployment, features, inputs, metrics,
                                  response, ridge)
from transition_timing import Layer


PRICE_SHA = "fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35"
MODES = ("affine","equity","put","dual","hinge","spline")
timer = time.perf_counter


def load_prices(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != PRICE_SHA:
        raise ValueError("wrong upstream He-Xiong pricing operator")
    spec = importlib.util.spec_from_file_location("hcsn_original_prices",path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    orig = module.Prices(module.Contract())
    grid = np.linspace(0,.45,8193)
    values = np.array([orig.equity(float(x))/orig.boundary for x in grid])
    mids = (grid[:-1]+grid[1:])/2
    exact = np.array([orig.equity(float(x))/orig.boundary for x in mids])
    gap = np.max(abs(exact-np.interp(mids,grid,values)))
    if gap > 3e-7:
        raise ValueError("pricing interpolation benchmark failed")
    return grid,values,orig.gamma,dict(grid_points=len(grid),checked_midpoints=len(mids),
                        maximum_midpoint_absolute_error=float(gap),boundary=float(orig.boundary),
                        put_downward_exponent=float(orig.gamma),put_strike_over_wall=1+1/orig.gamma)


def write(layer,w,ref):
    target = blocks(w)
    base = response(layer,ref).numpy()
    tried=[]
    for power in range(8,25,2):
        scale = 2.**(-power)
        try:
            logit,minimum=compile_graph(layer,layer.current+scale*target)
            err=float(abs(response(layer,logit).numpy()-base-scale*target).max())
            if err>1e-8:
                raise ValueError("forward error")
        except ValueError as e:
            tried.append([power,str(e)])
            continue
        return logit,scale,dict(graphs=logit.shape[0]*logit.shape[1],logits=logit.numel(),
                    scale=scale,earlier_rejections=tried,minimum_probability=minimum,
                    maximum_transfer_change_error=err,max_logit_change=float((logit-ref).abs().max()))
    raise ValueError(f"all preregistered scales rejected: {tried}")


def first_stage(layer,ref,x,y,people,x_test,shuffled):
    start=timer()
    person=np.unique(people)
    labels=(np.random.default_rng(23479).permutation(y) if shuffled else y)
    oof = np.empty((len(x),6))
    receipts = []
    fit_s = write_s = inference_s = 0.
    for fold in (0,1,2,None):
        mask=np.isin(people,person[fold::3]) if fold is not None else np.zeros(len(x),dtype=bool)
        start_phase=timer()
        w=ridge(x[~mask],labels[~mask]) if fold is not None else ridge(x,labels)
        fit_s+=timer()-start_phase
        start_phase=timer()
        logits,scale,receipt=write(layer,w,ref)
        write_s+=timer()-start_phase
        data=x[mask] if fold is not None else x_test
        start_phase=timer()
        pred=deployment(layer,logits,ref,scale,data,torch.float64)
        inference_s+=timer()-start_phase
        receipt["ridge_score_difference"]=float(abs(data@w-pred).max())
        receipt["fit_subjects"]=len(np.unique(people[~mask]))
        receipt["predictions"]=len(pred)
        receipt["fold"]=fold
        receipts.append(receipt)
        if fold is None:
            held=pred
        else:
            oof[mask]=pred
    return oof,held,dict(fold_and_full_graphs=receipts,ridge_fit_s=fit_s,
             compile_and_check_s=write_s,physical_inference_s=inference_s,total_s=timer()-start)


def channels(scores,mode,price):
    if mode=="affine":
        return scores
    a,b=np.triu_indices(6,k=1)
    x=.45*np.tanh(scores[:,a]-scores[:,b])
    if mode=="spline":
        knots=np.r_[np.repeat(-.45,4),[-.30,-.15,0.,.15,.30],np.repeat(.45,4)]
        spline=BSpline.design_matrix(x.ravel(),knots,3,extrapolate=False).toarray()
        return np.column_stack((scores,spline.reshape(len(x),-1)))
    x=np.column_stack((x,-x))
    if mode=="hinge":
        return np.column_stack((scores,np.maximum(x-.15,0)**2,np.maximum(x+.15,0)**2))
    grid,values,gamma,_=price
    fields=[scores]
    if mode in ("equity","dual"):
        fields.append(np.interp(np.maximum(x,0),grid,values))
    if mode in ("put","dual"):
        fields.append(np.where(x<=0,1.+1./gamma-np.exp(x),np.exp(-gamma*x)/gamma))
    return np.column_stack(fields)


def second_fit(x,y):
    mu=x.mean(0)
    sd=x.std(0)
    sd=np.where(sd>1e-12,sd,1.)
    standardized=features((x-mu)/sd,False)
    coef=ridge(standardized,y)
    weights=coef[:-1]/sd[:,None]
    return np.vstack((weights,coef[-1]-mu@weights))


def sign_flip(values):
    values=np.array(values)
    signs=np.array(list(itertools.product((-1,1),repeat=len(values))))
    return float(np.mean(abs(signs@values)>=abs(values.sum())-1e-10))


def main(data,price_path):
    train,truth,subject=data[0]
    test,test_y,held_people=data[1]
    x,x_test=(features(raw,False) for raw in (train,test))
    start=timer()
    price=load_prices(price_path)
    price_s=timer()-start
    layer=Layer()
    start=timer()
    layer.prepare_direct()
    contour_s=timer()-start
    ref=torch.from_numpy(np.log(np.eye(4)+layer.q/layer.gamma))
    routes={}
    firsts={}
    scores={}
    for shuffle in (False,True):
        oof,held,receipt=first_stage(layer,ref,x,truth,subject,x_test,shuffle)
        prefix="permuted_" if shuffle else ""
        firsts["permuted" if shuffle else "true"]=receipt
        scores[prefix+"first"]=held
        for mode in (("dual",) if shuffle else MODES):
            start=timer()
            oof_phi=channels(oof,mode,price)
            held_phi=channels(held,mode,price)
            gen=timer()-start
            start=timer()
            w=second_fit(oof_phi,truth)
            fit=timer()-start
            start=timer()
            logits,scale,receipt=write(layer,w,ref)
            cost=timer()-start
            held_x=features(held_phi,False)
            start=timer()
            deployed=deployment(layer,logits,ref,scale,held_x,torch.float64)
            infer=timer()-start
            dense=held_x@w
            scores[prefix+mode]=deployed
            routes[prefix+mode]=dict(first_layer_labels_shuffled=shuffle,second_layer=receipt,
                    second_input_columns=len(w)-1,channel_construction_s=gen,
                    second_stage_ridge_fit_s=fit,second_stage_physical_compile_s=cost,held_graph_inference_s=infer,
                    largest_dense_graph_score_gap=float(abs(deployed-dense).max()),
                    dense_graph_prediction_differences=int(np.sum(deployed.argmax(1)!=dense.argmax(1))))
            del oof_phi,held_phi,held_x
    perf={}
    for name,s in scores.items():
        obj=metrics(s,test_y,held_people)
        obj["mean_squared_one_hot_error"]=float(np.mean((s-np.eye(6)[test_y])**2))
        perf[name]=obj
    paired={}
    for name in ("first","affine","equity","put","hinge","spline","permuted_dual"):
        d=np.array(perf["dual"]["per_subject_accuracy"])-np.array(perf[name]["per_subject_accuracy"])
        other=scores[name].argmax(1)
        pred=scores["dual"].argmax(1)
        paired[name]=dict(dual_minus_other_subject_mean=float(d.mean()),subject_differences=d.tolist(),
                          exact_paired_two_sided_sign_flip=sign_flip(d),positive=int((d>0).sum()),
                          zero=int((d==0).sum()),negative=int((d<0).sum()),
                          dual_correct_other_wrong=int(((pred==test_y)&(other!=test_y)).sum()),
                          other_correct_dual_wrong=int(((other==test_y)&(pred!=test_y)).sum()))
    return dict(held_source_subjects=9,held_samples=len(test),training_subjects=21,
                 source_pricer_sha256=PRICE_SHA,price_table=price[-1],price_table_validation_s=price_s,
                 contour_setup_s=contour_s,first_stage=firsts,second_stage=routes,held=perf,
                 paired=paired,shared_original_test_cohort=True)


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("archive",type=Path)
    arg.add_argument("upstream_pricer",type=Path)
    args=arg.parse_args()
    if any(os.environ.get(k)!="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")):
        raise RuntimeError("use one CPU thread")
    torch.set_num_threads(1)
    with torch.no_grad():
        print(json.dumps(main(inputs(args.archive),args.upstream_pricer),indent=2,allow_nan=False))
