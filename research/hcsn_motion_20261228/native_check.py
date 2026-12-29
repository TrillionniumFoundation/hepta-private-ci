"""Run the existing x86-64 HIA kernel as a second implementation, with no labels."""
import argparse
import json
from pathlib import Path
import numpy as np
from tools.hcsn.early_probe_20261228.probe import Probe,BATCH
if __package__:
    from . import motion as m
    from .replay import model_seal, signals, PIN, digest
else:
    import motion as m
    from replay import model_seal, signals, PIN, digest

STAMP = 'c27b8009786cccc47aac58d318e710d5c55dabd736d506ee767dc9cbcff13a51'


def native(probe,drive,time):
    n = len(drive)
    values = np.empty((n,6),dtype='<i8')
    for start in range(0,n,BATCH):
        a = drive[start:start+BATCH]
        b = time[start:start+BATCH]
        end = start+len(a)
        g = np.empty((len(a),77,2),dtype='<f4')
        g[:,:,:] = [-.75,.75]
        h = np.full_like(g,2.5)
        g[:,:6],h[:,:6] = a,b
        v,w,r,gap = probe._native(g,h)
        values[start:end] = v[:,:6,2]
        m.require(np.all(values[start:end].min(axis=1)>v[:,6:,2].max(axis=1)),'sentinel ordering')
        m.require(np.all(w<6) and np.all(r<6),'native rank')
    m.require(np.array_equal(m.compute29(drive,time),values),'integer execution')
    return values


def run(folder,patch,record):
    model_seal(patch)
    doc = json.loads(record)
    m.require(doc['protocol']==PIN,'prediction source')
    probe = Probe()
    m.require(probe.info['artifact_sha256']==STAMP,'native artifact')
    x = signals(folder)
    result = dict(artifact=probe.info,protocol=PIN,predictions=digest(record),sizes={})
    for size in m.DIMS:
        _,child,_ = m.edit(patch,size)
        result['sizes'][size] = {}
        for key in m.VARIANTS:
            d,t = m.project(m.codes(x,key),child)
            link = doc['field'][key]['physical'][size]
            m.require(m.digest(d)==link['drive'] and m.digest(t)==link['time'],'affine output')
            v = native(probe,*m.snap(d,t))
            m.require(m.digest(v/m.Q)==link['snapped_q29'] and
                      m.digest(m.choose(v).astype('u1'))==doc['predictions'][key],'prediction equality')
            result['sizes'][size][key] = m.digest(v)
            if key=='both':
                u = native(probe,d,t)
                m.require(m.digest(u/m.Q)==doc['scores'][size+'_q29']['sha256'],'raw integer result')
                result['sizes'][size]['raw'] = m.digest(u)
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('patch',type=Path)
    p.add_argument('record',type=Path)
    args = p.parse_args()
    print(json.dumps(run(args.source,args.patch,args.record.read_bytes()),sort_keys=True,indent=2))
