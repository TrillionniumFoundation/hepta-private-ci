"""Fresh 1B trial of a distinct HIA input with a byte-identical successful reply."""
import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_same_20261229'
sys.path.insert(0,str(HERE.parent/'int01_freshwide_20261229'))
import large_job as original
from large_job import once,job,need,sha,online,replay

BASE='0d8b8430a0b77852693c9a49e9e3c4fea6c622ef5c4c04228116a26f5119a050'


def revise(code):
    code=once(code,'row:&Record)\n    -> (Sequence,Value)','row:&Record,other:bool)\n    -> (Sequence,Value)')
    code=once(code,'    assert_eq!(request.len(),320);','''    assert_eq!(request.len(),320);
    if other {
        assert_eq!((size,i,n),("1B",2,3));
        request[5*40+15]^=1;
    }''')
    code=once(code,'let (seq,wire)=replies(&plan.size,i,n,&before,&batch.pending.as_ref().unwrap().0);',
        'let (mut seq,wire)=replies(&plan.size,i,n,&before,&batch.pending.as_ref().unwrap().0,false);\n'+
        (HERE/'reopen.rs').read_text())
    code=once(code,'let (seq,wire)=replies(&plan.size,i,3,&pending.snapshot,&row);',
              'let (seq,wire)=replies(&plan.size,i,3,&pending.snapshot,&row,false);')
    start=code.index('    let real=i==1;')
    end=code.index('    vm_gate::offer(bad);',start)
    code=code[:start]+(HERE/'persist.rs').read_text()+code[end:]
    code=once(code,'let stamp=json!({"wire":wire,','let stamp=json!({"alternate":alternate,"wire":wire,')
    code=once(code,'    let stamp=json!({"alternate":alternate,','''    if i==2 {
        assert_eq!(alternate["file"].as_str().unwrap(),other_receipt(&f).as_str());
    }
    let stamp=json!({"alternate":alternate,''')
    code=once(code,'                    vm_gate::offer(seq.accepted.clone());','''                    if let Some(ref receipt)=alternate {
                        assert_eq!(receipt,&other_receipt(&f));
                    }
                    vm_gate::offer(seq.accepted.clone());''')
    code=once(code,'Some((stamp,counts,rechecked,wire))\n','Some((stamp,counts,rechecked,wire,alternate))\n')
    code=once(code,'if let Some((stamp,counts,rechecked,wire))=key {','''if let Some((stamp,counts,rechecked,wire,alternate))=key {
                    if let Some(ref receipt)=alternate {
                        assert_eq!(receipt,&other_receipt(&f));
                    }''')
    code=once(code,'vm.push(json!({"wire":wire,','vm.push(json!({"alternate":alternate,"wire":wire,')
    return code+'''
fn identical_reply(good:&Frame,other:&Frame) {
    assert_eq!((good.status,other.status),(0,0));
    assert_eq!(good.reply.len(),192);
    assert_eq!(good.reply,other.reply);
    assert_eq!(good.source.len(),320);
    let mut changed=good.source.clone();
    changed[5*40+15]^=1;
    assert_eq!(other.source,changed);
}

fn other_receipt(f:&Fixture)->String {
    Digest32::of_bytes(&checked(std::fs::read(f.0.join("other-source")))).to_string()
}
'''


def install(repo,old,later):
    base,provided,parent,delta=original.install(repo,old,later,'1B')
    need(parent['index_sha256']==BASE,'fresh 1B')
    files=replay(provided,delta)
    files[job.LIVE]=revise(files[job.LIVE])
    patch_bytes=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(files.items())).encode()
    need(replay(provided,patch_bytes)==files,'replay')
    changed={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in files.items()}
    need({k for k,v in changed.items() if v!=parent['files'][k]}=={job.LIVE},'test driver only')
    updated={**base,**{k:v['tree'] for k,v in changed.items()}}
    tree=dict(parent,parent_freshwide=BASE,files=changed,index_sha256=job.index_id(updated),
              patch_sha256=sha(patch_bytes))
    return base,provided,tree,patch_bytes


def package(repo,old,later,assets,library,compiler,direct=False):
    tree=install(repo,old,later)
    with patch.object(original,'install',return_value=tree):
        source,meta,script=original.package(repo,old,later,assets,library,compiler,'1B',direct)
    need(all(x not in script for x in [b'ALIASES.json',b'163083252093011417',b'162000583598512045']),
         'no archived state')
    return source,meta,script


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','compiler','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,meta,script=package(a.repo,a.old,a.later,a.assets,a.library,a.compiler,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as f:
        f.write(script)
    print(json.dumps(dict(tree=tree,job=meta),indent=2))

