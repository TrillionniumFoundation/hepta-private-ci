"""Local-only extraction from already collected original files and job receipts."""
import ast
import base64
import hashlib
import json
import lzma
import re
from pathlib import Path

D=Path(__file__).resolve().parent
PREFIX='trillionnium/crates/trnm-data-availability/src/cell/'
BATCH=PREFIX+'version_retention/tests/shard_plan_capacity.rs'
DISC=PREFIX+'discovery/'
JOBS={'rog':'s181wal','desktop':'s181dwal'}


def need(ok,why):
    if not ok:
        raise ValueError(why)


def get(file):
    return json.loads(file.read_bytes())


def raw(file):
    return json.loads(lzma.decompress(base64.b64decode(file.read_bytes().strip(),validate=True)))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def one(pattern,text):
    hits=re.findall(pattern,text,re.M)
    need(len(hits)==1,pattern)
    return hits[0]


def source(s):
    need(sha((s/'native176/SHA256SUMS').read_bytes())=='7ecd13079b6599942ad1bad4cca78f9b80f95821776a1619983ae5f796030d3f','176 evidence')
    need(sha((s/'proof177/SHA256SUMS').read_bytes())=='d8c289c758ac6c9e02e50b2d9b8055ae705624d058db0e82c9278ebebed8b68a','177 evidence')
    a=raw(s/'proof177/inputs.xz64')
    b=raw(s/'native176/source.xz64')
    idx=a['index']
    del idx[PREFIX+'version_retention']
    idx.update({k:v for k,v in b['index'].items() if k.startswith(PREFIX+'version_retention/')})
    records={}
    for key in ['resume174','busy176']:
        pub=get(s/(key+'-published.json'))
        (name,h),=pub['files']
        need(name==BATCH and pub['after']==pub['dest'],'publication')
        records[key]=pub
    idx[BATCH]=['100644',records['resume174']['files'][0][1],1]
    names=a['raw']
    del names['candidate']
    names[DISC+'directory_deadline_tests.rs']=(s/'disc137/directory_deadline_tests.rs').read_text()
    names['formatted']=(s/'journal181/formatted.rs').read_text()
    names['draft']=(s/'journal181/directory.rs').read_text()
    patch=(s/'journal181/scratch.patch').read_text()
    origins=(s/'proof177/verify.py').read_text()
    current=(D/'probe.py').read_text()
    for start,end in [('def need(','P=\'trillionnium/'),('NAMES=[','FILES={'),('def exchanges(','def paired('),
                      ('def stats(','def compare('),('def table(','def assess(')]:
        need(origins[origins.index(start):origins.index(end)] in current,'probe reuse')
    return dict(index=idx,raw=names,journal_patch=patch,tests_patch=a['trace_patch'],release=records)


def run(s,tag,src):
    job=tag+'-'+JOBS[tag]
    launcher=(s/'journal181'/(tag+'.py')).read_bytes()
    worker=(s/'runs'/(job+'.py')).read_bytes()
    need(worker.endswith(launcher),'launcher')
    status=get(s/'logs'/(job+'-succeeded.json'))
    need(status['job_id']==(s/'runs'/(job+'.job')).read_text().strip(),'received matching run')
    code=launcher.decode()
    patch=ast.literal_eval(one(r'^patch=(.+)\.encode\(\)',code))
    need(patch==src['journal_patch']+src['tests_patch'],'same probe and journal patch')
    text=status['output']
    roots=re.findall(r'^tree (\w+) 5694 36222$',text,re.M)
    tree,blob,digest=one(r'^tree-candidate (\w+) (\w+) (\w+)$',text)
    fn,h,m,length=one(r'^ready first (\S+) (\w+) (\w+) (\d+)$',text)
    terminal,final=one(r'^terminal (\d+) (\w+)\s*$',text)
    gates={}
    for gate in ['first-dev','first-rustfmt','first-format','staged-first','build-first','first-lint']:
        rc,n,g=one('^'+gate+r' (\d+) (\d+) (\w+) ',text)
        gates[gate]=[int(rc),int(n),g]
    calls=[dict(label=label,rc=int(rc),sha256=sh)for label,rc,sh in re.findall(r'^run ((?:wal|delete)-test-\d+) (\d+) (\w+) ',text,re.M)]
    controls=[l.strip()for l in code.splitlines()if l.startswith(('os.nice','def lock():','args=','lib=[',' cmd=[str(path)',' execute(\'build-',
       'os.environ[\'TRNM_TRACE', 'for i,n in enumerate(names):',' for arm in','  os.environ[\'TC_LAB','  codes.append','execute(label+\'-lint'))]
    return dict(outer_exit=status['exit'],state=status['state'],terminal=int(terminal),final=final,roots=roots,blob=blob,tree=tree,
       digest=digest,executable=fn,binary=h,roster=m,size=int(length),calls=calls,controls=controls,stages=gates,
       codes=json.loads(one('^codes (.+)$',text)),selected=int(one(r'^selected (\d+)$',text)),patch_sha256=sha(patch.encode()),
       launcher_sha256=sha(launcher),worker_sha256=sha(worker),output_sha256=sha(text.encode()))


def capture(s,targets):
    src=source(s)
    return src,{t:run(s,t,src)for t in targets}
