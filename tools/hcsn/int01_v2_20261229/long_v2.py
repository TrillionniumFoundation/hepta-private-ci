"""Observe sub-Q24 bits being consumed by subsequent updates on the same 0.1B stream."""
from pathlib import Path
from unittest.mock import patch
import argparse
import json

from v2_job import job,sha,need,once,apply_in_temp,selection,global_bindings
from long_job import long_peer,plan_for,ROLLUP

TAIL="""
    import struct,zlib
    data=row['diagnostics']['observed']
    trace=data.pop('trace_frames')
    ensure(len(trace)==64 and data['trace_reopens']==64,'all V2 observations')
    data['trace_sha256']=index_id(trace)
    data['trace_config']=[trace[i]['config'] for i in (0,1,32,33)]
    data['normalization']=trace[0]['normalization']
    packed=bytearray()
    for x in trace:
        packed.extend(struct.pack('>QQQ8q',x['monotonic_micros'],x['tau_micros'],x['dt_micros'] or 0,
                                  *x['drive_q24']))
        for v in x['trace_q61']:
            packed.extend(int(v).to_bytes(16,'big',signed=True))
        packed.extend(struct.pack('>8q',*x['projection_q24']))
        packed.extend(bytes.fromhex(x['checkpoint']))
    data['trace_b64z']=base64.b64encode(zlib.compress(packed,9)).decode()
    data['witness_root']=index_id(data.pop('journal_witness'))
    data['event_root']=index_id(data.pop('events'))
"""


def long_selection(repo,old,later):
    base,provided,meta,delta=selection(repo,old,later)
    prev=apply_in_temp(old,base,meta,delta)[job.LIVE]
    rs=prev
    for old_key,new in [('Each generation consumes two','Each generation consumes sixteen'),
                        ('self.receipts.len(),4','self.receipts.len(),32'),('last["calls"],4','last["calls"],32'),
                        ('last["commits"],4','last["commits"],32'),('plan.inputs.len(),4','plan.inputs.len(),32'),
                        ('for step in 0..2','for step in 0..16'),('plan.inputs[2*g+step]','plan.inputs[16*g+step]'),
                        ('(28,28)','(224,224)'),('(8,8,4)','(64,64,4)')]:
        rs=once(rs,old_key,new)
    body=once(delta.decode(),job.diff(job.LIVE,'',prev),job.diff(job.LIVE,'',rs)).encode()
    meta['files'][job.LIVE]=dict(main=None,tree=job.blob_id(rs.encode()),sha256=sha(rs.encode()))
    final={**base,**{k:v['tree'] for k,v in meta['files'].items()}}
    meta.update(index_sha256=job.index_id(final),patch_sha256=sha(body))
    need(apply_in_temp(old,base,meta,body)[job.LIVE]==rs,'long source')
    return base,provided,meta,body


def assemble(repo,old,later,assets,direct=False):
    source=long_selection(repo,old,later)
    peer,ids=long_peer(repo,assets,'0.1B')
    global_bindings(peer)
    inputs=plan_for(repo,'0.1B',peer,ids)
    with patch.object(job,'selection',return_value=source),patch.object(job,'peer',return_value=(peer,ids)),\
         patch.object(job,'input_plan',return_value=inputs):
        tree,worker,plan,raw=job.package(repo,later,assets,'0.1B',direct)
    src=raw.decode()
    for old_key,new in [('==334 and names.count(CASE)','==347 and names.count(CASE)'),
                        ('333 filtered out','346 filtered out'),
                        ("filtered==333,'one test'","filtered==346,'one test'"),
                        ('125 if exact else 85','260 if exact else 85'),
                        ("==4,'frame accounting')","==32,'frame accounting')"+ROLLUP),
                        ("    print('RESULT',json.dumps(row",TAIL+"    print('RESULT',json.dumps(row")]:
        src=once(src,old_key,new)
    compile(src,'long-temporal-test','exec')
    return tree,worker,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','old','later','assets','output'):
        p.add_argument(key,type=Path)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,peer,plan,raw=assemble(a.repo,a.old,a.later,a.assets,a.direct)
    with a.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha(raw),tree['index_sha256'],sha(peer),sha(plan))
