"""Thirty-two deterministic numerical probes, using the live Rust seven-partition path."""
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import sys

from wide_job import wide_peer,need,SIZES,sha,job
from long_inputs import LENGTH,inputs

HERE=Path(__file__).resolve().parent
EXCLUDED=('observed_memory_bytes','process_peak_bytes','latency_micros','forward_micros','journal_witness')
ROLLUP="""
    rows=result.pop('records')
    ensure(len(rows)==32 and result['readbacks']==result['replays']==224,'committed')
    ensure(all(r['reads']==7 for r in rows),'seven reads')
    stamps=[r['journal_witness'] for r in rows]
    ensure(len(set(stamps))==32 and result['finish']['anchor']==stamps[-1],'ordered anchors')
    result['events']=[index_id({k:v for k,v in r.items() if k not in EXCLUDED_FIELDS}) for r in rows]
    result['journal_witness']=stamps
    for name in ('forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes'):
        result[name]=[r[name] for r in rows]
""".replace('EXCLUDED_FIELDS',repr(EXCLUDED))


def long_peer(repo,assets,size):
    worker,ids=wide_peer(repo,assets,size)
    src=worker.decode()
    for old,new in [('self.commits==self.calls==4','self.commits==self.calls==32'),
                    ('self.commits>=4','self.commits>=32'),('self.commits//2','self.commits//16'),
                    ('self.commits%2','self.commits%16'),('range(64):','range(224):')]:
        src=job.once(src,old,new)
    compile(src,'long-cpu-worker','exec')
    return src.encode(),ids


def selection(repo,main):
    base,provided,meta,delta=job.selection(repo,main)
    prev=(job.HERE/'live.rs').read_text()
    rs=prev
    for old,new in [('Each generation consumes two','Each generation consumes sixteen'),
                    ('self.receipts.len(),4','self.receipts.len(),32'),('last["calls"],4','last["calls"],32'),
                    ('last["commits"],4','last["commits"],32'),('plan.inputs.len(),4','plan.inputs.len(),32'),
                    ('for step in 0..2','for step in 0..16'),('plan.inputs[2*g+step]','plan.inputs[16*g+step]'),
                    ('(28,28)','(224,224)')]:
        rs=job.once(rs,old,new)
    body=job.once(delta.decode(),job.diff(job.LIVE,'',prev),job.diff(job.LIVE,'',rs)).encode()
    meta['files'][job.LIVE]=dict(main=None,tree=job.blob_id(rs.encode()),sha256=sha(rs.encode()))
    final={**base,**{k:v['tree'] for k,v in meta['files'].items()}}
    meta.update(index_sha256=job.index_id(final),patch_sha256=sha(body))
    return base,provided,meta,body


def plan_for(repo,size,worker,ids):
    plan=json.loads(job.input_plan(repo,size,worker,ids))
    plan['inputs']=inputs()
    plan['encoder']=sha((HERE/'long_inputs.py').read_bytes())
    return job.canonical(plan)


def long_package(repo,main,assets,size,direct=False):
    need(LENGTH==32,'schedule')
    source=selection(repo,main)
    worker,ids=long_peer(repo,assets,size)
    p=plan_for(repo,size,worker,ids)
    with patch.object(job,'peer',return_value=(worker,ids)),patch.object(job,'selection',return_value=source),\
         patch.object(job,'input_plan',return_value=p):
        tree,peer,plan,raw=job.package(repo,main,assets,size,direct)
    src=job.once(raw.decode(),'125 if exact else 85','380 if exact else 85')
    src=job.once(src,"==4,'frame accounting')","==32,'frame accounting')"+ROLLUP)
    compile(src,'long-host','exec')
    return tree,peer,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','main','assets','output'):
        p.add_argument(k,type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,worker,plan,raw=long_package(a.repo,a.main,a.assets,a.size,a.direct)
    with a.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha(raw),sha(worker),sha(plan),tree['index_sha256'])
