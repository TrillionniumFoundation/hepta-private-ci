"""Restore only metadata and the original 22,184-state ledger, offline.
No checkout, network, dependency on a historical Python executable or path publication.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

TREE="80d6cd811434efb333cee92a027ae5cd053f6094"
INDEX="7c6385ffbb88e33cc61df084b984adaf329aea7e"
LEDGER="c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a"
META={
  "branch_heads.json": "31116b5a86e11278cb64d691acaf7b5f3fafa489f96df4f5780e816cc9cba6cc",
  "results/branch_direct_trees.json": "e93ddb6961744c9bc03b05a7d53c5e76c77517fce460f803ad79385e8db343b0",
  "results/records_7937.json": "980672bc5f8a61ac5a0b08c9c7a998678b8b839bbbbf2543794b4aaf4a571751",
  "history_payloads.json": "e06ad50ce7503b65039d2bcccd4a8b55ee23d794168adf3a5485d00fa0410a64",
  "history_restore.json": "e1ddf3afe337c3452c1db67f37e693cba5d89fb1acb6d07948ea6856b7cd16f0",
  "index101.json": "7b9d1bdecaf4ac0d91ca510fec1e0cfdf2fbef8a9f6ae3f73643574bef7de42c",
  "history_numeric_heads_101.json": "1723d40f42969dba3058ffafb9d06375449e9c087db99a4362b1006033e60359",
  "history_inventory.json": "61a4894b000b115f607d6baa7ba1449a72de6fcc38948e5a5806b851bc45ab5c",
  "results/tip_audit.json": "79d67878318254e1a53a8ad2c15f6a5cccd18f44e6411d3f808bfe4be70f4de9",
  "results/branch_roots.json": "dfc75ac7955695316ad23f95e6b728a7f1b0888d575ff850eae77ba4eea03fd6",
  "system_sources_index.json": "55d4b3592517b4798f7ce686ca1178610516d9f09b7b6a0af4791b2fd91ff889",
  "history_batches_9366.json": "cbccce88979472e8dbfd91b6aa643fca4009c738a41bab6d86c2c6ee84a9296d"
}
TAKEN=[
  "16302f33fe90482a907bbde3ce314fdfe317ade1",
  "53cabff47f869f0b2038e1700f31b2e41eb2bbbd",
  "0fa8a2f4eac1a37e1874c6ec519f89f7bd83dc1d",
  "45ca7963a8692836eb99614f7587b47371769ee2",
  "9fe62c6ba718dc6430677c0bc6f37d085162f20a",
  "d5d8156514e9adf1cb49b4c5b6df9e81eef57cfd",
  "a9498118eb0e8eb1397dbbd70f2c4e51f6fe65f2",
  "bd6ec966aa2ddea8f972be76c39bce384662dbb5",
  "d687b71dbb3484585693882ae764e1c4a0f2d756",
  "278b60cd90e70dd1fa10799f3feeed0762056b61",
  "9ed0e10a88aa841aa3352e37e19e7cca73df6249",
  "79566bda4d431192f3605d4111a379eb24eaf1e9",
  "0d70f836dc214bc36a71fafcf79c3b2f277a0ead",
  "587b3b4c022b145c268a1975678c344101c5cd64",
  "98388fbf3418b35022c41bbfd506c43e6ff1cccb",
  "6a58056127ff31d1753c83276cd801cedc695591",
  "5bb728439fe3040408580a13a4908da7b1b49ca1",
  "7a7998d51827dee69bd3fba709c18ace47592177",
  "51135f9ddbdc72e344a637986d55f276ddffbe0d",
  "649cb02ada2be91484aae483ee8d25675de35ea0",
  "e15bf1cd2fbd6998b6cbf3060fe88781760906a6",
  "6cd45daab6692cfdaea473dbdc837fcf07e22197",
  "2695c1f27fa0a3af6d3108f6fb519bc0f6388254",
  "e286c77ce325194962554263e172ec425fd69bc2",
  "378bb599b44defcc96a06ba29e19e5d6d064f560"
]
STAGE=dict.fromkeys(TAKEN,'new_machine')
STAGE['e089ce9d8cc4d634ada88c59168c259a95da2f1f']='new_tensor'
STAGE['9a2799cf57fb374f0cd295e1db0a5b398b687f58']='new_workflow'

def verify(condition,msg):
    if not condition:
        raise ValueError(msg)
def pack(x,utf=False):
    return json.dumps(x,ensure_ascii=not utf,separators=(',',':')).encode()
def digest(b):
    return hashlib.sha256(b).hexdigest()
def git_id(b):
    return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def read_archive(base,oid):
    body=(base/oid).read_bytes()
    verify(git_id(body)==oid,'Git archive hash')
    return body
def manifests(base):
    result={}
    for name,h in META.items():
        data=(base/name).read_bytes()
        verify(digest(data)==h,'frozen metadata '+name)
        result[name]=json.loads(data)
    return result

def tree_from_local(repo,sha):
    verify(re.fullmatch('[0-9a-f]{40}',sha),'object name')
    cmd=['git','--no-pager','--no-replace-objects','-C',str(repo),'ls-tree','-r','-l','-z',sha]
    data=subprocess.check_output(cmd,env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
    for row in data.split(b'\0'):
        if row:
            head,name=row.split(b'\t',1)
            mode,kind,oid,n=head.split()
            if kind==b'blob':
                yield [name.decode('utf8'),oid.decode('ascii'),int(n)]

def acquire(meta,base,repo):
    ref=meta['results/tip_audit.json']
    direct=meta['results/branch_direct_trees.json']
    if repo:
        main=sorted(tree_from_local(repo,ref['snapshot']))
    else:
        main=sorted(json.loads((base/'b5_snapshot_paths.json').read_bytes()))
    verify(digest(pack(main,True))==ref['snapshot_index_sha256'],'baseline')
    source={p:b for p,b,z in main}
    verify(len(main)==len(source)==29028,'paths')
    if repo:
        fresh={t:[[p,b] for p,b,n in tree_from_local(repo,t) if 'hcsn' in p.lower() and source.get(p)!=b] for t in direct}
    else:
        fresh=json.loads((base/'direct_tip_pairs.json').read_bytes())
    return source,fresh

def reconcile(meta,source,fresh,cache):
    roots=meta['results/branch_roots.json']
    target=meta['results/tip_audit.json']
    names=meta['branch_heads.json']['heads']
    direct=meta['results/branch_direct_trees.json']
    verify(set(names.values())==set(roots)==set(target['heads']),'refs')
    archive=json.loads(gzip.decompress(read_archive(cache,TREE)))
    idx=read_archive(cache,INDEX)
    verify(digest(idx)==archive['content_index_sha256'],'paired index')
    tips={}
    for i,tip in enumerate(archive['branches']):
        t=tip['tip']
        if t in roots:
            verify(tip['tree']==roots[t] and tip['tree_review_completed'],'old tree')
            tips[i]=t
    verify(set(fresh)==set(direct)==set(roots)-set(tips.values()),'tips')
    memberships=defaultdict(set)
    counted=Counter()
    for line in gzip.decompress(idx).splitlines():
        ent=json.loads(line)
        p,b,ids=map(ent.get,('path','blob','tip_indices'))
        verify(len(set(ids))==len(ids),'repeat')
        counted.update(ids)
        if 'hcsn' in p.lower() and source.get(p)!=b:
            shared={tips[i] for i in ids if i in tips}
            if shared:
                memberships[p,b].update(shared)
    verify(counted==Counter({j:r['path_rule_blobs'] for j,r in enumerate(archive['branches'])}),'old counts')
    for t,changes in fresh.items():
        verify(roots[t]==direct[t]['tree'] and len(changes)==len({p for p,b in changes})==direct[t]['exact_diff'],'new tree')
        for p,b in changes:
            verify('hcsn' in p.lower() and source.get(p)!=b,'new pair')
            memberships[p,b].add(t)
    totals=Counter(t for v in memberships.values() for t in v)
    verify(all(totals[t]==v['exact_diff'] for t,v in target['heads'].items()),'per-tip diff')
    union=digest(pack(sorted(memberships)))
    verify(union==target['union']['sorted_pair_sha256'],'path/object membership')
    base=set(source.values())
    refs=defaultdict(list)
    for (p,b),ts in sorted(memberships.items()):
        if b not in base:
            refs[b].append((p,min(ts),len(ts)))
    verify(len(refs)==44762 and sum(map(len,refs.values()))==46714,'baseline exclusion')
    return refs,dict(branches=len(names),tips=len(roots),reused_tips=len(set(tips.values())),direct_tips=len(fresh),
        direct_pairs=sum(map(len,fresh.values())),main_paths=len(source),unique_pairs=len(memberships),
        union_sha256=union,all_pairs_without_main=sum(map(len,refs.values())),unique_without_main=len(refs),
        direct_sorted_sha256=digest(pack({k:sorted(v) for k,v in sorted(fresh.items())})))

KIND='system python cython aux_source documents model_hint tensor_container machine_records tabular_media archive_shard binary workflow_config run_log checksum text other'.split()
EXT=[
    'c java kt kts swift go mm hpp mjs ts js rs hia hepta hiaasm cu cpp h cc',
    'py','pyx pxd','sh bat ps1 pyw pyi bzl bazel cuh inc patch diff sql r lua s',
    'md mdx rst pdf html tex docx org adoc',
    'safetensors checkpoint ckpt onnx gguf pth','npz npy pt vector f32 f64 h5 hdf5',
    'json jsonl ndjson','csv tsv parquet png svg jpg webp jpeg wav mp4 gif flac bmp tif ppm',
    'tar zip tgz gz bz2 xz lz4 zst 7z b64 hex','o a so bin exe dll wasm class dylib elf obj',
    'yaml yml cfg toml lock ini xml','log out err stdout stderr exit time exitcode','sha256 sha1 md5','txt text']
TYPES={'.'+ext:index for index,group in enumerate(EXT) for ext in group.split()}
MODEL=re.compile(r'(?<![a-z0-9])(?:weights?|checkpoints?|ckpt|safetensors|models?|selected|trained|parameters?|theta|state_dict)(?![a-z0-9])',re.I)
def classify(path):
    unit=PurePosixPath(path)
    name=unit.name.lower()
    ext=unit.suffix.lower()
    code=TYPES.get(ext,15)
    if (code==6 or ext=='.bin') and MODEL.search(path):
        return 5
    if re.search(r'\.(?:part[-_]?\d*|vol\d+|gzpart|\d{3,})$',name):
        return 9
    if code>11 and name.startswith(('requirements','.gitignore')):
        return 11
    if code>12 and re.search(r'(?<![a-z0-9])(?:stdout|stderr|logs?)(?![a-z0-9])',name):
        return 12
    if code>13 and 'sha256sum' in name:
        return 13
    return code
PREF=re.compile(r'theta|parameter.?field|pft|weight.?edit|hepta.?cell|neuron|(?:^|[/._-])rsi|renewal|stem|hepta.?organ|recurrence|transfer|ablat|holdout|wide.?probe|elimination|prior.?failure|baseline',re.I)
OMIT=re.compile(r'(?i)(?:^|[/_.-])(?:logs?|stdout|stderr|private|secrets?|passwords?|tokens?|devices?|personal|phone|android|crash|env|environment|credentials?|screenshots?)(?:[/_.-]|$)')
NEG=re.compile(r'predictions?|features?|inputs?|batch[_-]indices|split[_-]sources|scores?|targets?|fisher|observations?|loss|logits|outputs?|trajectories|qualification|test[_-]data|probes?|metadata',re.I)
POS=re.compile(r'safetensors|head[_-]?(?:edit|patch)|weights?|models?|checkpoint|parameters?|selected|(?:^|[_/.-])ckpt|(?:^|[_/.-])trained',re.I)
TENSOR=[5,6,9,10]
def flag(path):
    return bool(POS.search(path) and not NEG.search(PurePosixPath(path).name))
def available(path):
    unit=PurePosixPath(path)
    return not OMIT.search(path) and not unit.is_absolute() and '..' not in unit.parts and unit.suffix.lower() not in ('.o','.so','.exe')
def queues(refs,meta):
    sysscan={}
    kinds={}
    records=[]
    docs=[]
    payload=[]
    blocked=[]
    selected=[]
    for b in sorted(refs):
        aliases=refs[b]
        k=min(classify(p) for p,t,n in aliases)
        kinds[b]=k
        if k==0:
            sysscan[b]=[list(a) for a in aliases if classify(a[0])==0]
        if k in (2,3,4,7):
            p,t,_=min(aliases,key=lambda x:(not PREF.search(x[0]),x[0]))
            if not p.lower().endswith('.pdf'):
                (records if k==7 else docs).append([p,b,0,t])
        if k in TENSOR:
            p,t,_=aliases[0]
            if k<7 and re.search(r'/(?:causal_safetensors|causal_hia_route|causal_motion)_',p):
                selected.append((not p.endswith('.safetensors'),not p.endswith('.npz'),'/causal_hia_route_' not in p,p,b))
            candidates=[(not flag(p),len(p),p,t) for p,t,n in aliases if available(p)]
            if candidates:
                neg,n,p,t=min(candidates)
                payload.append([p,b,0,t])
            else:
                blocked.append(b)
    verify(sysscan==meta['system_sources_index.json'],'system')
    for b,spec in sysscan.items():
        refs[b]=spec
    for q,anchor in ((records,'4d11e43d637eb9e0018cc79a9e463d1c29b98b46f53bfd7a02ecdf96e4052981'),(docs,'5fa68770b794cbf223c8f1334ff0784feb6947d839bacd14c4256540997d129b')):
        q.sort(key=lambda x:(not PREF.search(x[0]),x[0],x[1]))
        verify(digest(pack(q,True)+b'\n')==anchor,'text or record order')
    ordinals={x[-1]:i for i,x in enumerate(sorted(selected))}
    payload.sort(key=lambda x:(ordinals.get(x[1],99),not flag(x[0]),TENSOR.index(kinds[x[1]]),x[0],x[1]))
    all_p=[r[1] for r in payload]+blocked
    verify(digest(pack(payload))=='1b30c7835338e3761e8ce4dc7cbaf238c32bb4f2a6da34d77a8edb66467c2054','payload')
    verify(digest(pack(all_p))=='d6e098f07d9633b205e4f77970b35217bd4d78a92e3a26fe71e6e30396c8c727','all payload')
    return kinds,[row[1] for row in docs],[row[1] for row in records],all_p
def derive(refs,meta):
    kinds,text,r,p=queues(refs,meta)
    q=meta['history_payloads.json']
    bits=int(meta['results/records_7937.json']['presence_hex_least_significant_rank_one'],16)
    groups=q['transport']['manifest_rows']
    parts={i for g in groups for i in g[5]}
    independent=set(q['historical_payload_ranks'])-parts
    heads=meta['index101.json']['payloads']
    verify(all(p[int(k)-1]==oid for k,oid in heads.items()),'101 ids')
    seen={b:'prior_source' for b,k in kinds.items() if k<2}
    seen.update(dict.fromkeys(text,'prior_text'))
    loc={}
    for i,b in enumerate(r,1):
        loc[b]=('R',i)
        if bits&(1<<(i-1)):
            seen[b]='prior_record_malformed' if i==7733 else 'prior_record'
    for i,b in enumerate(p,1):
        loc[b]=('P',i)
        if i in parts:
            seen[b]='prior_piece'
        if i in independent:
            seen[b]='prior_tensor'
        if str(i) in heads:
            seen[b]='prior_head'
    verify(len(seen)==22157 and not seen.keys()&STAGE.keys() and STAGE.keys()<=refs.keys(),'verification baseline')
    seen.update(STAGE)
    wire=[]
    for b in sorted(refs):
        path,tip,n=refs[b][0]
        wire.append(pack([b,KIND[kinds[b]],*loc.get(b,('-',0)),seen.get(b,'unverified'),path,tip])+b'\n')
    return b''.join(wire),dict(checked_at_origin=len(seen),unverified_at_origin=len(wire)-len(seen),P=len(p),R=len(r),T_text=len(text),stage_counts=dict(Counter(seen.values())))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ['meta','cache','trees','out']:
        ap.add_argument(name,type=Path)
    ap.add_argument('--repo',type=Path,help='optional complete, trusted local Git object store')
    args=ap.parse_args()
    os.umask(0o077)
    metadata=manifests(args.meta)
    base,fresh=acquire(metadata,args.trees,args.repo)
    refs,report=reconcile(metadata,base,fresh,args.cache)
    wire,stages=derive(refs,metadata)
    h=digest(wire)
    verify(h==LEDGER==metadata['history_batches_9366.json']['ledger'],'ledger '+h)
    report.update(**stages,ledger_sha256=h,ledger_size=len(wire),script_sha256=digest(Path(__file__).read_bytes()))
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/'ledger.jsonl').write_bytes(wire)
    (args.out/'history_rebind.json').write_bytes(json.dumps(report,sort_keys=True,indent=2).encode()+b'\n')
    print(json.dumps(report,sort_keys=True))
if __name__=='__main__':
    main()
