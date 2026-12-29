"""Participant-side public activity data statistics, one partition per invocation."""
import os,json,sys,hashlib
from pathlib import Path
import numpy as np
import merge306 as m

def save(dest,b):
    with Path(dest).open('xb')as fh:
        fh.write(b);fh.flush();os.fsync(fh.fileno())
def run(signal,phase,who):
    m.need(who in (2,3,4),'surviving subject')
    with np.load(signal,allow_pickle=False)as raw:
        g=raw['g']
        x=raw['x'].astype('<f4')
        y=raw['y'].astype('<i8')
    m.need(m.h(x.tobytes())=='c7b2b5ee10ec0214de772a67273d55a1c23aa98d797b02f16c3c1a651ea5e8db','public windows')
    ids=g==who
    m.need(ids.sum()==1140 and np.array_equal(y[ids],np.repeat(np.arange(19),60)),'subject')
    if phase=='first':
        out=m.raw_packet(x[ids])
        name='r%d.bin'%who
        seed=None
    else:
        m.need(phase=='second','phase')
        norm=Path('header.bin').read_bytes()
        seed=m.h(norm)
        m.need(seed=='4725d2798d83a485edd5fbf7eddc8c67ec1503ab7de9f5423877c55fae05b4bb','header identity')
        out=m.feature_packet(m.design(m.normalize(x[ids],norm),'F'),y[ids])
        name='p%d.bin'%who
    save(name,out)
    return dict(subject=who,phase=phase,bytes=len(out),sha=m.h(out),header=seed)
if __name__=='__main__':print(json.dumps(run(sys.argv[1],sys.argv[2],int(sys.argv[3])),sort_keys=True))
