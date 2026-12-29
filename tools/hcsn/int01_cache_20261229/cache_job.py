"""Pair an uncached HIA endpoint with an epoch-local bounded endpoint in one real Rust test."""
from pathlib import Path
import argparse
import base64
import json
import lzma
import os
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_cache_20261229'
sys.path.insert(0,str(HERE.parent/'int01_history_20261229'))
import history_job as parent
from history_job import core,job,need,sha,once,replay
from native_job import global_bindings,LIBRARY,KERNEL

BASE='71ab20b893e6bc5bd96cff1623d1fda6d963ab6db2ce69581f87c5a5042bf01b'


def worker():
    original=(core.HERE/'service.py').read_bytes()
    need(sha(original)=='d39e082d55ba809035e7175889b5a17cf41badc9b8241df098637434b644cef8','original wrapper')
    src=original.split(b'def run(path,source,sink):')[0]+(HERE/'cache_body.py').read_bytes()
    global_bindings(src)
    compile(src,'paired-service','exec')
    return src


def install(repo,old,later,history):
    base,provided,prior,delta=parent.install(repo,old,later,history)
    need(prior['index_sha256']==BASE,'history baseline')
    changes=replay(provided,delta)
    first=(core.HERE/'probe.rs').read_text()
    second=(HERE/'paired.rs').read_text()
    changes[KERNEL]=once(changes[KERNEL],first,second)
    src=changes[job.LIVE]
    p='        let age=generation_plan(&plan,g,&batch.state);'
    src=once(src,p,'        native_probe::begin_generation(g+1);\n'+p)
    p='                let before_native=native_probe::count();'
    changes[job.LIVE]=once(src,p,p+'\n                native_probe::arm(temporal(i) && n>1);')
    new=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(replay(provided,new)==changes,'isolated pair replay')
    meta={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in changes.items()}
    final={**base,**{k:v['tree'] for k,v in meta.items()}}
    need(len(final)==187 and {k for k,v in meta.items() if prior['files'][k]!=v}=={KERNEL,job.LIVE},'two changes')
    tree=dict(prior,parent_history=BASE,files=meta,index_sha256=job.index_id(final),patch_sha256=sha(new))
    return base,provided,tree,new


def package(repo,old,later,history,assets,library,direct=False):
    source=install(repo,old,later,history)
    with patch.object(parent,'install',return_value=source):
        tree,model,plan,original=parent.package(repo,old,later,history,assets,library,direct)
    before=(core.HERE/'service.py').read_bytes()
    after=worker()
    def encode(raw):
        return repr(base64.b85encode(lzma.compress(raw,preset=6)))
    src=once(original.decode(),encode(before),encode(after))
    src=once(src,"ensure(sha(SERVICE)=="+repr(sha(before)),"ensure(sha(SERVICE)=="+repr(sha(after)))
    compile(src,'paired-history','exec')
    return tree,model,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','old','later','history','assets','library','output'):
        p.add_argument(k,type=Path)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,model,plan,script=package(a.repo,a.old,a.later,a.history,a.assets,a.library,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as out:
        out.write(script)
    print(len(script),sha(script),tree['index_sha256'],sha(model),sha(plan))
