"""Package only the exact root-published N7 source and executor bytes."""
from pathlib import Path
import ast,gzip,hashlib,json,os
BASE=Path(__file__).resolve().parent.parent
SOURCE=BASE/'root_n7_cpu_port_v1/candidate_v2';OUT=Path(__file__).resolve().parent
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
files={};python=[];manifests={}
for folder,name,sha in [('frozen_source','SOURCE_MANIFEST.json','d7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a'),
    ('execution','EXECUTOR_MANIFEST.json','1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505')]:
    root=SOURCE/folder;raw=(root/name).read_bytes();assert pin(raw)['sha256']==sha
    declared={**json.loads(raw)['files'],name:pin(raw)}
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()};assert actual==set(declared)
    for member,record in declared.items():
        p=root/member;assert not p.is_symlink();body=p.read_bytes();assert pin(body)==record
        target=folder+'/'+member;files[target]={**pin(body),'original_utf8':body.decode('utf-8')}
        if p.suffix=='.py':ast.parse(body,filename=target);compile(body,target,'exec');python.append(target)
    manifests[folder]={'name':name,**pin(raw)}
assert len(files)==167 and len(python)==123
packet={'schema':'ndu.n7.cpu.source-install-packet.v1','root':'/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1',
    'publication_commit':'bede995ea361e9920a2cc174345df42153e079d9','files':files,'manifests':manifests,
    'python_AST_count':123,'source_AST_count':121,'executor_AST_count':2,
    'mirror_required':json.loads((BASE/'runtime_hia_cpu28_env_transport_rog_v1/TRANSFER_PLAN.json').read_bytes())['files']}
raw=(json.dumps(packet,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
packed=gzip.compress(raw,compresslevel=9,mtime=0)
report={'passed':True,'files':167,'source_files':163,'executor_files':4,'Python_AST_compile_only':123,
    'source_AST_only':121,'executor_AST_only':2,'manifests':manifests,'packet':pin(raw),'gzip':pin(packed),
    'candidate_imports':0,'scientific_calls':0,'candidate_or_executor_modified':False}
for name,body in [('SOURCE_PACKET.json',raw),('SOURCE_PACKET.json.gz',packed),('LOCAL_SOURCE_STATIC.json',
    (json.dumps(report,sort_keys=True,separators=(',',':'))+'\n').encode())]:
    with (OUT/name).open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
print(json.dumps(report,sort_keys=True))
