"""Reconstruct a finite three-sensor replay child from the frozen direct keys."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np

if __package__:
    from .problem import Problem,WIDE13,load,require,singles,REVISION
else:
    from problem import Problem,WIDE13,load,require,singles,REVISION


def build(archive):
    full,ids,trace = load(Path(archive))
    heads = {}
    description = {}
    for name in ('pen','optical','voice'):
        record = trace['guarded'][name]
        p = Problem(full[name],ids[name],record)
        appended = list(WIDE13) if name=='optical' else record['add']
        path = p.paths(p.base,singles(appended),own=name!='optical')
        require(not path['missing'],'incomplete')
        ordered = p.base+appended
        x = np.array(p.x[ordered],dtype='<i4')
        y = np.array(p.y[ordered],dtype='i1')
        require(np.array_equal(x,p.x[ordered]) and np.array_equal(y,p.y[ordered]),'type')
        x.flags.writeable = y.flags.writeable = False
        heads[name] = (x,y)
        description[name] = dict(order=ordered,appended=appended,rows=len(x),q24_bytes=x.nbytes,
            q24_sha256=sha256(x.tobytes()).hexdigest(),i8_sha256=sha256(y.tobytes()).hexdigest(),
            replay_rows=p.n,labels_matched=p.n)
    profile = dict(schema='hepta.rehearsal-path.profile.v1',revision=REVISION,heads=description,
              total_rows=sum(t['rows'] for t in description.values()),
              q24_bytes=sum(t['q24_bytes'] for t in description.values()),authorization='DENY_ALL')
    return heads,profile


def leader(vector,head):
    x,y = head
    q = np.asarray(vector)
    require(q.shape==(384,) and q.dtype.kind=='i' and np.all(q>=-(1<<24)) and np.all(q<=1<<24),
            'Q24 vector')
    raw = x@q.astype('<i8')
    top = np.array([raw[y==i].max() for i in range(10)])
    win = np.flatnonzero(top==top.max())
    return int(win[0]) if len(win)==1 else None


if __name__=='__main__':
    heads,profile = build(Path(sys.argv[1]))
    full,_,_ = load(Path(sys.argv[1]))
    for name,(x,y) in full.items():
        for a,label in zip(x,y,strict=True):
            require(leader(a,heads[name])==label,'independent compressed readout')
    print(json.dumps(profile,sort_keys=True))
