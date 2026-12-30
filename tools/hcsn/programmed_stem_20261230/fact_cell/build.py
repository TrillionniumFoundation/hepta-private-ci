"""Offline compiler only. No external language or knowledge model."""
import sys,json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cell import feature,normalize,Cell,PINS,need
from fixture import ENTITIES,FACTS


def build():
    vocab=sorted({normalize(name) for entity in ENTITIES for name in entity[1:]})
    binding=np.zeros((len(vocab),len(ENTITIES)),int)
    for i,entity in enumerate(ENTITIES):
        for alias in entity[1:]:
            binding[vocab.index(normalize(alias)),i]=1
    keys=np.stack([feature(name) for name in vocab])
    rows=np.zeros((3,len(ENTITIES),len(ENTITIES)),int)
    for r,i,j in FACTS:
        rows[r,i,j]=1
    return dict(schema='fact-cell.v1',pins=PINS,labels=[s[:3] for s in ENTITIES],
       aliases=vocab,binding=binding.tolist(),keys=keys.tolist(),facts=rows.tolist())


if __name__=='__main__':
    dest=Path(sys.argv[1])
    with dest.open('x') as f:
        f.write(json.dumps(build(),sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n')
    obj=Cell.load(dest)
    err=obj.keys[:,None,:]-obj.keys[None,:,:]
    d=np.sum(err*err,axis=2)
    np.fill_diagonal(d,np.iinfo(np.int64).max)
    need(d.min()>0,'collision')
    print(len(obj.names),len(obj.aliases),int(d.min()),dest.stat().st_size)
