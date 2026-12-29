"""Native HIA cross-check on new and exposed cohorts. No target or identity data."""
import argparse
import json
from pathlib import Path
import numpy as np
from tools.hcsn.early_probe_20261228.probe import Probe,BATCH
if __package__:
    from . import motion2 as m
    from .replay2 import check_freeze,signals,PIN,digest,feature_matrix,physical,require
else:
    import motion2 as m
    from replay2 import check_freeze,signals,PIN,digest,feature_matrix,physical,require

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


def run(args):
    check_freeze(args.patch)
    record = args.record.read_bytes()
    doc = json.loads(record)
    require(doc['protocol']==PIN,'prediction source')
    probe = Probe()
    require(probe.info['artifact_sha256']==STAMP,'native artifact')
    result = dict(artifact=probe.info,protocol=PIN,predictions=digest(record),cohorts={})
    for split,folder in [('train',args.new),('test',args.old)]:
        x = signals(folder,split)
        root = doc['cohorts'][split]
        proof = {}
        for key in m.VARIANTS:
            v = feature_matrix(m,x,key)
            target = root['field'][key]
            require(m.digest(v)==target['codes'],'codes')
            d,t = m.ideal(v,key)
            integers = native(probe,d,t)
            require(m.digest(integers/m.Q)==root['scores'][key]['scores'] and
                    m.digest(m.choose(integers).astype('u1'))==root['predictions'][key],'decision')
            proof[key] = m.digest(integers)
            if key!='both':
                continue
            for size in m.DIMS:
                _,rows,_ = m.edit(args.patch,size)
                drive,time = physical(m,v,rows)
                saved = target['physical'][size]
                require(m.digest(drive)==saved['drive'] and m.digest(time)==saved['time'],'affine')
                q,c = m.snap(drive,time)
                require(np.array_equal(d,q) and np.array_equal(t,c),'common grid')
                raw = native(probe,drive,time)
                require(m.digest(raw/m.Q)==root['scores'][size+'_integer']['scores'],'native raw')
                proof[size+'_raw'] = m.digest(raw)
        result['cohorts'][split] = proof
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['new','old','patch','record']:
        p.add_argument(name,type=Path)
    args = p.parse_args()
    print(json.dumps(run(args),allow_nan=False,sort_keys=True,indent=2))
