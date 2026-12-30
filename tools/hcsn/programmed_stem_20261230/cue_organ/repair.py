"""Post-hoc digital output patch, with unchanged HIA classifier, source and reference results."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from random import Random
from struct import pack

from check import HERE,ENGINE,require,noisy_strokes,one,source,product
from emit import render,COLUMNS,START
from read import Reader,receive
from stability import sparse

import numpy as np
from PIL import Image


# Evaluated on the observed failure of glyph 1. The only patch is a descending stroke.
CHOICES=(
    [[20,77],[42,94],[57,100],[57,80],[55,60],[53,40],[50,20],[47,0]],
    [[38,88],[50,100],[50,83],[50,66],[50,50],[50,33],[50,17],[50,0]],
    [[52,100],[51,86],[50,72],[48,58],[46,43],[44,29],[43,14],[42,0]],
    [[63,100],[59,86],[54,72],[49,58],[44,43],[39,29],[34,14],[29,0]],
    [[37,93],[52,100],[51,80],[50,60],[48,40],[46,20],[44,0],[65,0]],
    [[50,0],[50,17],[50,33],[50,50],[50,66],[50,83],[50,100],[38,88]],
    [[55,100],[55,86],[55,72],[55,58],[55,43],[55,29],[55,14],[55,0]],
    [[45,100],[46,86],[47,72],[48,58],[49,43],[50,29],[51,14],[52,0]],
)
SELECTED=3


def patched(key,digits):
    tracks=render(key,digits)
    result=bytearray(tracks[0].body)
    for i,d in enumerate(digits):
        if d!=1:
            continue
        result[i*40:i*40+40]=b''.join(pack('<HHB',START[i]+60*j,COLUMNS[i]+x,y)
                                      for j,(x,y) in enumerate(CHOICES[SELECTED]))
    return (tracks[0]._replace(body=bytes(result)),)+tracks[1:]


class ContinuousReader(Reader):
    def decode(self,name,blob):
        verdict=super().decode(name,blob)
        if name=='face':
            with Image.open(BytesIO(blob),formats=['PNG']) as image:
                pixels=np.asarray(image)
                for x in (28,76,140,188):
                    strips=[pixels[y-1:y+2,x-10:x+11] for y in (8,46,84)]
                    strips.extend(pixels[y-10:y+11,u-1:u+2] for y in (27,65) for u in (x-20,x+20))
                    for strip in strips:
                        if np.any((strip>120)!=(strip[1,1]>120)):
                            raise ValueError('broken segment')
        return verdict


def candidates(model):
    trials=[]
    for i,shape in enumerate(CHOICES):
        a=np.array(shape)
        error=np.random.default_rng(991).integers(-3,4,size=(64,8,2))
        q=np.concatenate((a[None],np.clip(a+error,0,100)),axis=0)
        data,_,_=model.predict_xy(q/50.-1)
        z=data.class_scores
        gap=z[:,1]-np.delete(z,1,axis=1).max(axis=1)
        trials.append(dict(index=i,clean_gap=int(gap[0]),min_gap=int(gap.min()),
                           noisy_correct=int((gap[1:]>0).sum())))
    require(max(trials,key=lambda row:row['min_gap'])['index']==SELECTED)
    return trials


def run():
    baseline=(HERE/'RESULTS.json').read_bytes()
    study=(HERE/'STABILITY.json').read_bytes()
    meta=json.loads(study)
    require(meta['baseline_sha256']==sha256(baseline).hexdigest())
    require(meta['script_sha256']==sha256((HERE/'stability.py').read_bytes()).hexdigest())
    for n,pin in json.loads(baseline)['source_sha256'].items():
        require(sha256((HERE/n).read_bytes()).hexdigest()==pin)
    values,info=source()
    require(info==json.loads(baseline)['source'])
    reader=ContinuousReader(ENGINE/'weights/paired.npz')
    calibration=candidates(reader.head)
    rng=Random(72552)
    cases=[]
    clean=Counter()
    for digits in product(values,repeat=4):
        k=rng.getrandbits(128).to_bytes(16,'big')
        if digits[0]*10+digits[1]>=24 or digits[2]>=6:
            continue
        cases.append((k,digits))
        clean[receive(patched(k,digits),reader,k,digits,set())]+=1
    first=Random(7702).sample(cases,48)
    rest=[c for c in cases if c not in first]
    second=Random(14211).sample(rest,96)
    third=Random(8873).sample([c for c in rest if c not in second],96)
    answer={}
    for label,group,seed in [('observed',first,12452),('additional',second,17143),('remaining_sample',third,34812)]:
        jitter=Counter()
        sparse_icon=Counter()
        rng=Random(seed)
        for key,digits in group:
            media=patched(key,digits)
            noisy=one(media,'ink',lambda b:noisy_strokes(b,rng))
            jitter[receive(noisy,reader,key,digits,set())]+=1
            sparse_icon[receive(one(media,'face',sparse),reader,key,digits,set())]+=1
        answer[label]=dict(n=len(group),jitter=jitter,sparse_icon=sparse_icon)
    return dict(schema='hepta.cue_organ.patch.v1',authority='DENY_ALL',device_runs=0,post_hoc=True,
                stability_sha256=sha256(study).hexdigest(),script_sha256=sha256((HERE/'repair.py').read_bytes()).hexdigest(),
                calibration=calibration,selected=SELECTED,clean=clean,panels=answer)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
