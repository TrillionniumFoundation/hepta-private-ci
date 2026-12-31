"""Pixel collisions. All differences are used only by the test generator."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fixtures import frame,LANGS
from enhance import Reader


def compress(rgb,scale):
    img=Image.fromarray(rgb).convert('L')
    if scale!=1:
        img=img.resize((round(img.width*scale),round(img.height*scale)),Image.Resampling.BILINEAR)
    return (np.asarray(img)>=128).tobytes()


def bound(observations):
    counts=Counter(observations)
    return dict(n=len(observations),distinct=len(counts),
                minimumForcedErrors=sum(v-1 for v in counts.values()),
                minimumZeroErrorRefusals=sum(v for v in counts.values() if v>1),
                largestClass=max(counts.values()))


def erase(short,full):
    changed=np.zeros(short.shape[:2],bool)
    for other in full:
        changed|=(other!=short).any(2)
    yy,xx=np.nonzero(changed)
    box=np.s_[yy.min():yy.max()+1,xx.min():xx.max()+1]
    patch=short[box]
    if not np.all(patch==patch[0,0]) or patch.size>.01*short.size:
        return None
    for other in full:
        img=other.copy()
        img[box]=patch[0,0]
        if not np.array_equal(short,img):
            raise AssertionError('partial mask')
    return round(patch.size/short.size,8)


def run():
    reader=Reader()
    hist={k:Counter() for k in ('1.0','0.68','0.35','0.20','0.125','0.10')}
    largest={k:0 for k in hist}
    unique=set()
    areas=[]
    digest=sha256()
    count=Counter()
    for j,lang in enumerate(LANGS):
        for m,mode in enumerate(('across','below')):
            for i in range(5):
                seed=707190+100*j+10*m+i
                t=('hypothesis','Mira Lake',str(267+i),'15:08')
                def view(suffix):
                    return frame((*t[:2],t[2]+suffix,t[3]),lang,seed,mode)
                x=view('')
                ys=[view(str(q)) for q in range(10)]
                assert len({y.tobytes() for y in ys})==10
                area=erase(x,ys)
                count['groups']+=1
                if area is not None:
                    areas.append(area)
                    digest.update(x.tobytes())
                    unique.add(x.tobytes())
                    pred=reader.one(x.copy())[0]
                    count['identicalGroups']+=1
                    count['asIntendedShort']+=int(pred==t)
                    count['rejected']+=int(pred is None)
                    count['other']+=int(bool(pred) and pred!=t)
                for label,summary in hist.items():
                    result=bound([compress(y,float(label)) for y in ys])
                    largest[label]=max(largest[label],result.pop('largestClass'))
                    summary.update(result)
    n=len(areas)
    assert n==len(unique)
    for key in hist:
        hist[key]['largestClass']=largest[key]
    return dict(occlusion=dict(**count,classes=n,balancedLabels=11*n,
                 minimumForcedErrors=10*n,minimumZeroErrorRefusals=11*n,
                 minFraction=min(areas) if areas else None,maxFraction=max(areas) if areas else None,
                 observed= digest.hexdigest()),binaryByScale=hist)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
