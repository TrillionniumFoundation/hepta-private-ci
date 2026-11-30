import hashlib
import json
from pathlib import Path
import sys
import numpy as np

OUT=Path(__file__).resolve().parent
names=['Standing','Running','Walking','Badminton']
def parse(path):
    rows=path.read_text().split('@data')[-1].strip().splitlines()
    return (np.array([np.diff(np.fromstring(row.split(':')[0],sep=',')) for row in rows]),
            np.array([names.index(row.split(':')[-1]) for row in rows]))
if __name__=='__main__':
    train,test=map(Path,sys.argv[1:])
    raw,y=parse(train);rtest,yt=parse(test)
    dev=np.arange(len(raw))%5==4
    center=np.median(raw[~dev])
    width=2*np.std(raw[~dev])
    def encode(x):return np.where(x>center+width,1,np.where(x<center-width,2,0)).astype('int32')
    np.savez_compressed(OUT/'classification.npz',xtrain=encode(raw[~dev]),ytrain=y[~dev],
                        xdev=encode(raw[dev]),ydev=y[dev],xtest=encode(rtest),ytest=yt)
    print(json.dumps(dict(class_names=names,center=float(center),width=float(width),digests={
        p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (train,test,OUT/'classification.npz')}),indent=2))
