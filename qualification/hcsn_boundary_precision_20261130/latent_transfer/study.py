"""Cross-initialization comparison for the positive HCSN readout."""
import os
import time
T0=float(os.environ.get("HEPTA_CHILD_START",time.perf_counter()))
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import torch
from scipy.special import xlogy
from torch import nn
from torch.nn import functional as F

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"latent_fit"))
from transfer import Online, store_native
from train import EditableWallBank, adam_epoch, evaluate, initial, mix_np, windows

SHA={"train":"57f3eb280cfe78d8cebe3aa76d7416607845416e22464dd9709ccb487f8d7b92",
     "validation":"fbf387067edf87fc0f11e8cc1708be8ff6c944f6eeb98c1e34140c8a95629a00",
     "test":"7952b062817620ac99b47296dc945942b55068d0e85baf1f95f300c7ad1480ef"}
BITS_WEIGHTS=np.array([32,16,8,4,2,1])
CLOCK=time.perf_counter


def read_data(root):
    splits=[]
    for n,sha in SHA.items():
        b=(root/(n+".bytes")).read_bytes()
        if hashlib.sha256(b).hexdigest()!=sha:raise ValueError(n)
        splits.append(windows(b))
    tr,va,te=splits
    ix=np.random.default_rng(7101).choice(len(tr),32768,replace=False)
    iv=np.linspace(0,len(va)-1,4096).round().astype(int)
    return tr[ix].copy(),va[iv].copy(),te,hashlib.sha256(ix.tobytes()).hexdigest(),hashlib.sha256(iv.tobytes()).hexdigest()


def fit_partition(tr):
    y=tr[:,6]
    together=np.bincount(tr[:,5]*27+y,minlength=27*27).reshape(27,27).astype(float)
    clusters=[([j],together[j]) for j in range(27)]
    # For counts c, n H(c/n) = n log(n) - sum c_j log(c_j).
    def impurity(c):
        total=c.sum(axis=-1)
        return xlogy(total,total)-xlogy(c,c).sum(axis=-1)
    history=[]
    while len(clusters)>2:
        counts=np.stack([x[1] for x in clusters])
        i,j=np.triu_indices(len(counts),1)
        h=impurity(counts)
        price=impurity(counts[i]+counts[j])-h[i]-h[j]
        k=int(np.argmin(price))
        a,b=int(i[k]),int(j[k])
        left,right=clusters[a],clusters[b]
        merge=sorted(left[0]+right[0])
        history.append(dict(left=left[0],right=right[0],cost_nats=float(price[k])))
        clusters=[v for q,v in enumerate(clusters) if q not in (a,b)]
        clusters.append((merge,left[1]+right[1]))
        clusters.sort(key=lambda x:x[0][0])
    bits=np.zeros(27,dtype=int);bits[clusters[1][0]]=1
    w=bits[tr[:,:6]]@BITS_WEIGHTS
    prior=(np.bincount(y,minlength=27)+.5)/(len(y)+13.5)
    count=np.bincount(w*27+y,minlength=64*27).reshape(64,27)
    q=(count+2*prior)/(count.sum(1,keepdims=True)+2)
    return np.where(bits,.98,.02),q,bits,dict(groups=[c[0] for c in clusters],merges=history,
                   occupied=int((count.sum(1)>0).sum()),train_group_fraction=float(bits[tr[:,:6]].mean()))


def hard_eval(q,bits,rows):
    loss=0.
    for k in range(0,len(rows),8192):
        t=rows[k:k+8192]
        w=bits[t[:,:6]]@BITS_WEIGHTS
        loss-=np.log(q[w,t[:,6]]).sum()
    return float(loss/len(rows)/np.log(2))


def fit_wb(tr):
    y=tr[:,6];prior=(np.bincount(y,minlength=27)+.5)/(len(y)+13.5)
    levels=[]
    keys=np.zeros(len(tr),dtype=np.int64)
    for length in range(1,7):
        keys+=tr[:,6-length]*27**(length-1)
        words,n=np.unique(keys,return_counts=True)
        pairs,pair_count=np.unique(keys*27+y,return_counts=True)
        types=np.bincount(np.searchsorted(words,pairs//27),minlength=len(words))
        levels.append((words,n,types,pairs,pair_count))
    return prior,levels


def look(keys,table,values):
    idx=np.minimum(np.searchsorted(table,keys),len(table)-1)
    return np.where(table[idx]==keys,values[idx],0)


def wb_eval(payload,rows):
    prior,levels=payload;total=0.
    for start in range(0,len(rows),8192):
        r=rows[start:start+8192];y=r[:,6];p=prior[y];k=np.zeros(len(r),dtype=np.int64)
        for length,(words,n,t,pairs,ct) in enumerate(levels,1):
            k+=r[:,6-length]*27**(length-1)
            count=look(k,words,n);types=look(k,words,t);full=look(k*27+y,pairs,ct)
            p=np.where(count>0,(full+types*p)/np.maximum(count+types,1),p)
        total-=np.log(p).sum()
    return float(total/len(rows)/np.log(2))


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.token=nn.Embedding(27,12,dtype=torch.float64)
        self.pos=nn.Parameter(torch.randn(6,12,dtype=torch.float64)*.02)
        self.layer=nn.TransformerEncoderLayer(12,2,12,batch_first=True,norm_first=True,dropout=0.,activation="gelu",dtype=torch.float64)
        self.out=nn.Linear(12,27,dtype=torch.float64)
        self.register_buffer("causal",torch.triu(torch.ones(6,6,dtype=torch.bool),diagonal=1))

    def forward(self,s):
        return self.out(self.layer(self.token(s)+self.pos,src_mask=self.causal)[:,-1])


@torch.no_grad()
def attention_eval(net,rows):
    total=0.
    for start in range(0,len(rows),1024):
        b=torch.from_numpy(rows[start:start+1024].copy())
        total+=float(F.cross_entropy(net(b[:,:6]),b[:,6],reduction="sum"))
    return total/len(rows)/math.log(2)


def main(a):
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(a.seed)
    torch.backends.mha.set_fastpath_enabled(False)
    tr,val,test,trhash,vhash=read_data(a.data)
    unigram=(np.bincount(tr[:,6],minlength=27)+.5)/(len(tr)+13.5)
    common=-np.log2(unigram[val[:,6]]).mean()
    load_end=CLOCK();t=load_end
    fam=a.arm.split("_")[-1];supervised=a.arm.startswith("supervised") or a.arm in ("direct","hard")
    frozen=a.arm in ("direct","hard","wb")
    wall=fam in ("online","adam") or a.arm=="direct"
    init_info={}
    if supervised:
        p,q,bits,init_info=fit_partition(tr)
    elif wall:
        p,q=initial(a.seed,tr)
    elif a.arm=="wb":
        payload=fit_wb(tr)
    if fam=="online":opt=Online(p,q,tr)
    if fam=="adam":
        il=torch.tensor(np.log(p)-np.log1p(-p),requires_grad=True)
        iq=torch.tensor(np.log(q),requires_grad=True)
        opt=torch.optim.Adam([il,iq],lr=.03)
    if a.arm=="attention":
        net=Attention();opt=torch.optim.Adam(net.parameters(),lr=.003)
    prep_s=CLOCK()-t
    tensor=torch.from_numpy(tr)
    rng=np.random.default_rng(87000+a.seed);hasher=hashlib.sha256()
    def eval_rows(rows):
        if wall:return evaluate(p,q,rows)
        if a.arm=="hard":return hard_eval(q,bits,rows)
        if a.arm=="wb":return wb_eval(payload,rows)
        return attention_eval(net,rows)
    def capture():
        if wall or a.arm=="hard":return dict(p=p.copy(),q=q.copy())
        if a.arm=="wb":
            return dict(prior=payload[0],**{f"L{k}_{f}":v for k,L in enumerate(payload[1],1) for f,v in enumerate(L)})
        return {k:v.detach().numpy().copy() for k,v in net.state_dict().items()}
    trace=[];gates={};fit=valid_s=export=0.;best=float("inf");sbest={};sinit=capture()
    for ep in range(1 if frozen else 21):
        if ep:
            t=CLOCK();order=rng.permutation(len(tr));hasher.update(order.tobytes())
            if fam=="online":
                for ix in np.array_split(order,128):p,q=opt.step(p,q,tr,ix)
            elif fam=="adam":
                adam_epoch(tensor,order,il,iq,opt);p=il.sigmoid().detach().numpy();q=iq.softmax(1).detach().numpy()
            else:
                net.train()
                for ix in np.array_split(order,128):
                    b=tensor[ix];opt.zero_grad(set_to_none=True);F.cross_entropy(net(b[:,:6]),b[:,6]).backward()
                    torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step()
                net.eval()
            fit+=CLOCK()-t
        t=CLOCK();valid=eval_rows(val);valid_s+=CLOCK()-t
        if valid<best:
            best=valid;selected=ep;sbest=capture()
        trace.append(dict(epoch=ep,validation=valid,fit_s=fit,validation_s=valid_s))
        hit=[str(d) for d in (.1,.2,.4) if str(d) not in gates and valid<=common-d]
        if hit:
            t=CLOCK()
            if wall:err=store_native(p,q,val[:96,:6],f"{a.arm}-{ep}.pt")
            else:
                # Controls have a different deployment graph; cost actual array save and reload.
                with tempfile.TemporaryDirectory() as td:
                    f=Path(td)/"arrays.npz";np.savez(f,**capture())
                    with np.load(f) as chk:assert all(np.isfinite(chk[k]).all() for k in chk.files)
                err=None
            export+=CLOCK()-t
            for key in hit:gates[key]=dict(epoch=ep,dev=valid,elapsed_s=CLOCK()-T0,updates_labels=ep*len(tr),
                                       fit_s=fit,valid_s=valid_s,export_s=export,native_probe_error=err)
    train_end=CLOCK();sfinal=capture()
    if wall:
        p0,q0=sinit['p'],sinit['q']
        change=dict(sender=float(abs(sfinal['p']-p0).max()),table=float(abs(sfinal['q']-q0).max()))
    else:change={}
    t=CLOCK();final_test=eval_rows(test)
    if selected==len(trace)-1:selected_test=final_test
    elif wall:
        selected_test=evaluate(sbest['p'],sbest['q'],test)
    else:
        net.load_state_dict({k:torch.from_numpy(v) for k,v in sbest.items()})
        selected_test=attention_eval(net,test)
    test_s=CLOCK()-t
    a.out.mkdir(parents=True,exist_ok=True)
    prefix=a.out/f"{a.arm}-{a.seed}"
    np.savez_compressed(str(prefix)+".npz",**{"best_"+k:v for k,v in sbest.items()},**{"final_"+k:v for k,v in sfinal.items()})
    parity={}
    if wall:
        ix=np.linspace(0,len(test)-1,256).round().astype(int)
        for tag,st in [('best',sbest),('final',sfinal)]:
            parity[tag]=store_native(st['p'],st['q'],test[ix,:6],tag+".pt")
    row=dict(arm=a.arm,seed=a.seed,ntrain=len(tr),nval=len(val),ntest=len(test),training_index_sha256=trhash,
          validation_index_sha256=vhash,shuffle_digest=hasher.hexdigest(),stream_sha256=SHA,
          common_unigram_validation=float(common),detailed_init=init_info,
          init_label_passes=2 if supervised else 1 if a.arm not in ("attention","wb") else (7 if a.arm=="wb" else 0),
          change_from_init=change,frozen=frozen,learned_parameters=1755 if wall else sum(x.numel() for x in net.parameters()) if a.arm=="attention" else None,
          init_engineering_s=prep_s,io_import_setup_s=load_end-T0,
          phases=trace,gates=gates,first_best_epoch=selected,best_dev=best,final_dev=trace[-1]['validation'],
          selected_test=selected_test,final_test=final_test,fit_s=fit,validation_s=valid_s,test_s=test_s,
          cold_to_fit_and_selection_s=train_end-T0,native_test_probe_errors=parity,through_save_s=CLOCK()-T0,process_cpu_s=time.process_time())
    Path(str(prefix)+".json").write_text(json.dumps(row,indent=1,allow_nan=False)+"\n")
    print(a.arm,a.seed,selected,round(best,5),round(selected_test,5),round(final_test,5),round(fit,2),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--arm",required=True,choices=["random_online","random_adam","supervised_online","supervised_adam","direct","hard","wb","attention"])
    parser.add_argument("--seed",type=int,required=True);parser.add_argument("--out",type=Path,required=True);main(parser.parse_args())
