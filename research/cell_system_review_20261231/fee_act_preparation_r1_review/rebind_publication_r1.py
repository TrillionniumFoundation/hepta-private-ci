"""Create a distinct publication binding from the exact reviewed ACT R1 capsule.

Only the actual trigger parent and the explicitly reviewed complete commit path
set may change. No candidate/control import, process, network, CI or Git mutation.
"""
import argparse
import base64
import difflib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

MANIFEST_SHA='71f89a4d3e772297d1d193616b379047f4bf2cb4b7cccc5aae50d938e5721707'
WORKFLOW_SHA='7b9ec4c576a3ad7b382954368fed6ae827e06e480d094fd2c03333b7b5787d98'
PREFIX='research/cell_system_review_20261231/fee_act_production_preparation_r1'
WORKFLOW='.github/workflows/hepta-fee-act-production-preparation-r1.yml'

def need(value,message):
    if not value:raise ValueError(message)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def git(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()

def strict(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,'duplicate JSON key');out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def read(path,cap=16<<20):
    path=Path(path);before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_size<=cap,'bounded ordinary input')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    def key(s):return s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns
    with os.fdopen(fd,'rb') as stream:
        need(key(os.fstat(stream.fileno()))==key(before),'opened exact input')
        raw=stream.read(cap+1)
        need(len(raw)==before.st_size and key(os.fstat(stream.fileno()))==key(before),'exact EOF and stable fd')
    need(key(path.lstat())==key(before),'stable original input path')
    return raw

def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())

def namespace(root):
    names=[]
    for here,dirs,files in os.walk(root,followlinks=False):
        for n in dirs:need(stat.S_ISDIR((Path(here)/n).lstat().st_mode),'ordinary input directory')
        for n in files:
            path=Path(here)/n;need(stat.S_ISREG(path.lstat().st_mode),'ordinary input member')
            names.append(path.relative_to(root).as_posix())
    return set(names)

def canonical_path(value):
    need(type(value) is str and value and '\\' not in value and '\0' not in value,'explicit path text')
    p=PurePosixPath(value)
    need(not p.is_absolute() and p.as_posix()==value and not any(n in ('','.','..') for n in p.parts),'canonical relative Git path')
    return value

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--frozen-root',required=True)
    ap.add_argument('--parent',required=True)
    ap.add_argument('--changed-paths',required=True)
    ap.add_argument('--output',required=True)
    args=ap.parse_args()
    need(len(args.parent)==40 and all(c in '0123456789abcdef' for c in args.parent),'exact observed40-hex parent')
    frozen=Path(args.frozen_root).resolve(strict=True);capsule=frozen/'capsule'
    output=Path(args.output).absolute();need(not output.exists(),'create-only new publication revision')
    need(not output.is_relative_to(frozen) and not frozen.is_relative_to(output),'separate input/output trees')
    old_manifest_raw=read(capsule/'CAPSULE_MANIFEST.json',2<<20)
    need(pin(old_manifest_raw)['sha256']==MANIFEST_SHA,'exact root-reviewed R1 manifest')
    old_manifest=strict(old_manifest_raw);need(len(old_manifest['files'])==77,'reviewed77')
    need(namespace(capsule)==set(old_manifest['files'])|{'CAPSULE_MANIFEST.json'},'complete exact original namespace')
    original={name:read(capsule/canonical_path(name)) for name in old_manifest['files']}
    need(all(pin(raw)==old_manifest['files'][name] for name,raw in original.items()),'all77 original payloads exact')
    old_workflow=read(frozen/'workflow.yml');need(pin(old_workflow)['sha256']==WORKFLOW_SHA,'exact reviewed R1 workflow')
    need(old_workflow.count(PREFIX.encode())==3 and b'fee_act_production_preparation_r0' not in old_workflow,
         'three exact new capsule namespace references in workflow')
    changed_raw=read(args.changed_paths,2<<20);changed=strict(changed_raw)
    need(type(changed) is list and len(changed)==len(set(changed)) and 79<=len(changed)<=2000,'complete unique reviewed publication path list')
    changed=[canonical_path(n) for n in changed]
    act_paths={PREFIX+'/'+n for n in original}|{PREFIX+'/CAPSULE_MANIFEST.json',WORKFLOW}
    need(act_paths.issubset(set(changed)),'all79 ACT files in the actual combined commit')
    need({n for n in changed if n.startswith(PREFIX+'/')}==act_paths-{WORKFLOW},'no undeclared extra ACT capsule paths')
    protocol=strict(original['PROTOCOL.json']);binding=strict(original['BINDING.json'])
    old_parent=binding['trigger_parent_commit']
    need(protocol['source_parent_binding']['trigger_parent_commit']==old_parent,'original two parent fields agree')
    protocol['source_parent_binding']['trigger_parent_commit']=args.parent
    updated=dict(original);updated['PROTOCOL.json']=encoded(protocol)
    binding['trigger_parent_commit']=args.parent
    binding['trigger_changed_paths']=sorted(changed)
    binding['protocol']=pin(updated['PROTOCOL.json']);updated['BINDING.json']=encoded(binding)
    need({k for k in original if original[k]!=updated[k]}<={'PROTOCOL.json','BINDING.json'},'only two payloads may change')
    inverse_protocol=strict(updated['PROTOCOL.json']);inverse_protocol['source_parent_binding']['trigger_parent_commit']=old_parent
    need(encoded(inverse_protocol)==original['PROTOCOL.json'],'protocol exact inverse')
    inverse_binding=strict(updated['BINDING.json']);old_binding=strict(original['BINDING.json'])
    for k in ('trigger_parent_commit','trigger_changed_paths','protocol'):inverse_binding[k]=old_binding[k]
    need(encoded(inverse_binding)==original['BINDING.json'],'binding exact inverse')
    manifest={'schema':old_manifest['schema'],'files':{n:pin(raw) for n,raw in sorted(updated.items())}}
    manifest_raw=encoded(manifest);msha=pin(manifest_raw)['sha256']
    need(old_workflow.count(MANIFEST_SHA.encode())==1,'single exact manifest literal')
    workflow=old_workflow.replace(MANIFEST_SHA.encode(),msha.encode())
    need(workflow.replace(msha.encode(),MANIFEST_SHA.encode())==old_workflow,'workflow only manifest literal')
    need(not any('FAILURE' in Path(n).name.upper() for n in updated),'collector namespace unchanged')
    output.mkdir(mode=0o700)
    for name,raw in sorted(updated.items()):write(output/'frozen/capsule'/name,raw)
    write(output/'frozen/capsule/CAPSULE_MANIFEST.json',manifest_raw)
    write(output/'frozen/workflow.yml',workflow)
    write(output/'EXPECTED_COMBINED_COMMIT_PATHS.json',encoded(sorted(changed)))
    mapped={PREFIX+'/'+n:b for n,b in updated.items()};mapped[PREFIX+'/CAPSULE_MANIFEST.json']=manifest_raw;mapped[WORKFLOW]=workflow
    rows=[]
    for n,b in sorted(mapped.items()):
        try:content=b.decode('utf-8');encoding='utf-8'
        except UnicodeDecodeError:content=base64.b64encode(b).decode();encoding='base64'
        rows.append({'path':n,'mode':'100644',**pin(b),'git_blob':git(b),'encoding':encoding,'content':content})
    transport=encoded({'schema':'hepta.act-production-preparation.frozen-transport.r1',
        'trigger_parent_commit':args.parent,'production_parent_commit':binding['production_parent_commit'],
        'capsule_manifest_sha256':msha,'files':rows})
    write(output/'FROZEN_TRANSPORT_R1.json',transport)
    delta=[]
    for name in ('PROTOCOL.json','BINDING.json'):
        delta.extend(difflib.unified_diff(original[name].decode().splitlines(True),updated[name].decode().splitlines(True),fromfile='reviewed-r1/'+name,tofile='publication-binding/'+name))
    delta.extend(difflib.unified_diff(old_manifest_raw.decode().splitlines(True),manifest_raw.decode().splitlines(True),fromfile='reviewed-r1/CAPSULE_MANIFEST.json',tofile='publication-binding/CAPSULE_MANIFEST.json'))
    delta.extend(difflib.unified_diff(old_workflow.decode().splitlines(True),workflow.decode().splitlines(True),fromfile='reviewed-r1/workflow.yml',tofile='publication-binding/workflow.yml'))
    write(output/'PUBLICATION_BINDING_ONLY.patch',''.join(delta).encode())
    review={'schema':'hepta.act-preparation.publication-rebind.r1','status':'passed-static-only',
        'input_manifest':pin(old_manifest_raw),'input_workflow':pin(old_workflow),'old_trigger_parent':old_parent,
        'new_trigger_parent':args.parent,'production_parent_unchanged':binding['production_parent_commit'],
        'all75_other_payloads_byte_identical':all(original[n]==updated[n] for n in original if n not in ('PROTOCOL.json','BINDING.json')),
        'protocol_inverse_exact':True,'binding_inverse_exact':True,'workflow_inverse_exact':True,
        'all_control_source_numerical_source_inputs_harness_limits_unchanged':True,
        'explicit_complete_commit_paths_input':pin(changed_raw),'complete_commit_path_count':len(changed),
        'ACT_paths':79,'other_exact_paths':sorted(set(changed)-act_paths),
        'actual_CAS_and_original_run_remain_root_authority':True,'candidate_or_CI_dispatches':0,
        'manifest':pin(manifest_raw)|{'git_blob':git(manifest_raw)},'workflow':pin(workflow)|{'git_blob':git(workflow)},
        'transport':pin(transport)|{'git_blob':git(transport)}}
    write(output/'PUBLICATION_BINDING_STATIC_READBACK_R1.json',encoded(review))
    delivery={'schema':'hepta.act-production-preparation.delivery.r1','status':'publication-rebound-awaiting-root-exact-CAS',
        'repository':'TrillionniumFoundation/hepta-private-ci','trigger_parent_commit':args.parent,
        'capsule_prefix':PREFIX,'workflow_path':WORKFLOW,'marker':binding['sole_marker'],
        'capsule_manifest':review['manifest'],'workflow':review['workflow'],'transport':review['transport'],
        'files':[{k:r[k] for k in ('path','mode','bytes','sha256','git_blob','encoding')} for r in rows],
        'complete_combined_commit_paths':sorted(changed),'source_or_limits_changes':0,'CI_dispatches':0,
        'publication_binding_static_readback':pin(encoded(review))|{'git_blob':git(encoded(review))}}
    write(output/'DELIVERY_R1.json',encoded(delivery))
    write(output/'rebind_publication_r1.py',read(__file__))
    all_files={n:read(output/n,16<<20) for n in sorted(namespace(output))}
    archive_manifest=encoded({'schema':'hepta.private-complete-custody.r0','files':{n:pin(b) for n,b in all_files.items()}})
    archive=output/'Hepta_ACT_Preparation_R1_Publication_Binding_Private.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n,b in all_files.items():z.writestr(n,b)
        z.writestr('MANIFEST.json',archive_manifest)
    with archive.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        need(z.testzip() is None and len(z.infolist())==len(set(z.namelist()))==len(all_files)+1,'complete rebound archive')
        for n,b in all_files.items():need(z.read(n)==b,'full archive readback')
    for directory in sorted([p for p in output.rglob('*') if p.is_dir()]+[output],key=lambda p:len(p.parts),reverse=True):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    print(json.dumps({'status':'static-publication-binding-only','output':str(output),
        'delivery':pin(encoded(delivery))|{'git_blob':git(encoded(delivery))},'transport':review['transport'],
        'manifest':review['manifest'],'workflow':review['workflow'],'archive':pin(read(archive))|{'path':str(archive)},
        'actual_CI_dispatches':0}))

if __name__=='__main__':main()
