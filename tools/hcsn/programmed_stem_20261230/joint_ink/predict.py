"""Freeze full and shortened predictions without parsing test labels or anonymous groups."""
from pathlib import Path
import json,sys
import numpy as np
from source import HERE,collect,digest,need
from matrix import matrix,fit,controls,tables,read
from portable import pagefile
from summary import decisions


def verify():
    for row in (HERE/'FREEZE.sha256').read_text().splitlines():
        pin,name=row.split()
        need(digest((HERE/name).read_bytes())==pin)


def overlap(train,r):
    seen=set(v.tobytes() for v in train[:,626:])
    return sum(v.tobytes() in seen for v in r[:,626:])


def signature(data):
    return {k:digest(v.astype('<f8').tobytes()) for k,v in data.items()}


def predict(page,archive,target):
    verify()
    paths,g,y,dev=collect(archive,'tra')
    old=json.loads((HERE/'DEVELOP.json').read_bytes())
    train=matrix(page,paths)
    a=matrix(page,paths,1/2)
    b=matrix(page,paths,3/4)
    draft,final,audit=fit(train,y,g,[a,b])
    del a,b
    need(audit==old['weights'] and old['source']==dev and digest(train.tobytes())==old['matrix'])
    need(pagefile(page,final['guard'])==(HERE/'ink.html').read_text())
    tests,anon,blank,info=collect(archive,'tes',blind=True)
    need(not len(anon) and not len(blank))
    data={}
    report=dict(inputs=info)
    for kind,portion in [('complete',1),('prefix',2/3)]:
        samples=matrix(page,tests,portion)
        scores=controls(samples,final,train,y)
        maps=tables(samples)
        for k,v in [('guard','sensor'),('sensor','sensor'),('guard_pixel','pixel')]:
            scores[k+'_draft']=read(maps[v],draft[k])
        data.update({kind+'_'+name:z for name,z in scores.items()})
        report[kind]=dict(matrix=digest(samples.tobytes()),same_raster=overlap(train,samples))
    report['predictions']=signature(data)
    payload=json.dumps(report,indent=1,sort_keys=True)+'\n'
    with (target/'predictions.npz').open('xb') as fp:
        np.savez(fp,**data)
    with (target/'PREDICT.json').open('x') as fp:fp.write(payload)
    print(digest(payload.encode()))


if __name__=='__main__':
    predict(*map(Path,sys.argv[1:4]))
