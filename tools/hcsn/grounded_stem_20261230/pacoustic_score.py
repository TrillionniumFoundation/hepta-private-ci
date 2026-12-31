"""Compare identical old-panel denominators after sealing. No HIA imports or fitting."""
from pathlib import Path
import io
import json
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pacoustic_data as d
from pacoustic_data import need
import duet_source as ds
import numpy as np
from scipy.signal import resample_poly
from scipy.io import wavfile

ARMS = ["initial","static","no_votes","no_bank","joint","free","protected","guarded"]


def verify(row,record,arms):
    a,b,read = record
    need((a,b)==(row["id"],row["pcm"]),"cache binding")
    x = row["z"].copy()
    for j in range(6):
        x[16+j] -= x[1+j%3]
    x[22] -= x[15]
    p,_,vote,_,gap = row["old"]
    expected = dict(raw=p,legacy=p if vote and gap>=150 else -1,
                    openmic=p if row["q"][0]<=d.CUT[0] else -1)
    for name,(w,t) in arms.items():
        s = sum(a*b for a,b in zip(w,x,strict=True))
        expected[name] = p if s>=t else -1
    need(read==expected and all(type(t) is int and t in (-1,p) for t in read.values()),"veto")
    return read


def metrics(rows):
    result = {}
    for h in ["raw","legacy","openmic",*ARMS]:
        digits = [0]*10
        bad = wrong = rejected = other = 0
        for target,decision in rows:
            p = decision[h]
            if target<0:
                other += 1
                bad += int(p>=0)
            elif p==target:
                digits[p] += 1
            elif p<0:
                rejected += 1
            else:
                wrong += 1
        result[h] = dict(correct=sum(digits),wrong_digit=wrong,missed=rejected,
                         other_as_digit=bad,correct_by_digit=digits)
    need(len(rows)>0,"empty panel")
    c0 = result["raw"]["correct"]
    u0 = result["raw"]["other_as_digit"]
    for key,z in result.items():
        c,u = z["correct"],z["other_as_digit"]
        if key!="raw":
            z["relative"] = bool(c0 and u0 and 2*c>=c0 and c*u0>u*c0 and min(z["correct_by_digit"])>0)
        z["utility10"] = (c-10*(u+z["wrong_digit"]))/len(rows)
    return dict(n=len(rows),ordinary_other=other,digits=len(rows)-other,arms=result)


def score(path,audio,cache,pin,out,receipt):
    proof = json.loads(receipt.read_bytes())
    need(proof["version"]==1 and proof["cache"]==d.file_sha(pin),"run binding")
    model = d.checked(out/"model.json",proof["model"])
    pred = d.checked(out/"predictions.json",proof["predictions"])
    arms = model["arms"]
    need(set(ARMS)==set(arms) and all(len(w)==32 and type(t) is int and 1<=t<=2**37 and
            all(type(x) is int and abs(x)<=65536 for x in w) for w,t in arms.values()),
         "field contract")
    need(arms["guarded"][0]==arms["protected"][0] and
         all(t==1 for name,(_,t) in arms.items() if name!="guarded"),"threshold")
    cache_rows = d.load(cache,pin)
    buckets,truth = d.split(path,cache_rows["valid"],stage="score")
    selected = [cache_rows["valid"][i] for i in truth]
    need(proof["counts"]==dict(valid=len(truth),audio=120,flite=148) and
         proof["vm"]["calls"]==len(truth)+268,"denominators")
    original = d.valid(path).read(columns=["audio"],use_threads=False).column(0).take(list(truth))
    for row,audio_record in zip(selected,original.to_pylist(),strict=True):
        raw = d.decode(audio_record["bytes"])
        need((d.sha(raw),d.sha(d.pcm(d.down(raw))))==(row["id"],row["pcm"]),"validation PCM")
    valid = [(y,verify(row,record,arms)) for y,row,record in
             zip(truth.values(),selected,pred["valid"],strict=True)]
    reference = []
    for oid,name,n in ds.catalog(audio):
        raw = ds.verify((audio/(oid+".wav")).read_bytes(),oid,n)
        rate,x = wavfile.read(io.BytesIO(raw))
        need(rate==48000 and x.ndim==1 and x.dtype==np.int16,"format")
        s = d.sha(d.pcm(resample_poly(x.astype("f8"),1,6)))
        reference.append((s,d.sha(raw),int(re.fullmatch(ds.RULE,name)[2])))
    reference.sort()
    audio_rows = []
    for (s,a,y),row,record in zip(reference[::5],cache_rows["audio"],pred["audio"],strict=True):
        need((s,a)==(row["pcm"],row["id"]),"held digit")
        audio_rows.append((y,verify(row,record,arms)))
    fresh,aliases = [],[]
    panel = d.panel
    fixtures = [(v,w) for v in panel.VOICES for w in panel.WORDS]
    for (v,w),row,record in zip(fixtures,cache_rows["flite"],pred["flite"],strict=True):
        raw = panel.synth(v,w)
        need((d.sha(raw),d.sha(d.pcm(d.down(raw))))==(row["id"],row["pcm"]),"fixture")
        truth_digit = panel.DIGITS.index(w) if w in panel.DIGITS else -1
        (aliases if w in panel.ALIAS else fresh).append((truth_digit,verify(row,record,arms)))
    scores = dict(valid=metrics(valid),audio=metrics(audio_rows),
                  synthetic=metrics(fresh),homophone=metrics(aliases),
                  pooled=metrics(valid+audio_rows+fresh+aliases))
    main = scores["valid"]["arms"]["guarded"]
    benchmark = scores["valid"]["arms"]["joint"]
    return dict(schema="pacoustic.v1",evidence=proof,model=model,panels=scores,
                primary_relative=main["relative"],
                primary_beats_same_support=main["utility10"]>benchmark["utility10"])


if __name__=="__main__":
    print(d.encode(score(*map(Path,sys.argv[1:]))).decode(),end="")
