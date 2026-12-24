"""Count leaf references across every branch tree. Never resolve a blob or a gitlink."""
from collections import Counter
from functools import cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from .branches import describe
from .verify import require


ROOTS = ['codex-rs','research','experiments','qualification','tools','docs','.github/workflows']
PACKAGES = ['neuron','plasticity','ndu','learning-artifacts','learning-ledger','memory-federation',
            'intuition','bellman-operator','runtime','infer-core','agentd','compiled-use']
UNITS = ['cell_head','cell_update','cell_population','head_learning_contract','plasticity',
         'cell_split','cell_inference','cell_binding','cell_owner','hcsn_qvi','continuous_time']
SCOPE = ROOTS+['codex-rs/hepta-'+p for p in PACKAGES]+[
    'codex-rs/hepta-neuron/src/'+p+'.rs' for p in UNITS]+[
    'codex-rs/app-server/tests/external_session_observation_rpc.rs',
    'qualification/head_learning_contract_20261208']
MODES = {b'100644':0,b'100755':1,b'120000':2,b'160000':3}
KINDS = ('regular','executable','symlink','gitlink')


def entries(raw):
    i=0
    while i<len(raw):
        stop=raw.index(b'\0',i)
        mode,name=raw[i:stop].split(b' ',1)
        oid=raw[stop+1:stop+21]
        require(len(oid)==20 and name and b'/' not in name,'not SHA-1 tree data')
        yield mode,name,oid
        i=stop+21


def digest(ids):
    return hashlib.sha256(b''.join(sorted(ids))).hexdigest()


def all_heads(repo):
    cmd=['git','--no-lazy-fetch','-C',str(repo)]
    def read():
        return subprocess.check_output(cmd+['for-each-ref','--format=%(objectname) %(tree) %(refname)','refs/heads/'])
    start=read()
    heads,roots={},{}
    for line in start.splitlines():
        tip,tree,ref=line.split(b' ',2)
        name=ref.removeprefix(b'refs/heads/').decode()
        require(name not in heads and len(tip)==len(tree)==40,'invalid or repeated head')
        heads[name]=tip.decode()
        roots[name]=bytes.fromhex(tree.decode())
    require('main' in roots,'main missing')
    objects={}
    with subprocess.Popen(cmd+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        def visit(oid):
            if oid in objects:
                return
            token=oid.hex().encode()
            proc.stdin.write(token+b'\n')
            proc.stdin.flush()
            key,kind,size=proc.stdout.readline().split()
            require(key==token and kind==b'tree','bad object or missing directory')
            raw=proc.stdout.read(int(size))
            require(len(raw)==int(size) and proc.stdout.read(1)==b'\n','truncated tree')
            objects[oid]=raw
            for mode,_,entry in entries(raw):
                if mode==b'40000':
                    visit(entry)
        for oid in set(roots.values()):
            visit(oid)
        proc.stdin.close()
        require(proc.wait()==0,'Git batch')
    require(read()==start,'moving local snapshot')
    return heads,roots,objects


def summarize(heads,roots,objects,scope=SCOPE):
    require(heads.keys()==roots.keys(),'refs vs trees')
    blobs=set()
    @cache
    def tally(oid):
        count=[0]*4
        for mode,_,key in entries(objects[oid]):
            if mode==b'40000':
                x=tally(key)
                for i in range(4):
                    count[i]+=x[i]
            else:
                count[MODES[mode]]+=1
                if mode!=b'160000':
                    blobs.add(key)
        return tuple(count)
    main=tally(roots['main'])
    main_blobs=len(blobs)
    by_head=[tally(x) for x in roots.values()]
    result=dict(snapshot=describe(heads),commits=len(set(heads.values())),roots=len(set(roots.values())),
                main=dict(commit=heads['main'],tree=roots['main'].hex(),leaves=dict(zip(KINDS,main)),
                          blobs=main_blobs),trees=tally.cache_info().currsize,
                leaves=dict(zip(KINDS,map(sum,zip(*by_head)))),
                min_paths=min(map(sum,by_head)),max_paths=max(map(sum,by_head)),
                distinct_blob_ids=len(blobs),blob_ids_sha256=digest(blobs),scope={})
    # Read each chosen directory once even when thousands of refs share its identity.
    groups={}
    for p in scope:
        g=groups
        for name in p.split('/'):
            g=g.setdefault(name.encode(),{})
        g[None]=p
    active={p:{} for p in scope}
    def descend(oid,g,n,is_main):
        for mode,name,k in entries(objects[oid]):
            if name not in g:
                continue
            sub=g[name]
            if None in sub:
                stats=active[sub[None]]
                stats.setdefault('frequency',Counter())[k]+=n
                if is_main:
                    stats['main']=k
            if mode==b'40000' and len(sub)>int(None in sub):
                descend(k,sub,n,is_main)
    for oid,n in Counter(roots.values()).items():
        descend(oid,groups,n,oid==roots['main'])
    for p,stats in active.items():
        freq=stats.get('frequency',Counter())
        item=stats.get('main')
        result['scope'][p]=dict(present=sum(freq.values()),same_as_main=freq[item],distinct=len(freq),
            main=item.hex() if item is not None else None,
            ids_sha256=digest(freq),top_frequency=max(freq.values(),default=0))
    return result


if __name__=='__main__':
    print(json.dumps(summarize(*all_heads(Path(sys.argv[1]))),indent=2,sort_keys=True))
