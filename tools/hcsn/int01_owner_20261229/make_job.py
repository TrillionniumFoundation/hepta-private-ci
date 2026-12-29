"""Attach stored HIA VM observations to fresh native and model recomputations for CJ03 testing."""
from pathlib import Path
from unittest.mock import patch
import argparse
import base64
import json
import os
import sys
import zlib

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_owner_20261229'
sys.path.insert(0,str(HERE.parent/'int01_history_20261229'))
sys.path.insert(0,str(HERE.parent/'int01_handoff_20261229'))
from history_job import replay,job,core,need,once,sha
from capture import evidence,SIZES
from verify_native import LABEL_INDEX,CASES

VM='3bb54cd4bab7a43a5be976bcc8435bec980d35438c38570cb7ef423fad8a9f48'
KERNEL=core.KERNEL
SOURCE="""        let native = previous.and_then(|prior| native_probe::evaluate("""
BEFORE="""        let vm = match previous {
            Some(prior)=>vm_gate::evaluate(
                &prior.trace_q61,&input.drive_q24,self.time_constant_micros,
                input.monotonic_micros-prior.monotonic_micros,
            )?,
            None=>None,
        };
        #[cfg(test)]
"""
AFTER="""        #[cfg(test)]
        let native=match vm {
            Some(pair)=>{
                assert_eq!(native.as_ref(),Some(&pair));
                Some(pair)
            }
            None=>native,
        };
"""
ATTEMPT="""                let before_native=native_probe::count();
                let step=checked(decide_cell(emitted,clock+2));
                native_probe::after_decision(before_native, temporal(i) && n>1);
                let rec=checked(commit_cell_step(&mut handle,step,clock+3));"""


def frames(repo,size):
    capture=repo/'research/hcsn_int01_handoff_20261229/CAPTURE.json'
    need(sha(capture.read_bytes())==VM,'VM capture')
    raw=evidence(repo)
    out=b''
    k=SIZES.index(size)
    count=0
    while raw:
        end=326+int.from_bytes(raw[4:6],'big')
        need(326<=end<=len(raw),'frame length')
        if raw[0]==k:
            count+=1
            out+=raw[:end]
        raw=raw[end:]
    need(count==(19 if k==0 else 4),'complete VM stream')
    return out


def live(src):
    ret=once(src,'//! No archived outputs enter the process.',
        '//! VM responses enter the kernel after fresh model inference.')
    ret=once(ret,'    used:bool,',"    used:bool,\n    retained:&'a mut Retained,")
    ret=once(ret,'        adapter.execute_feature(r)',"""        let receipt=adapter.execute_feature(r)?;
        assert!(self.retained.result.replace((r.clone(),receipt.clone())).is_none());
        Ok(receipt)""")
    ret=once(ret,'    native_probe::start();',"""    native_probe::start();
    let queue=replies(&plan.size);
    let mut vm=vec![];""")
    ret=once(ret,'                let mut control=Control {',"""                let mut retained=Retained::default();
                let mut control=Control {
                    retained:&mut retained,""")
    ret=once(ret,'let emitted=checked(infer_cell','let mut emitted=checked(infer_cell')
    ret=once(ret,ATTEMPT,(HERE/'retry.rs').read_text().rstrip())
    ret=once(ret,'    let result=json!({"native":native,',"""    assert_eq!(vm.len(),4);
    let result=json!({"vm":vm,"native":native,""")
    return ret+'\n'+(HERE/'attempts.rs').read_text()


def install(repo,old,later,size):
    base,provided,parent,delta=core.install(repo,old,later,core.STEPS[size])
    label=next(k for k,v in CASES.items() if size==v)
    need(parent['index_sha256']==LABEL_INDEX[label],'native source')
    for k,record in parent['files'].items():
        if record['main'] and k not in provided:
            b=(old/'codex-rs'/k).read_bytes()
            need(job.blob_id(b)==record['main']==base[k],k)
            provided[k]=b.decode()
    changes=replay(provided,delta)
    need(set(changes)==set(parent['files']),'source coverage')
    code=once(changes[KERNEL],SOURCE,BEFORE+SOURCE)
    code=once(code,'        let trace_q61 = match previous {',AFTER+'        let trace_q61 = match previous {')
    changes[KERNEL]=code+'\n#[cfg(test)]\npub(crate) mod vm_gate {\n'+(HERE/'vm_gate.rs').read_text()+'}\n'
    changes[job.LIVE]=live(changes[job.LIVE])
    patch_bytes=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(replay(provided,patch_bytes)==changes,'applied source')
    files={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in changes.items()}
    updated={**base,**{k:v['tree'] for k,v in files.items()}}
    need(len(updated)==186 and {k for k,v in files.items() if v!=parent['files'][k]}=={KERNEL,job.LIVE},
         'two guarded changes')
    tree=dict(parent,parent_native=parent['index_sha256'],files=files,index_sha256=job.index_id(updated),
              patch_sha256=sha(patch_bytes))
    return base,provided,tree,patch_bytes


def package(repo,old,later,assets,library,size,direct=False):
    source=install(repo,old,later,size)
    with patch.object(core,'install',return_value=source):
        tree,worker,plan,original=core.package(repo,old,later,assets,size,library,direct)
    wire=frames(repo,size)
    src=once(original.decode(),"('plan.json',PLAN)","('plan.json',PLAN),('vm.bin',MESSAGES)")
    marker='\nCASE='+repr(job.CASE)
    packed=base64.b85encode(zlib.compress(wire,9))
    block=f"\nimport zlib\nMESSAGES=zlib.decompress(base64.b85decode({packed!r}))\n"
    block+=f"ensure(sha(MESSAGES)=={sha(wire)!r},'VM observation bytes')\n"
    src=once(src,marker,block+marker)
    compile(src,'VM-pending-owner','exec')
    raw=src.encode()
    fact=dict(script=sha(raw),bytes=len(raw),size=size,tree=tree['index_sha256'],plan=sha(plan),
              worker=sha(worker),messages=sha(wire),message_bytes=len(wire))
    return tree,fact,raw


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','output'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--direct',action='store_true')
    attrs=p.parse_args()
    tree,fact,raw=package(attrs.repo,attrs.old,attrs.later,attrs.assets,attrs.library,attrs.size,attrs.direct)
    os.umask(0o077)
    with attrs.output.open('xb') as out:
        out.write(raw)
    print(json.dumps(fact,sort_keys=True))
