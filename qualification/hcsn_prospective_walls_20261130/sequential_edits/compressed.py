"""Exact bounded memory for repeated ridge writes, plus two protection controls."""
import argparse
import json
from pathlib import Path
import random
import subprocess

import torch
from libras import HERE, K, classes_only, constants, fit, mass, metrics, packet, sender_write, split_rows


def gram(marginal,f,reg):
    return f.T @ (marginal[:,None]*f)+marginal.sum()*reg


def protected(h,previous_counts,f,reg,inc,coverage):
    # Exact constraints on every old word in support leave its scores unchanged.
    if coverage==1.:
        assert (previous_counts>0).all()
        return h, int(torch.linalg.matrix_rank(f))
    old=f.T @ (previous_counts[:,None]*f)/previous_counts.sum()
    eig, vec=torch.linalg.eigh(old)
    order=eig.argsort(descending=True)
    eig=eig[order].clamp_min(0);vec=vec[:,order]
    rank=int(torch.searchsorted(eig.cumsum(0)/eig.sum(),torch.tensor(coverage,dtype=eig.dtype)))+1
    null=vec[:,rank:]
    G=gram(inc.sum(1),f,reg);R=f.T@inc
    if not null.shape[1]:return h,rank
    return h+null@torch.linalg.solve(null.T@G@null,null.T@(R-G@h)),rank


@torch.no_grad()
def experiment(seed,moving,train,test,f,group_size=3):
    x,y,_=train;tx,ty=test
    bits,idx,reg=constants(x,f);labels=y.argmax(1)
    class_count=y.shape[1]
    order=list(range(class_count));random.Random(41000+seed).shuffle(order)
    w=packet.initial_sender(x.shape[-1],seed,x)
    m=x.new_zeros(64); sm=x.new_zeros(64); joint=x.new_zeros(64,class_count)
    blank=x.new_zeros(f.shape[1],class_count)
    compressed=blank.clone();decayed=blank.clone();distill=blank.clone();pruned=blank.clone();exact=blank.clone()
    output=[]
    for i in range(0,class_count,group_size):
        stage=i//group_size
        new=order[i:i+group_size];seen=order[:i+group_size];old=order[:i]
        take=torch.isin(labels,torch.tensor(new)); all_seen=torch.isin(labels,torch.tensor(seen))
        if moving:w=sender_write(x[take],y[take],w,f,bits,idx,reg)
        inc=mass(x[take],w,bits).T @ y[take]
        vec=inc.sum(1);rhs=f.T@inc
        Q=gram(m,f,reg)
        retention_res=(Q@compressed-f.T@joint).abs().max().item()
        newG=gram(m+vec,f,reg)
        compressed=torch.linalg.solve(newG,Q@compressed+rhs)
        # Same recurrence with half as much weight on each older stage.
        weighted=gram(sm,f,reg)
        decayed=torch.linalg.solve(gram(.5*sm+vec,f,reg),.5*(weighted@decayed)+rhs)
        # Preserve past head predictions as targets; omit the historical ridge
        # contribution in the pseudo-target but retain total ridge in the Gram.
        predG=f.T@(m[:,None]*f)
        distill=torch.linalg.solve(newG,predG@distill+rhs)
        if stage:
            pruned,rank=protected(pruned,m,f,reg,inc,.99)
            exact,full_rank=protected(exact,m,f,reg,inc,1.)
        else:
            pruned=compressed.clone();exact=compressed.clone()
            rank=full_rank=0
        joint+=inc;m+=vec;sm=.5*sm+vec
        reference,_=fit(joint,f,reg)
        footprint=(f@(reference-compressed)).abs().max().item()
        assert footprint<1e-8
        cur=mass(x[all_seen],w,bits).T @ y[all_seen]
        ht=torch.isin(ty.argmax(1),torch.tensor(seen))
        held=mass(tx[ht],w,bits).T @ ty[ht]
        hstar,G=fit(cur,f,reg)
        arms={}
        for key,h in (("compressed",compressed),("half_life_one_stage",decayed),("pseudo_target_distill",distill),
                      ("protect_words_exact",exact),("protect_99pct",pruned)):
            diff=h-hstar
            arms[key]={"retained_current_train_excess":float(((G@diff)*diff).sum()),
                       "seen":metrics(held,f,h),"new":metrics(classes_only(held,new),f,h),
                       "old":metrics(classes_only(held,old),f,h) if old else None}
        output.append({"stage":stage+1,"positive_word_support":int((m>0).sum()),
                       "historical_rhs_max_error":retention_res,"compressed_score_error":footprint,
                       "num_protected_99pct":rank,"observed_word_rank":full_rank,"arms":arms})
    return {"seed":seed,"moving":moving,"stages":output}


def main():
    p=argparse.ArgumentParser();p.add_argument("file",type=Path);p.add_argument("out",type=Path);args=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    train,test,source=split_rows(args.file)
    js="console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))"
    f=torch.tensor(json.loads(subprocess.check_output(["node","-e",js,str(HERE.parent/"bit_channel"/"study.cjs")])),dtype=torch.float64)
    ds={"source":source,"spectrum":torch.linalg.svdvals(f).tolist(),
        "trials":[experiment(seed,moving,train,test,f) for seed in (17,41,73) for moving in (False,True)]}
    args.out.write_text(json.dumps(ds,sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
