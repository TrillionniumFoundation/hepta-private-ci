"""Paired SNIPS replay with isolated HIA source and native execution."""
from pathlib import Path
import argparse
from hashlib import sha1,sha256
import json
import numpy as np
import cell_workbench as c

INPUT='2ab04b8803900b6d9f8a92fd3ebb8a5803d2a78d'
LABEL='b86c4e060ff09fc8a44441a7895194bef577b415'
FROZEN='a8626a142780ed9d50884063c299de38907eb46eca988b53c77b53cce79755b1'


def lines(path,expected):
    data=path.read_bytes()
    c.tc.check(sha1(b'blob %d\0'%len(data)+data).hexdigest()==expected,'corpus')
    return data.decode().splitlines()


def count(x):
    return int(np.count_nonzero(x))


def main(root,folder,seal,compare):
    p=c.load(root)
    text=lines(folder/'seq.in',INPUT)
    coefficients,last,priority,raw=c.encode(text,root,p)
    truth=np.rint(raw*32).astype('i8')
    results=dict(source=sha256(Path(c.__file__).read_bytes()).hexdigest(),pins=c.PINS,
                 same_corpus=True,ordered_pairs=len(raw),symbols=truth.size,arms={})
    labels={}
    for engine in ([c.h.CarryNative(),c.h.CarryAssembly()] if compare else [c.h.CarryAssembly()]):
        native=engine.backend==c.h.CarryNative.backend
        y=c.execute(engine,coefficients,last,p)
        words=c.decode(y,p)
        ids=c.route(engine,words,priority,root)
        digest=sha256(ids.tobytes()).hexdigest()
        c.tc.check(digest==FROZEN and not count(words!=truth),'replay mismatch')
        labels[engine.backend]=ids.tolist()
        results['arms'][engine.backend]=dict(changed_symbols=count(words!=truth),predictions=digest,
                                            calls=engine.calls,terminal=sha256(y.tobytes()).hexdigest())
        if native or not compare:
            other=c.execute(engine,coefficients,last,p,True)
            moved=c.decode(other,p)
            shifted=c.route(engine,moved,priority,root)
            labels['misbound']=shifted.tolist()
            results['arms']['misbound']=dict(first_pair_symbols_changed=count(moved[:,:2]!=truth[:,:2]),
                 second_pair_symbols_changed=count(moved[:,2:]!=truth[:,2:]),
                 first_from_neighbor=count((moved[:,:2]==np.roll(truth[:,:2],-1,axis=0)).all((1,2))),
                 second_unchanged=count((moved[:,2:]==truth[:,2:]).all((1,2))),
                 first_class_changed=count(shifted[:,0]!=ids[:,0]),
                 second_class_changed=count(shifted[:,1]!=ids[:,1]),
                 calls=engine.calls-results['arms'][engine.backend]['calls'])
        print(engine.backend,engine.calls,flush=True)
    with seal.open('x') as f:
        json.dump(labels,f,separators=(',',':'))
        f.write('\n')
    results['seal']=sha256(seal.read_bytes()).hexdigest()
    answers=np.array([c.tc.NAMES.index(x) for x in lines(folder/'label',LABEL)]).reshape(-1,2)
    for key,seq in json.loads(seal.read_text()).items():
        good=(answers==seq)
        results['arms'][key].update(both=count(good.all(1)),individual=count(good),
                                    first=count(good[:,0]),second=count(good[:,1]))
    controls={}
    for i in range(9):
        a=c.calibrate(c.h.CarryAssembly(),i,None)
        if compare:
            b=c.calibrate(c.h.CarryNative(),i,None)
            c.tc.check(a['results']==b['results'] and a['hia_calls']==b['hia_calls'],'controller')
        controls[str(i)]=a['results']
    results.update(controls=controls,comparison=compare,authorized=False,device_actions=0)
    return results


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('source',type=Path)
    ap.add_argument('seal',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--native',action='store_true')
    a=ap.parse_args()
    c.tc.check(not a.out.exists() and not a.seal.exists(),'choose fresh outputs')
    report=main(a.root,a.source,a.seal,a.native)
    with a.out.open('x') as f:
        json.dump(report,f,indent=2)
        f.write('\n')
    print(report['arms'])
