"""Independent maze state oracle. No model, matrix multiplication or low-precision code."""
from pathlib import Path
import hashlib
import sys
import csv
import json
import numpy as np

TRAIN_THREE='ea0b770ec8aad16233e27963c9e3955bba94e43327b12bb8184c18733ef2c1e5'


def reference(root):
    file=root/'train.csv'
    with file.open('rb') as f:
        header=b''.join(f.readline() for _ in range(4))
    assert hashlib.sha256(header).hexdigest()==TRAIN_THREE
    entries=list(csv.DictReader(header.decode('utf-8').splitlines()))
    questions=[r['question'] for r in entries]
    labels=[r['answer'] for r in entries]
    table=np.asarray([list(q) for q in questions])
    n=len(questions)
    r,c=np.divmod(np.arange(900),30)
    adj=np.array([(r+1).clip(0,29)*30+c,r*30+(c-1).clip(0,29),
                  r*30+(c+1).clip(0,29),(r-1).clip(0,29)*30+c])
    # Static wall/source/goal plus three distance bits, four arrows and route bit.
    h=np.zeros((n,900,31),dtype=bool)
    h[:,:,0]=table=='#'
    h[:,:,1]=h[:,:,10]=table=='S'
    h[:,:,2]=h[:,:,3]=table=='G'
    trace=hashlib.sha256()
    stop=[0]*n
    for t in range(1,1801):
        u=h.copy()
        phase=h[:,:,3:6]
        dirs=h[:,:,6:10]
        marked=h[:,:,10]
        incoming=np.roll(phase[:,adj,:],1,axis=3)
        u[:,:,3:6]|=(~h[:,:,0]&~phase.any(2))[:,:,None]&incoming.any(axis=1)
        candidates=(phase[:,None,:,:]&incoming).any(3).transpose(0,2,1)
        u[:,:,6:10]=candidates&(np.cumsum(candidates,axis=2)==1)
        for k,near in enumerate(adj):
            u[:,:,10]|=marked[:,near]&dirs[:,near,3-k]
        trace.update(u.astype('<f4').tobytes())
        for i,same in enumerate(np.all(h==u,axis=(1,2))):
            if not stop[i] and same:
                stop[i]=t
            if stop[i]:
                assert same
        h=u
        if all(stop):
            break
    assert all(stop)
    out=table.copy()
    out[h[:,:,10]&(table==' ')]='o'
    answers=[''.join(row) for row in out]
    assert answers==labels
    return dict(train_prefix_sha=TRAIN_THREE,n=n,loops=stop,
                answer_sha=hashlib.sha256(''.join(answers).encode()).hexdigest(),
                trajectory_sha=trace.hexdigest(),steps=t,
                source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path('/tmp/loop-wsp-faa5fa4f')
    print(json.dumps(reference(root),sort_keys=True,separators=(',',':')))
