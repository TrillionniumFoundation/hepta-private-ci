"""Independent metadata/ZIP/AST reader. Never imports or calls candidate code."""
from pathlib import Path, PurePosixPath
import ast
import difflib
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
import zipfile

BASE = Path('/workspace/scratch/29c21622cfa1')
OLD = BASE / 'ndu_hard_lower_paired_runner_v1'
NEW = BASE / 'ndu_hard_lower_paired_runner_v2'
OUT = Path(__file__).resolve().parent
OLD_MF = '04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b'
NEW_MF = 'aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
NEW_ZIP = {'bytes':753936,'sha256':'b5aeaf43530d50b18df00fdbf00ca4d8cd210ee5c7eacb1ce57eef661875c4c4'}
FULL_CODE = ('source/hl_io.py', 'source/hl_admission.py', 'source/hl_contract.py',
    'source/hl_retention.py', 'source/run_arm.py', 'source/run_pair.py',
    'source/finish_arm.py', 'executor/prepare_install.py', 'seal_source_only.py')


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+'\n').encode()
    path=OUT/name
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=raw:raise OSError('Independent metadata full readback')
    return pin(raw)


def literal(node):
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.LShift):
        return literal(node.left)<<literal(node.right)
    return ast.literal_eval(node)


def constants(tree):
    return {n.targets[0].id:literal(n.value) for n in tree.body
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}


def unwrap(original, representation):
    value=json.loads(original)
    if representation=='tool-envelope':
        assert type(value) is dict and value.get('isError') is not True
        blocks=[x['text'] for x in value.get('content',()) if x.get('type')=='text']
        assert len(blocks)==1
        return json.loads(blocks[0])
    assert representation=='flat-json'
    assert type(value) is dict and 'job_id' in value
    assert not any(k in value for k in ('content','structuredContent','isError'))
    return value


def normal_originals():
    rows=[]
    declarations=[]
    for arm in ('joint','direct'):
        root=NEW/'provenance'/(arm+'_normal')
        doc=json.loads((root/'ROOT_ADMISSION.json').read_bytes())
        assert len(doc['rows'])==2
        for item in doc['rows']:
            declarations.append((root,item['label'],'tool-envelope',item['job_id'],item))
    declarations.append((NEW/'provenance/lower_pure_actual','NORMAL','flat-json',
        '1a2b9b2e7aa-49c7-1876',None))
    for root,label,form,job,declared in declarations:
        suffix='_001.original.json' if form=='tool-envelope' else '.original.json'
        sp=root/(label+'_STATUS'+suffix);lp=root/(label+'_LOGS'+suffix)
        sb,lb=sp.read_bytes(),lp.read_bytes();s,l=unwrap(sb,form),unwrap(lb,form)
        assert s['job_id']==l['job_id']==job
        assert s['state']=='succeeded' and s['exit_code']==0
        assert s['output_complete'] is True and s['output_durable'] is True
        assert s['timed_out'] is False and s['cancelled'] is False and s['automatic_retry'] is False
        if declared is not None:
            assert pin(sb)=={k:declared['status'][k] for k in ('bytes','sha256')}
            assert pin(lb)=={k:declared['logs'][k] for k in ('bytes','sha256')}
        else:
            wanted=json.loads((root/'PINS.json').read_bytes())
            assert pin(sb)==wanted[sp.name] and pin(lb)==wanted[lp.name]
        streams={}
        for name in ('stdout','stderr'):
            item=l[name];raw=bytes.fromhex(item['bytes_hex'])
            assert item['offset']==0 and item['next_offset']==item['size']==len(raw)
            assert item['eof'] is True and item['text'].encode('utf8')==raw
            assert s['log_bytes'][name]=={'seen':len(raw),'stored':len(raw)}
            assert s['log_synced'][name] is True and s['log_truncated'][name] is False
            assert s['log_errors'][name] is None
            if declared is not None:
                original=(root/(label+'.'+name+'.original')).read_bytes()
                assert original==raw
            streams[name]=pin(raw)
        rows.append({'folder':str(root),'label':label,'declared_representation':form,'job_id':job,
            'status':pin(sb),'logs':pin(lb),'complete_streams':streams})
    assert len(rows)==5
    return rows


def check_metadata():
    old_raw=(OLD/'SOURCE_MANIFEST.json').read_bytes();new_raw=(NEW/'SOURCE_MANIFEST.json').read_bytes()
    assert pin(old_raw)['sha256']==OLD_MF and pin(new_raw)['sha256']==NEW_MF
    old=json.loads(old_raw)['files'];new=json.loads(new_raw)['files']
    assert len(old)==173 and len(new)==186 and set(old)<=set(new)
    old_actual={};new_actual={};trees={};syntax=[]
    for name,wanted in old.items():
        b=(OLD/name).read_bytes();old_actual[name]=pin(b)
        assert old_actual[name]==wanted
    for name,wanted in new.items():
        path=PurePosixPath(name)
        assert not path.is_absolute() and '..' not in path.parts and '\\' not in name and len(name.encode())<=240
        b=(NEW/name).read_bytes();new_actual[name]=pin(b)
        assert new_actual[name]==wanted
        if name.endswith('.py'):
            tree=ast.parse(b,filename=name)
            compile(tree,name,'exec',dont_inherit=True)
            trees[name]=tree;syntax.append({'name':name,**pin(b)})
    assert len(syntax)==93
    changed=[n for n in old if old[n]!=new[n]]
    unchanged=[n for n in old if old[n]==new[n]]
    added=sorted(set(new)-set(old))
    assert len(changed)==17 and len(unchanged)==156 and len(added)==13
    allowed=set(FULL_CODE)|{'ADMISSION_ZH.md','PROTOCOL.json','README_ZH.md',
        'RETENTION_AND_FAILURES_ZH.md','STATIC_CHECK.json','templates/NORMAL_REQUEST.template.json',
        'templates/ROOT_RUN_BINDING.template.json','templates/SOURCE_INSTALL_REQUEST.template.json'}
    assert set(changed)==allowed
    for name in ('source/hl_arm.py','source/hl_cache.py','source/hl_reports.py'):
        assert name in unchanged
    assert all(n in unchanged for n in old if n.startswith('dependencies/'))
    patch=[]
    for name in old:
        if name in changed:
            patch.extend(difflib.unified_diff((OLD/name).read_text().splitlines(True),
                (NEW/name).read_text().splitlines(True),fromfile='V1/'+name,tofile='V2/'+name))
    assert ''.join(patch).encode()==(NEW/'V1_TO_V2.patch').read_bytes()
    authored=json.loads((NEW/'metadata/V2_DELTA_IDENTITIES.json').read_bytes())
    assert {x['name']:x['old'] for x in authored['changed']}=={n:old[n] for n in changed}
    assert {x['name']:x['new'] for x in authored['changed']}=={n:new[n] for n in changed}
    assert {x['name']:{k:x[k] for k in ('bytes','sha256')} for x in authored['unchanged']}=={n:new[n] for n in unchanged}
    oldtree=ast.parse((OLD/'source/hl_contract.py').read_bytes())
    oc,nc=constants(oldtree),constants(trees['source/hl_contract.py'])
    identities={'PROFILE','ROG_ROOT','NORMAL_KEY'}
    assert set(oc)==set(nc)
    assert {k:v for k,v in oc.items() if k not in identities}=={k:v for k,v in nc.items() if k not in identities}
    assert all(oc[k]!=nc[k] and nc[k].endswith('v2') for k in identities)
    of={n.name:ast.dump(n,include_attributes=False) for n in oldtree.body if isinstance(n,ast.FunctionDef)}
    nf={n.name:ast.dump(n,include_attributes=False) for n in trees['source/hl_contract.py'].body if isinstance(n,ast.FunctionDef)}
    assert of==nf
    op=json.loads((OLD/'PROTOCOL.json').read_bytes());np=json.loads((NEW/'PROTOCOL.json').read_bytes())
    assert op['profile']!=np['profile']
    assert {k:v for k,v in op.items() if k!='profile'}=={k:v for k,v in np.items() if k!='profile'}
    h=json.loads((NEW/'HANDOFF.json').read_bytes())
    assert h['resource_limits']==np['resource_limits']
    zip_path=NEW/'SOURCE_ONLY.zip';zb=zip_path.read_bytes()
    assert pin(zb)==NEW_ZIP
    expected=dict(new);expected['SOURCE_MANIFEST.json']=pin(new_raw)
    members=[]
    with zipfile.ZipFile(zip_path) as z:
        assert z.namelist()==sorted(expected) and len(z.namelist())==len(set(z.namelist()))==187
        for info in z.infolist():
            b=z.read(info.filename)
            assert pin(b)==expected[info.filename] and len(b)==info.file_size
            assert b==(NEW/info.filename).read_bytes()
            members.append({'name':info.filename,**pin(b),'CRC32':info.CRC})
    assert sum(x['bytes'] for x in members)==2080356
    assert (BASE/'ndu_hard_lower_paired_runner_v2_SOURCE_ONLY.original.zip').read_bytes()==zb
    oldpeer=BASE/'repo_audit_hard_lower_paired_source_peer_v1'
    for name in ('HANDOFF.json','REVIEW.json','REVIEW_ZH.md','INDEX.json','COMPLETE_PEER.zip'):
        assert (NEW/'provenance/paired_v1/peer'/name).read_bytes()==(oldpeer/name).read_bytes()
    normal_rows=normal_originals()
    save('ORIGINAL_NORMAL_METADATA.json',{'candidate_normal_calls':0,'rows':normal_rows})
    save('SOURCE_DELTA_AND_ARCHIVE.json',{'old_manifest':pin(old_raw),'new_manifest':pin(new_raw),
        'old_files':old_actual,'new_files':new_actual,'changed':changed,'unchanged':unchanged,
        'added':added,'source_archive':NEW_ZIP,'archive_members':members,
        'AST_compile_only':syntax,'limits_and_counts_equal_except_identity':True,
        'complete_protocol_equal_except_profile':True,'candidate_imports_or_calls':0})
    return {'old_payloads':len(old),'new_payloads':len(new),'changed_old':len(changed),
        'unchanged_old':len(unchanged),'added':len(added),'ZIP_members':len(members),
        'ZIP_expanded_bytes':sum(x['bytes'] for x in members),'AST_compile_only':len(syntax),
        'normal_original_pairs':len(normal_rows),'candidate_imports':0,'candidate_calls':0,
        'new_normal_or_scientific_runs':0,'H_or_Git_calls':0}


def main():
    began=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(40,45))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def alarm(_s,_f):raise TimeoutError('Independent metadata reader50s')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(50)
    result=None;error=None
    try:result=check_metadata()
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    output={'schema':'repo-audit.paired-v2.metadata.v1','passed':error is None,
        'scope':'Original bytes, ZIP SHA/CRC/EOF, declared normal metadata, AST only',
        'result':result,'error':error,'elapsed_seconds':time.monotonic()-began,
        'resources':list(resource.getrusage(resource.RUSAGE_SELF))}
    save('METADATA_RESULT.json',output);signal.alarm(0)
    print(json.dumps(output,sort_keys=True),flush=True)
    return 0 if error is None else 1


if __name__=='__main__':raise SystemExit(main())
