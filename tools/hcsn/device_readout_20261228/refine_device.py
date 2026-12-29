"""Replay frozen CPU-selected inputs on the evaluation host."""
import argparse
import base64
import inspect
import json
from pathlib import Path
import tempfile
import zlib
import numpy as np

if __package__:
    from .device import GPU,prepare
    from .emit import SIZES,basis,dig
    from .margin import active,cases,summarize
    from . import margin,package


def measure_refined(record,cu,row):
    a=np.asarray(row['rows'],dtype='<f4')
    size=record['size']
    if a.shape!=(156,5) or dig(a)!=row['digest'] or row['size']!=size:
        raise ValueError('invalid CPU reference')
    lane=a[:,0].astype(int)
    obs=a[:,1]
    fee=a[:,2]
    if dig(cases(lane,obs,fee))!=row['inputs']:
        raise ValueError('input digest')
    params,facts=prepare(size,record,basis(SIZES[size][0]))
    with tempfile.TemporaryDirectory() as tmp:
        g=GPU(Path(tmp),cu)
        b=active(size,params,g,lane,obs,fee)
        g.lib.finish()
    values=np.column_stack([a,b['ACT'],b['VERIFY']]).astype('<f4')
    return dict(size=size,facts=facts,summary=summarize(values),
                raw=base64.b64encode(zlib.compress(values.tobytes(),9)).decode(),
                input_digest=row['inputs'],reference=row['digest'])


if __name__=='__main__' and __package__:
    p=argparse.ArgumentParser()
    for key in ('models','drive','panel','table','out'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    for row in map(json.loads,a.table.read_text().splitlines()):
        size=row['size']
        code=package.package(package.pins(a.models,a.drive,a.panel,size)).rsplit(
            'print(json.dumps(run(pins,cu)',1)[0]
        code+='\n'+inspect.getsource(margin)+'\n'+inspect.getsource(measure_refined)
        code+='\nrow='+repr(row)+'\nprint(json.dumps(measure_refined(pins,cu,row)),flush=True)\n'
        compile(code,'refined','exec')
        (a.out/('refined_'+size+'.py')).write_text(code)
