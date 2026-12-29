"""Static pilot audit. No scientific code, data archive or model is required."""
from fractions import Fraction as F
from hashlib import sha256
from decimal import Decimal,localcontext
from pathlib import Path
from math import isfinite
import struct
import json

INPUT="bb0be5709760c5bed8c269520b39b5a0d0c04a4b56f6d384a31f5fc22726f04d"
N=28**2


def ck(ok,label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return sha256(b).hexdigest()


def q(v):
    return F(str(v))


def fixed(v):
    return format(float(v),".12f")


def split(d):
    src=d["inputs"]
    indices={}
    ck(src["seed"]==2951,"rank seed")
    for tag,n in [("train",60000),("test",10000)]:
        prefix=("hepta-fashion-subset-v1:2951:official_"+tag+":").encode()
        ranked=sorted(range(n),key=lambda i:(sha256(prefix+str(i).encode()).digest(),i))
        stem="train" if tag=="train" else "t10k"
        ck(src["raw"][stem+"-images-idx3-ubyte"]["bytes"]==16+N*n and
           src["raw"][stem+"-labels-idx1-ubyte"]["bytes"]==8+n,"IDX lengths")
        if tag=="train":
            indices.update(train=ranked[:2048],validation=ranked[2048:2304])
        else:
            indices.update(test=ranked[:256])
    ck(set(indices["train"]).isdisjoint(indices["validation"]),"row separation")
    for k,ids in indices.items():
        section=src["parts"][k]
        n=len(ids)
        ck(section["domain"]==("t10k" if k=="test" else "train"),"domain")
        ck(section["count"]==n==sum(section["counts"])==len(set(ids)),"split sizes")
        files=section["files"]
        ck([files[tag]["bytes"] for tag in ("images.u8","labels.u8","indices.u32le")]==[n*N,n,4*n],"members")
        ck(sha(struct.pack("<%dI"%n,*ids))==files["indices.u32le"]["sha256"],"recomputed order")
    return dict(ranked=70000,indices={k:len(v) for k,v in indices.items()},ordered_hashes=3,
                distinct_train_and_validation=2304,pixel_payload_bytes=sum(len(v)*N for v in indices.values()))


def score(v,counts):
    n,pixels,mse,mae,psnr,p90,*classes=v
    ck(n==256 and pixels==n*N and len(classes)==10 and [t[0] for t in classes]==counts,"score populations")
    ck(0<mae**2<=mse<=mae<=1 and 0<=p90<=1,"normalized intensity")
    error=abs(sum(k*q(m) for k,m in classes)/n-q(mse))
    ck(error<=F(1,10**15),"weighted class MSE")
    with localcontext() as ctx:
        ctx.prec=48
        expected=-10*Decimal(str(mse)).log10()
        ck(abs(Decimal(str(psnr))-expected)<Decimal("1e-12"),"PSNR")
    return error


def costs(d,z):
    cfg=z["architecture"]
    rows,cols=cfg["input_shape"]
    stem,layers,dec,mlp=[cfg[k] for k in ("hcsn_width","hcsn_layers","decoder_width","mlp_width")]
    ck([rows,cols,stem,layers,dec,mlp]==[28,28,32,2,64,41],"dimensions")
    h=z["kind"]=="hcsn_state"
    if h:
        latent=2*layers*stem
        tensors=([cols*stem,stem]+[stem**2,stem]*(4*layers-2)+[-stem**2,-stem]*2+
                 [latent*dec,dec,dec*N,N])
        mac=rows*(cols*stem+layers*4*stem**2)+latent*dec+dec*N
        frozen=rows*2*stem**2
    else:
        latent=mlp
        tensors=[N*mlp,mlp,mlp**2,mlp,mlp*N,N]
        mac=2*N*mlp+mlp**2
        frozen=0
    allocated=sum(map(abs,tensors))
    active=sum(x for x in tensors if x>0)
    ck(z["tensors"]==tensors and z["costs"]==[active,allocated,mac,frozen],"tensor and compute inventory")
    ck(z["inactive"]==[0.0]*sum(x<0 for x in tensors),"inactive unchanged")
    ck(z["state_shapes"]==([[8,32]]*4 if h else [[8,41]]) and len(z["per_state"])==len(z["state_shapes"]),"probe shapes")
    groups={"input_encoder","output_decoder","recurrent_or_mlp_body"}
    for vector in z["gradients"]+[z["change"]]:
        ck(set(vector)==groups and all(v>0 and isfinite(v) for v in vector.values()),"group gradient or change")
    ck(all(x>0 and isfinite(x) for x in z["inputs"]+z["per_state"]),"state and input gradients")
    u=z["diagnostics"]
    ck(z["gates"]==10 and u["independent_reload_max_abs_error"]<=1e-6,"qualification")
    ck(all(u[k]==0 for k in ("independent_reload_max_abs_error","state_only_decode_max_abs_error",
                             "swap_matches_donor_output_max_abs_error","zero_state_across_input_output_spread")),
       "recorded residuals")
    ck(all(u[k]>0 for k in ("swapped_state_output_max_abs_change","vertical_flip_output_max_abs_change",
                            "vertical_flip_state_max_abs_change","zero_state_output_max_abs_change")),"probe changes")
    e=z["test_effects"]
    ck(e["swap_vs_donor_reconstruction_max_abs_error"]==0 and
       min(e["swapped_output_max_abs_change"],e["zero_output_max_abs_change"])>0,"test diagnostics")
    chosen=min(z["validation"],key=lambda m:(q(m[1][2]),m[0]))[0]
    ck([x[0] for x in z["validation"]]==[0,50,100] and chosen==z["selected"],"validation selection")
    presentations=d["plan"]["batch"]*d["plan"]["steps"]
    ck(z["counts"]==[presentations,presentations*N],"training budget")
    elapsed,save,wall,probe=z["seconds"]
    ck(min(elapsed,save,wall,probe)>0 and elapsed+save<=wall,"arm phases")
    return dict(selected=chosen,validation=[m[1][2] for m in z["validation"]],latent=latent,
                allocated=allocated,active=active,inactive=allocated-active,dense_mac=mac,
                presentation_dense_mac=mac*presentations,frozen_dense_mac_per_image=frozen,
                training_presentations=presentations,training_targets=N*presentations,
                MSE=z["test"]["normal"][2],MAE=z["test"]["normal"][3],reported_p90=z["test"]["normal"][5],
                qualification_gates=z["gates"],state_vectors=len(z["state_shapes"]),
                loop_s=elapsed,arm_s=wall,arm_other_s=fixed(q(wall)-q(save)-q(elapsed)))


def mix(a,b):
    # Continuous probability transfers preserving the reported means within classes.
    p=[F(row[0],256) for row in a[6:]]
    gains=[q(v[1])-q(u[1]) for u,v in zip(a[6:],b[6:])]
    gain=sum(x*y for x,y in zip(p,gains))
    low=min(gains)
    lever=[x-low for x in gains]
    shift=F(0)
    target=gain
    moves=[]
    for i in sorted(range(10),key=lambda k:-lever[k]):
        if target==0:
            break
        mass=min(p[i],target/lever[i])
        target-=mass*lever[i]
        shift+=mass
        moves.append([i,fixed(mass)])
    slope=lever[moves[-1][0]]
    check_gain=sum(x*max(z-slope,0) for x,z in zip(p,lever))
    ck(target==0 and shift*slope+check_gain==gain and slope>0,"TV primal and dual equality")
    leave=[(gain-x*y)/(1-x) for x,y in zip(p,gains)]
    # Separate discrete check by transferring the best whole units first.
    sorted_units=sorted((z for w,z in zip(p,lever) for _ in range(int(256*w))),reverse=True)
    k=next(j for j in range(1,257) if sum(sorted_units[:j])>=256*gain)
    ck(F(k-1,256)<shift<=F(k,256),"integer counts")
    return dict(positive_classes=[i for i,g in enumerate(gains) if g>0],
                negative_classes=[i for i,g in enumerate(gains) if g<0],
                count_weighted_advantage=fixed(gain),uniform_advantage=fixed(sum(gains)/10),
                per_class_advantage=[fixed(x) for x in gains],
                leave_one_class_out_range=list(map(fixed,[min(leave),max(leave)])),
                move_to=gains.index(low),moves=moves,min_total_variation_exact=str(shift),
                min_total_variation=fixed(shift),first_integer_reweighting_of_256=k)


def timing(d):
    t=d["timing"]
    lim=t["limits"]
    ck(lim["cpu_affinity_count"]==lim["threads"]==2 and lim["memory_max_bytes"]==2**31 and
       lim["transport_timeout_seconds"]==300 and lim["scientific_budget_seconds"]==240,"budget")
    phases=t["phases"]
    elapsed=F(0)
    for code,duration,remain in phases:
        ck(code==0 and 0<q(duration)<q(remain)<=240-elapsed,"phase timing")
        elapsed=240-q(remain)+q(duration)
    ck(elapsed<=q(t["science"])<=240 and t["science"]<=t["run"]<=t["outer"]<=300,"nested clocks")
    ck(sum(z["seconds"][2] for z in d["arms"])+d["baseline_seconds"]<=d["training_seconds"]<=phases[0][1],
       "training arm clocks")
    ck(all(u["seconds"][3]<=p[1] for u,p in zip(d["arms"],phases[1:])),"probe clocks")
    size=t["private"]["bytes"]
    ck(t["prepare_exit"]==t["outer_exit"]==1 and size>2**22 and
       (size+2**21-1)//2**21==t["fragment_count"]==3,"packaging receipt")
    return dict(child_exit=[v[0] for v in phases],science_s=t["science"],outer_s=t["outer"],
                scientific_slack_s=fixed(240-q(t["science"])),rss_kib=lim["child_peak_rss_kib"],
                reported_preparation_exit=t["prepare_exit"],outer_exit=t["outer_exit"],
                private_over_4MiB_B=size-2**22,min_parts_at_2MiB=t["fragment_count"])


def main():
    data=Path(__file__).with_name("image444.json").read_bytes()
    ck(sha(data)==INPUT,"projection")
    d=json.loads(data)
    ck(len(d["files"])==32 and len(d["external"])==3,"source inventory")
    ck(d["plan"]==dict(arms=["hcsn_state","mlp"],batch=32,eval_every=50,lr=0.001,
                      seed=2953,steps=100,threads=2),"budget agreement")
    a,b=d["arms"]
    ck([a["kind"],b["kind"]]==d["plan"]["arms"] and a["input"]==b["input"] and
       a["stream"]==b["stream"] and a["architecture"]==b["architecture"],"common observed pins")
    counts=d["inputs"]["parts"]
    fields=[("validation",x[1]) for arm in d["arms"] for x in arm["validation"]]
    fields.extend([("test",x) for arm in d["arms"] for x in arm["test"].values()])
    fields.extend(d["mean"].items())
    errors=[score(x,counts[tag]["counts"]) for tag,x in fields]
    ck(len(fields)==14,"score records")
    first,second=[costs(d,z) for z in (a,b)]
    x,y=a["test"]["normal"],b["test"]["normal"]
    ratios=[q(first["dense_mac"])/q(second["dense_mac"]),1-q(x[2])/q(y[2]),
            1-q(x[2])/q(d["mean"]["test"][2]),q(first["loop_s"])/q(second["loop_s"])]
    ck(all(abs(p-q(y))<F(1,10**12) for p,y in zip(ratios,d["ratios"])),"reported ratios")
    result=dict(projection_sha256=INPUT,head=d["head"],ordered_splits=split(d),
        clock=timing(d),arms=[first,second],baseline_mse=d["mean"]["test"][2],
        mean_checks=len(errors),max_mse_consistency_error=str(max(errors)),labels=mix(x,y),
        dense_mac_ratio=fixed(ratios[0]),reduction_mlp=fixed(ratios[1]),reduction_mean=fixed(ratios[2]),
        loop_ratio=fixed(ratios[3]),arm_ratio=fixed(q(first["arm_s"])/q(second["arm_s"])),
        hcsn_vs_mlp_relative_mse={k:fixed(q(v[2])/q(b["test"][k][2])-1) for k,v in a["test"].items()},
        hcsn_vs_mlp_relative_p90=fixed(q(x[5])/q(y[5])-1))
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
