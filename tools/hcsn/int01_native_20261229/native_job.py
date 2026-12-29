"""Build a private one-scale trial script. Never publish the generated script or the shared object."""
from pathlib import Path
import argparse
import base64
import json
import lzma
import os
import sys
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_native_20261229'
sys.path.insert(0,str(HERE.parent/'int01_v2_20261229'))
from v2_job import job,selection,apply_in_temp,apply_delta,global_bindings,sha,need,once,wide_peer
from long_job import long_peer,plan_for,ROLLUP
from long_v2 import TAIL
from service import EXPORT,LIBRARY

KERNEL='hepta-neuron/src/temporal_trace_v2.rs'
STEPS={'0.1B':16,'0.5B':3,'1B':3}
ASSEMBLY='1acda74dd81ec037728239bd0c1b429a43cc6b77773e247c3c82b7990dbbca70'


def dispatch(source):
    # All inserted statements are guarded test-only. The original integrator runs second.
    start='        let trace_q61 = match previous {'
    code=once(source,start,"""        #[cfg(test)]
        let native = previous.and_then(|prior| native_probe::evaluate(
            &prior.trace_q61,
            &input.drive_q24,
            self.time_constant_micros,
            input.monotonic_micros - prior.monotonic_micros,
        ));
"""+start)
    point='        let mut binding = input.ndu_digest.as_array().to_vec();'
    code=once(code,point,"""        #[cfg(test)]
        let trace_q61 = match &native {
            Some((x, _)) => {
                assert_eq!(&trace_q61, x, "native Q61 disagrees with shadow");
                x.clone()
            }
            None => trace_q61,
        };
"""+point)
    point='        let prediction_error_q24 = trace_q24'
    code=once(code,point,"""        #[cfg(test)]
        let trace_q24 = match native {
            Some((_, q)) => {
                assert_eq!(trace_q24, q, "native Q24 disagrees with projection");
                q
            }
            None => trace_q24,
        };
"""+point)
    body=(HERE/'probe.rs').read_text()
    return code+'\n#[cfg(test)]\npub(crate) mod native_probe {\n'+body+'}\n'


def adapt(prev,n):
    frames=2*n
    rs=prev
    for before,after in [('Each generation consumes two',f'Each generation consumes {n}'),
                         ('self.receipts.len(),4',f'self.receipts.len(),{frames}'),
                         ('last["calls"],4',f'last["calls"],{frames}'),
                         ('last["commits"],4',f'last["commits"],{frames}'),
                         ('plan.inputs.len(),4',f'plan.inputs.len(),{frames}'),
                         ('for step in 0..2',f'for step in 0..{n}'),
                         ('plan.inputs[2*g+step]',f'plan.inputs[{n}*g+step]'),
                         ('(28,28)',f'({7*frames},{7*frames})'),('(8,8,4)',f'({2*frames},{2*frames},4)')]:
        rs=once(rs,before,after)
    rs=once(rs,'    let mut batch=Batch::begin();',"""    use crate::temporal_trace_v2::native_probe;
    native_probe::start();
    let mut batch=Batch::begin();""")
    rs=once(rs,'                let step=checked(decide_cell(emitted,clock+2));',"""                let before_native=native_probe::count();
                let step=checked(decide_cell(emitted,clock+2));
                native_probe::after_decision(before_native, temporal(i) && n>1);""")
    return once(rs,'    let result=json!({"trace_frames":',"""    let native=native_probe::finish();
    let result=json!({"native":native,"trace_frames":""")


def install(repo,old,later,n):
    base,provided,meta,patch_bytes=selection(repo,old,later)
    need(KERNEL not in meta['files'] and job.blob_id(provided[KERNEL].encode())==base[KERNEL],'kernel pin')
    before=apply_in_temp(old,base,meta,patch_bytes)
    previous=before[job.LIVE]
    driver=adapt(previous,n)
    body=once(patch_bytes.decode(),job.diff(job.LIVE,'',previous),job.diff(job.LIVE,'',driver))
    kernel=dispatch(provided[KERNEL])
    body=(body+job.diff(KERNEL,provided[KERNEL],kernel)).encode()
    for k,s in [(KERNEL,kernel),(job.LIVE,driver)]:
        meta['files'][k]=dict(main=base.get(k),tree=job.blob_id(s.encode()),sha256=sha(s.encode()))
    final={**base,**{k:v['tree'] for k,v in meta['files'].items()}}
    meta.update(parent_v2=meta['index_sha256'],index_sha256=job.index_id(final),patch_sha256=sha(body))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for k,row in meta['files'].items():
            if row['main']:
                src=later if k==KERNEL else old
                b=(src/'codex-rs'/k).read_bytes()
                need(job.blob_id(b)==base[k]==row['main'],k)
                (root/k).parent.mkdir(exist_ok=True,parents=True)
                (root/k).write_bytes(b)
        apply_delta(root,body)
        installed={k:(root/k).read_text() for k in meta['files']}
    need(installed=={**before,KERNEL:kernel,job.LIVE:driver} and len(final)==186,'two scoped edits')
    return base,provided,meta,body


def worker(repo,assets,size):
    n=STEPS[size]
    if n==16:
        src,ids=long_peer(repo,assets,size)
    else:
        full,ids=wide_peer(repo,assets,size)
        code=full.decode()
        for before,after in [('self.commits==self.calls==4','self.commits==self.calls==6'),
                             ('self.commits>=4','self.commits>=6'),('self.commits//2','self.commits//3'),
                             ('self.commits%2','self.commits%3')]:
            code=once(code,before,after)
        src=code.encode()
    global_bindings(src)
    p=json.loads(plan_for(repo,size,src,ids))
    p['inputs']=p['inputs'][:2*n]
    return src,ids,job.canonical(p)


WIRE="""
    native=data['native']
    batches=native.pop('batches')
    slots=native.pop('decisions')
    table=[batches[i] for i in slots]
    ensure(len(table)==EXPECTED and len(set(table))==len(table),'distinct direct updates')
    ensure(len(batches)*8==native['calls'] and set(batches)==set(table),'all native calls')
    pos={k:i for i,k in enumerate(table)}
    indexed=bytes(pos[k]+(128 if i in slots else 0) for i,k in enumerate(batches))
    native.update(schedule=base64.b64encode(zlib.compress(indexed,9)).decode(),
                  ordered_decisions=index_id(table),library_source=SOURCE_ASM,
                  service=sha(SERVICE),export='temporal_v2_step_be')
"""


def package(repo,old,later,assets,size,library,direct=False):
    data=library.read_bytes()
    need(sha(data)==LIBRARY and data[:4]==b'\x7fELF','library identity')
    need(sha((repo/'tools/hcsn/temporal_hia_20261229/temporal.hepta').read_bytes())==ASSEMBLY,'assembly identity')
    service=(HERE/'service.py').read_bytes()
    global_bindings(service)
    n=STEPS[size]
    frames=2*n
    source=install(repo,old,later,n)
    peer,ids,inputs=worker(repo,assets,size)
    with patch.object(job,'selection',return_value=source),patch.object(job,'peer',return_value=(peer,ids)),\
         patch.object(job,'input_plan',return_value=inputs):
        tree,work,plan,raw=job.package(repo,later,assets,size,direct)
    extra=TAIL.replace('==64',f'=={2*frames}').replace('0,1,32,33',f'0,1,{frames},{frames+1}')
    tail=extra+WIRE.replace('EXPECTED',str(4*(n-1))).replace('SOURCE_ASM',repr(ASSEMBLY))
    prep=ROLLUP.replace('==32',f'=={frames}').replace('==224',f'=={frames*7}')
    src=raw.decode()
    for before,after in [('==334 and names.count(CASE)','==347 and names.count(CASE)'),
                         ('333 filtered out','346 filtered out'),("filtered==333,'one test'","filtered==346,'one test'"),
                         ('125 if exact else 85','380 if exact else 85'),
                         ("==4,'frame accounting')",f"=={frames},'frame accounting')"+prep),
                         ("[('peer.py',PEER),('plan.json',PLAN)]",
                          "[('peer.py',PEER),('plan.json',PLAN),('service.py',SERVICE),('trace.so',ELF)]"),
                         ("    print('RESULT',json.dumps(row",tail+"    print('RESULT',json.dumps(row")]:
        src=once(src,before,after)
    globals_=''
    for name,value in [('ELF',data),('SERVICE',service)]:
        packed=base64.b85encode(lzma.compress(value,preset=6))
        globals_+=f'{name}=lzma.decompress(base64.b85decode({packed!r}))\n'
        globals_+=f"ensure(sha({name})=={sha(value)!r},'transport {name}')\n"
    src=once(src,'\nCASE='+repr(job.CASE),'\n'+globals_+'CASE='+repr(job.CASE))
    compile(src,'isolated-temporal-native','exec')
    return tree,work,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','output'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=job.SIZES)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,worker_bytes,plan,script=package(a.repo,a.old,a.later,a.assets,a.size,a.library,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as dest:
        dest.write(script)
    print(len(script),sha(script),tree['index_sha256'],sha(worker_bytes),sha(plan))
