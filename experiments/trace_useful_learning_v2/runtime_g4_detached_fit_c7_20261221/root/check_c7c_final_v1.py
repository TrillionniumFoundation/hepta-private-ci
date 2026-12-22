"""Independent original bytes, source identities, gate and formatter review."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, subprocess, tarfile, time
import xml.etree.ElementTree as ET
START=time.perf_counter()
BASE=Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1')
P=BASE/'delivery-v1'
SOURCE=BASE/'source'
OUT=Path('/private/tmp/hepta-c7c-root-check-d01ae8c518bc-v1')
OUT.mkdir(exist_ok=False)
JOBS=Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')
def need(ok,message):
    if not ok: raise RuntimeError(message)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pin(path,digest):
    raw=path.read_bytes();need(sha(raw)==digest,'changed: '+str(path));return raw
def tree_digest(entries):
    root={}
    for item in entries:
        path=PurePosixPath(item['path'])
        need(not path.is_absolute() and '..' not in path.parts,'unsafe source path')
        node=root
        for part in path.parts[:-1]:
            node=node.setdefault(part,{})
            need(isinstance(node,dict),'file-directory collision')
        need(path.name not in node,'duplicate source path')
        node[path.name]=(item['mode'],item['blob'])
    def digest(node):
        records=[]
        for name,value in sorted(node.items(),key=lambda kv:kv[0].encode()+(b'/' if isinstance(kv[1],dict) else b'')):
            mode,oid=('40000',digest(value)) if isinstance(value,dict) else value
            records.append(mode.encode()+b' '+name.encode()+b'\0'+bytes.fromhex(oid))
        raw=b''.join(records)
        return hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    return digest(root)
manifest_raw=pin(P/'MANIFEST.json','ab8eb5bdf4094cbbed6b55a1eb346d75719d76b001a3bf8c6ded55d52d6d7b01')
manifest=json.loads(manifest_raw)
members={x['path']:x for x in manifest['files']}
need(len(members)==len(manifest['files'])==234,'package count')
paths=set()
for p in P.rglob('*'):
    need(not p.is_symlink(),'package symlink')
    if p.is_file():paths.add(p.relative_to(P).as_posix())
need(paths==set(members)|{'MANIFEST.json'},'package membership')
for name,item in members.items():
    q=PurePosixPath(name)
    need(not q.is_absolute() and '..' not in q.parts,'unsafe package path')
    need(len(pin(P/name,item['sha256']))==item['bytes'],'package length')
archive=BASE/'c7c-detached-g4-fit-final-v1.tar.gz'
raw=pin(archive,'055539897b3053a0878e6ba4f4c8e80766d037fab0271dd5c48aa7692c21d4d6')
need(len(raw)==10617117,'archive size')
with tarfile.open(archive,'r:gz') as tar:
    entries=tar.getmembers()
    need(len(entries)==333 and sum(x.isdir() for x in entries)==98,'archive counts')
    seen=set()
    for item in entries:
        p=PurePosixPath(item.name)
        need(not p.is_absolute() and '..' not in p.parts and p.parts[0]=='c7c-detached-g4-fit-final-v1','archive path')
        need(item.isdir() or item.isfile(),'archive special entry')
        if item.isdir():continue
        name=PurePosixPath(*p.parts[1:]).as_posix()
        need(name in paths and name not in seen,'duplicate or unknown archive member')
        seen.add(name)
        need(tar.extractfile(item).read()==(P/name).read_bytes(),'archive bytes')
    need(seen==paths and len(seen)==235,'archive coverage')
documents=[]
for name in ['inherited-history/c7a/baseline/BASELINE_FULL_SOURCE_MANIFEST.json','baseline/BASELINE_FULL_SOURCE_MANIFEST.json','gate-attempt1/FULL_SOURCE_MANIFEST.json','final-source-v2/FULL_SOURCE_MANIFEST.json']:
    d=json.loads((P/name).read_bytes())
    need(tree_digest(d['files'])==d['tree'],'whole tree: '+name)
    code=[dict(x,path=x['path'][9:]) for x in d['files'] if x['path'].startswith('codex-rs/')]
    need(tree_digest(code)==d['codex_tree'],'code tree: '+name)
    need(len(d['files'])==d['count'] and sum(x['bytes'] for x in d['files'])==d['bytes'],'source totals')
    documents.append(d)
base,combined,tested,final=documents
B,T,F=[{x['path']:x for x in d['files']} for d in [base,tested,final]]
freeze=json.loads((P/'final-source-v2/FREEZE.json').read_bytes())
need(base['tree']=='978a4f1e6a9b3b2cfeb49ce4326472493fb66f04' and base['codex_tree']=='41ad1330a70f779c4076d122af4e04ab439872fb','C6 identity')
need(final['tree']==freeze['final_tree']=='ce11cfc0fa46c9d997969c9e2a14ae081cfb6aa1' and final['codex_tree']==freeze['final_codex_tree']=='586a6dcace5e36fe877adb8c8a649fb1c49b9364','final identity')
need(tested['tree']==freeze['tested_tree']=='78df3b5822e940f13915b94207893fc962990307','tested identity')
need(len(F)==13645 and final['bytes']==216411840,'final totals')
changed=sorted(p for p in set(B)|set(F) if B.get(p)!=F.get(p))
need(changed==sorted(x['path'] for x in freeze['files']) and len(changed)==21,'direct scope')
for name,item in F.items():
    p=SOURCE/name
    raw=os.readlink(p).encode() if item['mode']=='120000' else p.read_bytes()
    need(len(raw)==item['bytes'] and sha(raw)==item['sha256'] and blob(raw)==item['blob'],'actual source: '+name)
    if item['mode']!='120000':
        need(not p.is_symlink() and ('100755' if p.stat().st_mode&0o111 else '100644')==item['mode'],'source mode')
for name in changed:
    need((P/'final-source-v2/after'/name).read_bytes()==(SOURCE/name).read_bytes(),'install bytes')
fmt=json.loads((P/'postprocess-v1/FORMAT_RESULT.json').read_bytes())
changes={x['path']:x for x in fmt['changes']}
need(len(changes)==10 and sorted(p for p in F if F[p]!=T[p])==sorted(changes),'only formatter changes')
fix=json.loads((P/'postprocess-v1/FIX_RESULT.json').read_bytes())
need(len(fix['changes'])==1 and fix['changes'][0]['path']=='codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs','fix scope')
unrelated=fix['changes'][0]['path']
need(T[unrelated]==F[unrelated]==B[unrelated],'unrelated fix restored')
formatter=Path('/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin/rustfmt')
config=SOURCE/'codex-rs/rustfmt.toml'
if not config.is_file():config=SOURCE/'codex-rs/.rustfmt.toml'
reproduced=[]
for name,item in changes.items():
    raw=pin(P/'postprocess-v1/before-format'/name,item['before_sha256'])
    need(sha(raw)==T[name]['sha256'],'format input equals tested source')
    dest=OUT/'reformatted'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
    r=subprocess.run([str(formatter),'--edition','2024','--config','imports_granularity=Item,skip_children=true','--config-path',str(config),'--',str(dest)],capture_output=True,timeout=30)
    need(r.returncode==0 and dest.read_bytes()==(SOURCE/name).read_bytes(),'formatter reproduction: '+name)
    reproduced.append({'path':name,'sha256':sha(dest.read_bytes()),'stderr':r.stderr.decode()})
# Patch writes stay in the review's own index/object database.
repo=OUT/'check.git'
subprocess.run(['/usr/bin/git','init','--bare',str(repo)],check=True,capture_output=True)
env=dict(os.environ)
env.update(GIT_DIR=str(repo),GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0',GIT_ALTERNATE_OBJECT_DIRECTORIES=str(SOURCE/'.git/objects')+':'+freeze['object_source_alternate'])
def git(args,index):
    e=dict(env,GIT_INDEX_FILE=str(index))
    r=subprocess.run(['/usr/bin/git']+args,env=e,capture_output=True,timeout=90)
    need(r.returncode==0,repr((args,r.returncode,r.stderr.decode(errors='replace'))))
    return r.stdout.decode().strip()
patches=[]
for i,item in enumerate(freeze['patches']):
    patch=P/'final-source-v2'/item['path']
    need(len(pin(patch,item['sha256']))==item['bytes'],'patch pin')
    index=OUT/('patch-%d.index'%i)
    git(['read-tree',item['base_tree']],index)
    git(['apply','--check','--cached',str(patch)],index)
    git(['apply','--cached',str(patch)],index)
    rebuilt=git(['write-tree'],index)
    need(rebuilt==final['tree'],'patch rebuilt tree')
    patches.append({'patch':item['path'],'base_tree':item['base_tree'],'rebuilt_tree':rebuilt})
gate=json.loads((P/'gate-attempt1/RESULT.json').read_bytes())
start=json.loads((P/'gate-attempt1/START.json').read_bytes())
need(gate['exit_code']==0 and gate['source_changes']==[] and gate['functional_pass'],'gate result')
need(start['tree']==tested['tree'] and start['source_manifest_sha256']==sha((P/'gate-attempt1/FULL_SOURCE_MANIFEST.json').read_bytes()),'gate source')
log=pin(P/'gate-attempt1/gate.log',gate['log_sha256']).decode()
clean=re.sub(r'\x1b\[[0-9;]*m','',log)
pattern=re.compile(r'^\s*PASS\s+\[\s*([0-9.]+)s\]\s+\([^)]*\)\s+(\S+)\s+(\S+)\s*$',re.M)
passes={(binary,name):seconds for seconds,binary,name in pattern.findall(clean)}
need(len(passes)==102 and not re.search(r'^\s*(?:TRY\s+\d+\s+)?FAIL\s+\[',clean,re.M),'normal log cases')
need(re.search(r'Summary\s+\[\s*136\.233s\]\s+102 tests run: 102 passed, 4 skipped',clean),'summary')
run_id=re.search(r'Nextest run ID ([0-9a-f-]+)',clean).group(1)
xml_raw=pin(P/'gate-attempt1/NATIVE_JUNIT.xml',gate['junit']['sha256'])
xml=ET.fromstring(xml_raw);cases=xml.findall('.//testcase')
need(xml.attrib['uuid']==run_id=='48b2816a-4b43-4801-820f-0d5f2fffbae9' and len(cases)==102,'JUnit identity')
need({(x.attrib['classname'],x.attrib['name']) for x in cases}==set(passes),'XML/log cases')
need(all(not x.findall('failure') and not x.findall('error') and not x.findall('skipped') for x in cases),'native pass')
case_record=json.loads((P/'gate-attempt1/TEST_CASES.json').read_bytes())
names={name for _,name in passes}
need(len(case_record['new_c7c_names'])==7 and len(case_record['same_run_c7b_names'])==6 and set(case_record['new_c7c_names']+case_record['same_run_c7b_names'])<=names,'thirteen new cases')
authorities=[]
for label,job in [('gate','1a29d360915-d253-95e2'),('fix','1a29d4b56d8-d253-97d6'),('fmt','1a29d529997-d253-9866')]:
    raw=(JOBS/job/'exit.json').read_bytes();d=json.loads(raw)
    need(d['exit_code']==0 and not d.get('timed_out') and not d.get('cancelled'),'authority: '+label)
    authorities.append({'label':label,'job':job,'exit_code':0,'exit_sha256':sha(raw)})
links=[]
for target in re.findall(r'\]\(([^)]+)\)',(P/'README.md').read_text()):
    if '://' not in target and not target.startswith('#'):
        name=target.split('#')[0];need(name in paths,'broken report link: '+name);links.append(name)
result={'schema':'hepta.c7c.root-final-review.v1','status':'passed','package_files':len(paths),'package_manifest_sha256':sha(manifest_raw),'archive_sha256':sha(archive.read_bytes()),'archive_exact_member_bytes':True,'reconstructed_manifests':len(documents),'actual_source_count':len(F),'actual_source_bytes':final['bytes'],'tested_tree':tested['tree'],'final_tree':final['tree'],'final_codex_tree':final['codex_tree'],'direct_install_paths':changed,'actual_rustfmt_reproductions':reproduced,'unrelated_fix_restored':True,'independent_patch_applications':patches,'gate_authorities':authorities,'single_normal_passed':102,'nextest_skipped_helpers':4,'native_xml_skipped':0,'new_c7b_completed':6,'new_c7c_completed':7,'native_junit_sha256':sha(xml_raw),'run_uuid':run_id,'command_wall_seconds':gate['wall_seconds'],'nextest_seconds':136.233,'report_links_checked':links,'functional_reruns':0,'training_runs':0,'script_sha256':sha(Path(__file__).read_bytes()),'wall_seconds':time.perf_counter()-START}
(OUT/'ROOT_C7C_FINAL_REVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ['actual_rustfmt_reproductions','direct_install_paths']},indent=2))
