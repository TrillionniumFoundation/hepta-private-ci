"""Check a positive P442 observation or retain an incomplete run as incomplete."""
from pathlib import Path
import base64
import hashlib
import json
import math
import struct
import sys
import zlib

HERE=Path(__file__).resolve().parent
SCRIPT="21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b"
REFERENCE="1e43cc66e809f07434e42f0516d1a4b9f2e78d1e16c36ee64d46e98f354e8e7b"
SOURCE="327cea9a1d7624ed793073ca6c9f1aac62c567cc59f687d903bc1c6b3f040b2e"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def require(ok,where):
    if not ok:
        raise ValueError(where)

def pinned(name,pin):
    x=(HERE/name).read_bytes()
    require(sha(x)==pin,name)
    return json.loads(x)

def finite_positive(xs):
    return all(math.isfinite(x) and x>=0 for x in xs)

def f32(x):
    return struct.unpack('>f',struct.pack('>f',x))[0]

def compare_test(q,reference,sizes):
    # Original order is all full chunks by chapter, then one short chunk per chapter.
    means=q["test_means"]
    groups=q["test_groups"]
    lens=[n-1 for n in sizes[10:]]
    counts=[n//64 for n in lens]
    tails=[n%64 for n in lens]
    require(counts==[174,194] and tails==[33,53],"test splits")
    weights=[64]*sum(counts)+tails
    require(len(means)==len(weights) and len(groups)==48 and sum(weights)==23638,'coverage')
    require(finite_positive(means+groups) and all(f32(x)==x for x in means+groups),'finite FP32')
    numerator=math.fsum(groups)
    nll=numerator/sum(weights)
    require(q["test"]==[400,23638,370,nll],"sum of independent batch totals")
    sums=[v*size for v,size in zip(means,weights)]
    grouped=[math.fsum(sums[i:i+8]) for i in range(0,368,8)]+sums[-2:]
    delta=[abs(x-y) for x,y in zip(grouped,groups)]
    # A diagnostic from chunk means alone. It uses a different FP32 reduction tree.
    top=max(means)
    risk=top+math.log(math.fsum(math.exp(2*(x-top)) for x in means)/len(means))/2
    require(abs(risk-q['test_risk'])<1e-12,"test risk from equal-weight chunks")
    chapter_totals=[math.fsum(sums[:174])+sums[-2],math.fsum(sums[174:368])+sums[-1]]
    return dict(chunk_counts=counts,tail_targets=tails,groups=len(groups),chunks=len(means),targets=sum(weights),
                nll=nll,nll_minus_historical=nll-reference["nll"],nll_from_rounded_means=math.fsum(sums)/23638,
                nll_from_rounded_means_minus_batch_nll=math.fsum(sums)/23638-nll,
                mean_based_group_total_max_discrepancy=max(delta),equal_chunk_risk=q['test_risk'],
                risk_minus_historical=q['test_risk']-reference['risk'],
                chapter_nll_from_rounded_means=[x/n for x,n in zip(chapter_totals,lens)])

def evaluate(raw):
    ref=pinned("reference442.json",REFERENCE)
    manifest=pinned("source442.json",SOURCE)
    require(sha((HERE/"run442.py").read_bytes())==SCRIPT,"launcher pin")
    line=raw.strip()
    require(len(line)+1<=16000,"stdout cap")
    data=json.loads(zlib.decompress(base64.b64decode(line,validate=True)))
    require(data["script"]==SCRIPT and data["schema"]=="P442-v1","script identity")
    env={k:data[k] for k in ("python","torch","numpy","threads","cpu","wall_ns","training_wall_ns","seconds") if k in data}
    if "error" in data:
        return dict(completed=False,stage=data["stage"],error=data["error"],sites=data.get("sites",[]),
                    environment=env,receipt_content=sha(line))
    require(data["stage"]=="complete" and data["removed"] and data["threads"]==2 and data["deterministic"],"configuration")
    require(data["wall_ns"]>=data["training_wall_ns"]>0 and data["seconds"]>0,"timing")
    pins={r["name"]:[r["bytes"],r["sha256"]] for r in manifest}
    require(data["source_count"]==len(pins)==9 and data["source_bytes"]==sum(v[0] for v in pins.values())==55046,"nine files")
    require(data["pins"]==sha(json.dumps(pins,sort_keys=True,separators=(",",":")).encode()),"science inputs")
    require(data["book"]=="01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e" and
            data["chapters"]=="039a974836abd2f6387d2208bde6730da3bd369993665e9d21c6262bbe91f6af","fixed edition")
    h=ref["historical"]
    require(data["protocol"]=="070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85" and
            data["configuration"]==h["config"] and data["arm"]=="default_mean" and data["seed"]==2931,"arm")
    require(data['steps']==400 and data['parameters']==25088 and data['declared_updates']==204800,"budget")
    observed=data["windows"]
    hist=observed['exposure']
    require(observed["n"]==3200 and sum(hist)==104061 and sum(i*x for i,x in enumerate(hist))==204800,"window counts")
    comparison={k:observed[k]==v for k,v in ref['expected_windows'].items()}
    require(observed["same_stream"]==(comparison["starts"] and comparison["locations"]),"window identity indicator")
    val=data["validation"]
    require(len(val)==5 and [row[:3] for row in val]==[[i,26149,410] for i in range(0,401,100)],"validation schedule")
    require(finite_positive([row[3] for row in val]),"finite validation")
    require(data["selected"]==min(val,key=lambda row:row[3])[0],"first validation minimum")
    require(len(data["validation_metrics"])==4,"reported validation points")
    stats=[]
    for (step,_,_,actual),(i,old) in zip(val,h['validation']):
        require(step==i,"baseline schedule")
        stats.append(dict(step=step,nll=actual,minus_historical=actual-old))
    for s,entry,base in zip(stats[1:],data['validation_metrics'],h['train']):
        require(s["step"]==entry[0]==base[0] and finite_positive(entry[1:]),"training trace")
        s.update(last_batch_objective=entry[1],objective_difference=entry[1]-base[1],
                 pre_clip_norm=entry[2],norm_difference=entry[2]-base[2])
    out=compare_test(data,h,ref["chapter_bytes"])
    return dict(completed=True,receipt_content=sha(line),encoded_bytes=len(line),environment=env,registered_sources=9,
                steps=data["steps"],arm=data['arm'],seed=data['seed'],selected=data["selected"],
                original_selected=h["selection"],selected_parameter_bytes_changed=data["initial"]!=data["final"],
                selected_parameter_groups_changed=data["changed"],first_update_gradients=data["finite_gradient"],
                matches_serialized_checkpoint=data['checkpoint']==h['checkpoint'],sampling_engine=data['engine'],
                window_records_equal_to_p435_and_p438=comparison,historical_hcsn_window_observation_available=False,
                visits=sum(i*x for i,x in enumerate(hist)),distinct_targets=sum(hist[1:]),distinct_windows=observed["distinct"],
                validation=stats,test=out)

if __name__=="__main__":
    file=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"control442.b64"
    print(json.dumps(evaluate(file.read_bytes()),indent=2,sort_keys=True,allow_nan=False))
