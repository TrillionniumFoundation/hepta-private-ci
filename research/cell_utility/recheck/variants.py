"""Read distinct regular Rust objects in the chosen package trees without executing them."""
from collections import Counter
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from .branches import describe
from .census import PACKAGES,all_heads,digest,entries
from .verify import require


PKG = ['hepta-'+p for p in PACKAGES+['memory','automation','intelligence','infer-worker-host']]+['app-server']
MARKERS = dict(
    observation='ExternalSessionObservationOwner',trajectory='H7TrajectoryEventKind',
    head='CellHeadV1',statistics='HeadStatisticsV1',contract='HeadLearningContractV1',
    edit='compile_affine_weight_edit_v1',route='CellCircuitRoutePolicyV1',
    bundle='CellParameterBundleOwnerV1',admission='admit_manifest_at_withdrawal_head_v3',
    revocation='prepare_dataset_revocation',rollback='rollback_to_old_bundle')
D = rb'(?m)^[ \t]*(?:pub(?:\([^\n)]*\))?\s+)?(?:(?:async|unsafe|const)\s+)*(?:struct|enum|trait|fn)\s+'
INDEX={v.encode():k for k,v in MARKERS.items()}
SUFFIX=rb'\b('+b'|'.join(INDEX)+rb')\b'
DECL=re.compile(D+SUFFIX)
TOKEN=re.compile(SUFFIX)
OWNER=re.compile(rb'(?m)^[ \t]*impl(?:<[^>\n]*>)?\s+(?:\w+::)*ExternalSessionObservationOwner\s+for\s+(\w+)')


def read_packages(roots,objects):
    @cache
    def directories(i):
        return {n:k for mode,n,k in entries(objects[i]) if mode==b'40000'}
    @cache
    def files(i):
        selected=set()
        for m,n,k in entries(objects[i]):
            if m==b'40000':
                selected.update(files(k))
            elif m in (b'100644',b'100755') and n.endswith(b'.rs'):
                selected.add(k)
        return frozenset(selected)
    index={}
    for root in set(roots.values()):
        codex=directories(root).get(b'codex-rs')
        group=directories(codex) if codex else {}
        index[root]=tuple(group.get(n.encode()) for n in PKG)
    body={k:files(k) for row in index.values() for k in row if k}
    return index,body


def detect(raw):
    return ({INDEX[t] for t in DECL.findall(raw)},{INDEX[t] for t in TOKEN.findall(raw)})


def scan(repo,blobs):
    rows={}
    cmd=['git','--no-lazy-fetch','-C',str(repo),'cat-file','--batch']
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        for key in sorted(blobs):
            oid=key.hex().encode()
            proc.stdin.write(oid+b'\n')
            proc.stdin.flush()
            line=proc.stdout.readline().split()
            require(len(line)==3 and line[:2]==[oid,b'blob'],'absent blob '+oid.decode())
            size=int(line[2])
            raw=proc.stdout.read(size)
            require(len(raw)==size and proc.stdout.read(1)==b'\n','truncated')
            require(hashlib.sha1(b'blob '+str(size).encode()+b'\0'+raw).digest()==key,'wrong id')
            rows[key]=(size,*detect(raw),[x.decode() for x in OWNER.findall(raw)])
        proc.stdin.close()
        require(proc.wait()==0,'batch exit')
    return rows


def audit(heads,roots,index,body,rows):
    summary={}
    def signatures(group):
        defined,used=Counter(),Counter()
        for k in group:
            defined.update(rows[k][1])
            used.update(rows[k][2])
        return dict(blobs=len(group),bytes=sum(rows[k][0] for k in group),
                    digest=digest(group),defined=dict(defined),mentioned=dict(used))
    for j,p in enumerate(PKG):
        trees={r[j] for r in index.values() if r[j]}
        blobs=set().union(*(body[k] for k in trees))
        summary[p]=dict(versions=len(trees),**signatures(blobs))
    present={i:frozenset().union(*(rows[k][1] for k in files)) for i,files in body.items()}
    joint={i:frozenset().union(*(present[k] for k in row if k)) for i,row in index.items()}
    coverage=Counter(joint[k] for k in roots.values())
    complete=frozenset(MARKERS)
    strong={k for k,x in joint.items() if x==complete}
    main=index[roots['main']]
    shared={k for k in strong if index[k]==main}
    def dist(a):
        return dict(heads=sum(i in a for i in roots.values()),roots=len(a),tuples=len({index[i] for i in a}))
    bundles=Counter(index[i] for i in roots.values() if i in strong)
    impl=Counter(x for row in rows.values() for x in row[3])
    return dict(observation_impl=dict(impl),snapshot=describe(heads),markers=MARKERS,packages=summary,overall=signatures(set(rows)),
                main_definitions=sorted(joint[roots['main']]),joint=dist(strong),same_packages=dist(shared),
                difference_from_main={p:sum(n for keys,n in bundles.items() if keys[j]!=main[j])
                                      for j,p in enumerate(PKG)},
                combinations=[dict(defined=sorted(x),heads=n) for x,n in sorted(coverage.items(),
                                key=lambda pair:(-pair[1],sorted(pair[0])))])


if __name__=='__main__':
    repo=Path(sys.argv[1])
    heads,roots,objects=all_heads(repo)
    index,body=read_packages(roots,objects)
    keys=set().union(*body.values())
    if sys.argv[2:]==['--list']:
        for key in sorted(keys):
            print(key.hex())
    else:
        require(len(sys.argv)==2,'arguments')
        print(json.dumps(audit(heads,roots,index,body,scan(repo,keys)),indent=2,sort_keys=True))
