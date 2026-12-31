"""Independent integer and original wave check of the sealed veto outputs."""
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

from pacoustic_score import verify as prior_verify
HERE=Path(__file__).resolve().parent
ARMS=['initial','free','protected','guarded','joint','calibration','euclidean','metric','intersection','guard']

def verify(row,record,arms):
    w,model=arms
    earlier,new=record
    before=prior_verify(row,earlier,w)
    a,b,read=new
    need((a,b)==(row['id'],row['pcm']),'input identity')
    x=row['z'].copy()
    x[16:22]=[x[16+j]-x[1+j%3] for j in range(6)]
    x[22]-=x[15]
    p=before['raw']
    ok=before['initial']>=0
    expected={}
    for key,(q,t) in model['models'].items():
        need(len(q)==32 and len(t)==10 and all(type(z)==int and 1<=z<=2**37 for z in t)
             and all(type(z)==int and abs(z)<=65536 for z in q),'field')
        score=sum(u*v for u,v in zip(q,x,strict=True))
        keep=(key=='metric' or ok) and score>=t[max(0,p)]
        expected[key]=p if keep else -1
    expected['intersection']=expected['metric'] if ok else -1
    need(read==expected and all(type(v)==int for v in read.values()),'prediction')
    need(ok or all(read[k]<0 for k in ('calibration','guard','intersection','euclidean')),'release')
    return {**before,**read}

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


def score(path,audio,cache,pin,old,run):
    proof=json.loads((HERE/'pacap_seal.json').read_bytes())
    need(proof['cache']==d.file_sha(pin) and proof['fit']==d.file_sha(HERE/'pacap.py') and
         proof['trial']==d.file_sha(HERE/'pacoustic_trial.json') and proof['vm']['calls']==4090,'binding')
    earlier=json.loads((HERE/'pacoustic_trial.json').read_bytes())
    prior=d.checked(old/'model.json',earlier['model'])
    model=d.checked(run/'field.json',proof['model'])
    saved=d.checked(run/'out.json',proof['predictions'])
    base=d.checked(old/'predictions.json',earlier['predictions'])
    need(set(saved)==set(base)=={'valid','audio','flite'} and
         model['initial']==prior['arms']['initial'][0],'identity')
    q=np.array(model['models']['guard'][0],dtype='i8')
    u=np.array(model['initial'],dtype='i8')
    spent=int(2*np.sum((q-u)**2))
    chosen=next(z for z in model['proof']['subsets'] if z['mask']==model['proof']['best'])
    need(0<spent==chosen['spent2']<=4096**2 and model['models']['metric'][0]==q.tolist(),'stored budget')
    pred={k:list(zip(base[k],saved[k],strict=True)) for k in base}
    arms=prior['arms'],model
    cache_rows=d.load(cache,pin)
    buckets,truth=d.split(path,cache_rows['valid'],stage='score')
    selected=[cache_rows['valid'][i] for i in truth]
    need(len(selected)==1777 and len(pred['audio'])==120 and len(pred['flite'])==148,'counts')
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
    report=scores['valid']['arms']
    core=report['guard']
    superior={k:core['utility10']>report[k]['utility10'] for k in ['initial','joint','calibration','euclidean']}
    keep=[4*i>=3*j for i,j in zip(core['correct_by_digit'],report['initial']['correct_by_digit'],strict=True)]
    return dict(model=model,evidence=proof,panels=scores,superior=superior,
                retain=keep,passed=all(superior.values()) and all(keep),
                raw_expansion={k:sum(z[k]>=0 and z['initial']<0 for _,z in valid) for k in ARMS})

if __name__=='__main__':
    print(d.encode(score(*map(Path,sys.argv[1:]))).decode(),end='')
