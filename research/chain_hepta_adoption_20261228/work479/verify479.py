"""Offline aggregate replay for FSDD. No training, waveform I/O or external packages."""
import hashlib
import json
import math
import struct
from pathlib import Path
from collections import Counter
from fractions import Fraction as F

def check(ok, name):
    if not ok:
        raise ValueError(name)

def schedule():
    """CPU MT19937 initialization and low byte of each tempered word."""
    state=[2963+10000]
    for i in range(1,624):
        x=state[-1]
        state.append((1812433253*(x^(x>>30))+i)%(1<<32))
    out=[]
    for i in range(100*16):
        j=i%624
        if not j:
            for k in range(624):
                v=(state[k]&2**31)+(state[(k+1)%624]%(2**31))
                state[k]=state[(k+397)%624]^(v>>1)^((v&1)*0x9908B0DF)
        y=state[j]
        y^=y>>11
        y^=(y<<7)&0x9d2c5680
        y^=(y<<15)&0xefc60000
        y^=y>>18
        out.append(y%256)
    return out

def weighted(delta, counts):
    return sum(v*n for v,n in zip(delta,counts))/sum(counts)

def contrast(left,right,w):
    """left minus right. Preserve exact binary64 values as rationals for signs."""
    diff=[F(x)-F(y) for x,y in zip(left["digit"],right["digit"])]
    d=weighted(diff,w)
    tv=None
    if d==0:
        tv=0.0
    elif min(diff)<=0<=max(diff):
        # Orient to increase a negative contrast. Move mass to a maximum from
        # donors in ascending order, allowing a fractional last transfer.
        effect=diff if d<0 else [-v for v in diff]
        total=sum(w)
        target=effect.index(max(effect))
        p=[F(n,total) for n in w]
        q=p[:]
        need=abs(d)
        for i in sorted(range(len(p)),key=effect.__getitem__):
            slope=effect[target]-effect[i]
            if not need or slope==0:
                break
            moved=min(q[i],need/slope)
            q[i]-=moved
            q[target]+=moved
            need-=moved*slope
        check(need==0 and sum(q)==1 and min(q)>=0 and weighted(diff,q)==0,"TV witness")
        tv=float(sum(abs(u-v) for u,v in zip(p,q))/2)
    return dict(sample_weighted=float(d),equal_digits=float(sum(diff)/len(diff)),
                digits_below=sum(x<0 for x in diff),digits_above=sum(x>0 for x in diff),
                min_digit=float(min(diff)),max_digit=float(max(diff)),tv_to_tie=tv,
                delta_pct_of_right=100*float(d)/right["mse"])

def run(z):
    check(z["commit"]=="f8348ee430fcb6ec201c673b10bda82125c4d060" and
          z["sources"]["actual_rog_v2/results/AGGREGATE.json"][1]=="66ef9be1b49dac5374993dbef752f164670ad50ab58e8c7cad8aada1bf03949b","source")
    check(z["config"]==dict(batch=16,eval_every=50,lr=.001,seed=2963,steps=100,threads=2),"config")
    check(z["receipt"]["v1_updates"]==0 and z["receipt"]["v1_exit"]==1 and z["receipt"]["v2_exits"]==[0,0,0],"receipt")
    check(z["fsdd"][2:]==[3000,21128848],"pins")
    for s,n in zip(("train","validation","test"),(4,1,1)):
        sp=z["split"][s]
        check(n==sp["speakers"] and sp["count"]==n*64==sum(sp["n"])==sp["short_utterances"]+sp["clipped_utterances"],s)
        check(len(sp["n"])==len(sp["w"])==10 and sum(sp["w"])==sp["valid_samples"] and
              all(0<i<=j*4096 for i,j in zip(sp["w"],sp["n"])),s)
    draws=schedule()
    digest=hashlib.sha256(struct.pack("<1600I",*draws)).hexdigest()
    freq=Counter(Counter(draws).values())
    nvalid=unique=0
    keys=[]
    for key,(n,v,t) in z["exposure"].items():
        lo,hi=map(int,key.split("-"))
        keys.extend(range(lo,hi+1))
        check(n==sum(freq[i] for i in range(lo,hi+1)) and 0<v<=4096*n and lo*v<=t<=hi*v,"bin")
        nvalid+=t
        unique+=v
    check(set(draws)==set(range(256)) and sorted(freq)==sorted(keys),"sampling")
    check(unique==z["split"]["train"]["valid_samples"],"targets")
    h,m="hcsn_state","mlp"
    v=z["metrics"]["validation"]
    for k,r in z["arms"].items():
        check(r["training_batch_index_sha256"]==digest and r["train_valid_sample_targets"]==nvalid and
              r["train_utterance_presentations"]==len(draws) and r["train_max_padded_samples"]==len(draws)*4096,"draws")
        check(r["gates"]==11 and r["swap_error"]==0<r["swap_change"],"state")
        check(min((v[k+"."+str(i)]["mse"],i) for i in (0,50,100))[1]==r["selected_step"]==100,"selection")
        macs=64*(64*32+8*32**2)+128*64+64*4096 if k==h else 4096*34+34*34+34*4096
        check(r["dense_forward_macs_per_example"]==macs and r["inactive_terminal_gate_out_forward_macs_per_example"]==(131072 if k==h else 0),"MAC")
        check(r["allocated_parameters"]-r["active_parameters"]==(2112 if k==h else 0),"inactive")
    ratios={key:z["arms"][h][key]/z["arms"][m][key] for key in
            ("active_parameters","allocated_parameters","train_and_validation_seconds","dense_forward_macs_per_example","checkpoint_B")}
    check(abs(ratios["train_and_validation_seconds"]-z["receipt"]["review_time_ratio"])<1e-12 and
          abs(ratios["dense_forward_macs_per_example"]-z["receipt"]["review_mac_ratio"])<1e-12,"ratios")
    result={"projection_files":len(z["sources"]),"cost_hcsn_over_mlp":ratios,
            "training":{"index_sha256":digest,"unique":len(set(draws)),"valid":nvalid,"padding":len(draws)*4096-nvalid,
                        "occurrences_to_recordings":freq,"mean_valid_coverage":nvalid/unique,
                        "batches_with_repeated_recordings":sum(len(set(draws[i:i+16]))<16 for i in range(0,1600,16))}}
    for name,metrics in z["metrics"].items():
        w=z["split"][name]["w"]
        sil=metrics["silence"]
        avg=metrics["training_mean_waveform"]
        a,b=[metrics[k+(".normal" if name=="test" else ".100")] for k in (h,m)]
        check(len(metrics)==8,"arms")
        for lab,x in metrics.items():
            digit=x["digit"]
            check(len(digit)==10 and min(digit)>0 and x["power"]==sil["mse"] and 0<=x["mae"]**2<=x["mse"] and x["p90"]>=0,lab)
            check(abs(weighted([F(t) for t in digit],w)-F(x["mse"]))<F(x["mse"])/10**14,lab)
            check(abs(10*math.log10(x["power"]/x["mse"])-x["db"])<1e-11,lab)
        comparisons={"hcsn_mlp":contrast(a,b,w),"hcsn_mean":contrast(a,avg,w),
                     "hcsn_silence":contrast(a,sil,w),"mlp_silence":contrast(b,sil,w),"mean_silence":contrast(avg,sil,w)}
        check(all(x<y<t<u for x,y,t,u in zip(sil["digit"],avg["digit"],a["digit"],b["digit"])),"component order")
        if name=="test":
            for k,x in ((h,a),(m,b)):
                comparison=contrast(metrics[k+".cyclic_swapped_state"],x,w)
                check(comparison["sample_weighted"]<0<comparison["equal_digits"],"sensitivity")
                comparisons[k+"_swap_normal"]=comparison
                comparisons[k+"_zero_normal"]=contrast(metrics[k+".zero_state"],x,w)
        result[name]=comparisons
    return result

if __name__=="__main__":
    blob=Path(__file__).with_name("metrics479.json").read_bytes()
    check(hashlib.sha256(blob).hexdigest()=="af5d8f51730cc0add8a01a63bc889d61dbb504c13fd87f13d5c13940f5f33a41","projection")
    print(json.dumps(run(json.loads(blob)),indent=2,sort_keys=True,allow_nan=False))
