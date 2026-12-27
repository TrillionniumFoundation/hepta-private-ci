"""V2 source assembly: originals, metadata, AST/compile only; no candidate import."""
from pathlib import Path
import argparse
import ast
import difflib
import hashlib
import json
import os
import zipfile

OLD_SHA = '04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b'
PROFILE = 'ndu.mm4.hard-lower.paired-once.v2'
BASE = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
LOWER = '2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def keep(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    sync_dir(path.parent)
    if path.read_bytes() != raw: raise OSError('Full source readback')
    return pin(raw)


def save(path, value, *, replace_unfrozen=False):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + '\n').encode()
    if replace_unfrozen:
        with path.open('wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        sync_dir(path.parent)
        if path.read_bytes() != raw: raise OSError('Unfrozen source metadata readback')
        return pin(raw)
    return keep(path, raw)


def unwrap(value):
    if type(value) is not dict or value.get('isError') is True:
        raise ValueError('Original tool envelope')
    texts = [x['text'] for x in value['content'] if x.get('type') == 'text']
    if len(texts) != 1: raise ValueError('One original tool JSON text')
    return json.loads(texts[0])


def normal_metadata(root):
    rows = []
    declarations = [('joint_normal', label, 'tool-envelope') for label in ('TRAINING', 'READBACK')]
    declarations += [('direct_normal', label, 'tool-envelope') for label in ('TRAINING', 'READBACK')]
    declarations += [('lower_pure_actual', 'NORMAL', 'flat-json')]
    for folder, label, representation in declarations:
        suffix = '_001.original.json' if representation == 'tool-envelope' else '.original.json'
        sp = root/'provenance'/folder/(label+'_STATUS'+suffix)
        lp = root/'provenance'/folder/(label+'_LOGS'+suffix)
        sr, lr = sp.read_bytes(), lp.read_bytes()
        s, l = json.loads(sr), json.loads(lr)
        if representation == 'tool-envelope': s, l = unwrap(s), unwrap(l)
        else:
            if any(any(k in x for k in ('content','structuredContent','isError')) for x in (s,l)):
                raise ValueError('Pinned flat originals remain flat')
        checks = {'same_job':s['job_id']==l['job_id'],
            'success':s['state']=='succeeded' and s['exit_code']==0,
            'complete':s['output_complete'] is True and s['output_durable'] is True,
            'no_retry':s['automatic_retry'] is False and s['timed_out'] is False and s['cancelled'] is False}
        streams = {}
        for name in ('stdout','stderr'):
            stream=l[name];raw=bytes.fromhex(stream['bytes_hex'])
            checks[name] = (stream['offset']==0 and stream['next_offset']==len(raw) and stream['size']==len(raw)
                and stream['eof'] is True and stream['text'].encode()==raw
                and s['log_bytes'][name]=={'seen':len(raw),'stored':len(raw)}
                and s['log_synced'][name] is True and s['log_truncated'][name] is False
                and s['log_errors'][name] is None)
            streams[name]=pin(raw)
        if not all(checks.values()): raise ValueError('Actual retained normal metadata differs')
        rows.append({'folder':folder,'label':label,'representation':representation,'job_id':s['job_id'],
            'status':pin(sr),'logs':pin(lr),'streams':streams,'checks':checks})
    return {'schema':'ndu.mm4.hard-lower.normal-representation-metadata.v2','rows':rows,
        'candidate_normal_function_calls':0,'scientific_or_remote_calls':0,
        'scope':'Standard-library read of five existing originals, not a new normal qualification'}


def literal(node):
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.LShift):return literal(node.left)<<literal(node.right)
    return ast.literal_eval(node)


def main(a):
    root,old,canonical=Path(a.root),Path(a.old),Path(a.canonical)
    if (root/'SOURCE_MANIFEST.json').exists() or (root/'SOURCE_ONLY.zip').exists():
        raise ValueError('Freeze once; preserve any previous attempt')
    omraw=(old/'SOURCE_MANIFEST.json').read_bytes()
    if pin(omraw)['sha256']!=OLD_SHA:raise ValueError('Original V1 MF')
    old_files=json.loads(omraw)['files']
    for name,wanted in old_files.items():
        if pin((old/name).read_bytes())!=wanted:raise ValueError('V1 original changed: '+name)
    peer=Path(a.peer)
    for name in ('HANDOFF.json','REVIEW.json','REVIEW_ZH.md','INDEX.json','COMPLETE_PEER.zip'):
        raw=(peer/name).read_bytes();keep(root/'provenance/paired_v1/peer'/name,raw)
    if pin((peer/'HANDOFF.json').read_bytes()) != {'bytes':2331,'sha256':'3bfa353f390c137c1fadfa1d40c6a1b3b6cdbbcb45a693b560834dfba3841330'}:
        raise ValueError('Formal V1 HOLD original')
    metadata=normal_metadata(root)
    save(root/'metadata/NORMAL_REPRESENTATION_METADATA_CHECK.json',metadata)
    tree=ast.parse((root/'source/hl_contract.py').read_bytes())
    constants={n.targets[0].id:literal(n.value) for n in tree.body
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
    old_tree=ast.parse((old/'source/hl_contract.py').read_bytes())
    previous={n.targets[0].id:literal(n.value) for n in old_tree.body
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
    for name in previous:
        if name not in ('PROFILE','ROG_ROOT','NORMAL_KEY') and constants[name]!=previous[name]:
            raise ValueError('No mathematical/resource/count literal change: '+name)
    if constants['PROFILE']!=PROFILE or not constants['ROG_ROOT'].endswith('-v2') or not constants['NORMAL_KEY'].endswith('-v2'):
        raise ValueError('Independent V2 profile/root/key')
    proto=json.loads((root/'PROTOCOL.json').read_bytes());oldproto=json.loads((old/'PROTOCOL.json').read_bytes())
    if {k:v for k,v in proto.items() if k!='profile'} != {k:v for k,v in oldproto.items() if k!='profile'}:
        raise ValueError('Original complete scientific protocol unchanged except explicit profile')
    if proto['profile']!=PROFILE:raise ValueError('New protocol profile')
    inherited=[]
    for directory,source in [('dependencies/base',BASE),('dependencies/lower',LOWER)]:
        mraw=(root/directory/'SOURCE_MANIFEST.json').read_bytes()
        if pin(mraw)['sha256']!=source:raise ValueError('Original dependency source')
        for name,wanted in json.loads(mraw)['files'].items():
            if pin((root/directory/name).read_bytes())!=wanted:raise ValueError('Whole original dependency member')
            inherited.append({'name':directory+'/'+name,**wanted})
    syntax=[]
    for path in sorted(root.rglob('*.py')):
        name=path.relative_to(root).as_posix();raw=path.read_bytes();node=ast.parse(raw,filename=name)
        compile(node,name,'exec',dont_inherit=True)
        syntax.append({'name':name,**pin(raw),'AST_compile_only':True})
    save(root/'STATIC_CHECK.json',{'schema':'ndu.mm4.hard-lower.paired-source-check.v2',
        'AST_compile_only':syntax,'old_V1_manifest':pin(omraw),'old_V1_unchanged_all173':True,
        'inherited_base_lower':inherited,'constants_except_profile_root_key_equal':True,
        'complete_math_protocol_except_profile_equal':True,'five_historical_normal_metadata':metadata,
        'candidate_imports':0,'candidate_functions':0,'scientific_runs':0,'H_Git_calls':0,
        'status':'SOURCE_ONLY; independent V2 delta peer pending'},replace_unfrozen=True)
    allowed={'source/hl_io.py','source/hl_retention.py','source/hl_admission.py','source/hl_contract.py',
        'source/run_arm.py','source/finish_arm.py','source/run_pair.py','executor/prepare_install.py',
        'seal_source_only.py','README_ZH.md','ADMISSION_ZH.md','RETENTION_AND_FAILURES_ZH.md',
        'PROTOCOL.json','STATIC_CHECK.json','templates/ROOT_RUN_BINDING.template.json',
        'templates/NORMAL_REQUEST.template.json','templates/SOURCE_INSTALL_REQUEST.template.json'}
    delta=[];unchanged=[];patch=[]
    for name,wanted in old_files.items():
        current=(root/name).read_bytes();actual=pin(current)
        if actual==wanted:unchanged.append({'name':name,**actual})
        else:
            if name not in allowed:raise ValueError('Undeclared original mutation: '+name)
            delta.append({'name':name,'old':wanted,'new':actual})
            patch.extend(difflib.unified_diff((old/name).read_text().splitlines(True),current.decode().splitlines(True),
                fromfile='V1/'+name,tofile='V2/'+name))
    for name in ('source/hl_arm.py','source/hl_cache.py','source/hl_reports.py'):
        if pin((root/name).read_bytes())!=old_files[name]:raise ValueError('Math/target/report module unchanged')
    save(root/'metadata/V2_DELTA_IDENTITIES.json',{'schema':'ndu.mm4.hard-lower.exact-source-delta.v2',
        'old_manifest':pin(omraw),'old_payloads':len(old_files),'changed':delta,'unchanged':unchanged,
        'new_files_are_listed_by_final_manifest':True,'source_semantic_scope':['B01 directory durability','B02 explicit prior normal representation','new V2 identity'],
        'numerical_matrix_fees_target_boundaries_unchanged':True})
    keep(root/'V1_TO_V2.patch',''.join(patch).encode())
    payloads={p.relative_to(root).as_posix():pin(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}
    if len(payloads)+1>512 or sum(x['bytes'] for x in payloads.values())> (8<<20)-(256<<10):raise ValueError('Complete original source cap')
    if any('__pycache__' in Path(n).parts or Path(n).suffix in ('.pyc','.so') for n in payloads):raise ValueError('No compiled candidate')
    mf={'schema':'ndu.mm4.hard-lower.paired-source-manifest.v1','profile':PROFILE,'state':'SOURCE_ONLY_NOT_EXECUTED',
        'files':payloads,'unchanged_base_source_manifest_sha256':BASE,'unchanged_lower_source_manifest_sha256':LOWER,
        'previous_HOLD_source_manifest_sha256':OLD_SHA}
    mp=save(root/'SOURCE_MANIFEST.json',mf);members=dict(payloads);members['SOURCE_MANIFEST.json']=mp
    zp=root/'SOURCE_ONLY.zip'
    with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in sorted(members):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100444<<16
            z.writestr(info,(root/name).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zp.open('rb') as f:os.fsync(f.fileno())
    sync_dir(root)
    with zipfile.ZipFile(zp) as z:
        if z.namelist()!=sorted(members):raise ValueError('Complete source ZIP names')
        for name,wanted in members.items():
            if pin(z.read(name))!=wanted:raise ValueError('Whole source ZIP EOF/CRC/SHA')
    archive=pin(zp.read_bytes());keep(Path(a.persistent_zip),zp.read_bytes())
    handoff={'schema':'ndu.mm4.hard-lower.paired-source-handoff.v2','profile':PROFILE,'status':'FROZEN_SOURCE_ONLY_NOT_EXECUTED',
        'canonical_root':str(canonical),'physical_root':str(root.resolve()),'source_manifest':mp,
        'source_payload_members':len(payloads),'archive_members':len(members),'complete_source_bytes':sum(x['bytes'] for x in members.values()),
        'source_archive':{'path':str(canonical/'SOURCE_ONLY.zip'),**archive},'persistent_source_archive':{'path':a.persistent_zip,**archive},
        'old_V1_HOLD_manifest':pin(omraw),'changed_old_members':len(delta),'unchanged_old_members':len(unchanged),
        'exact_delta':payloads['metadata/V2_DELTA_IDENTITIES.json'],'patch':payloads['V1_TO_V2.patch'],
        'entry':'source/run_pair.py','installer':'executor/prepare_install.py','installer_pin':payloads['executor/prepare_install.py'],
        'AST_compile_only_count':len(syntax),'candidate_imports_functions_scientific_runs':0,
        'fixes':['B01 data+directory sync before durable/verified ACK','B02 explicit original flat/tool format'],
        'success_path_counts':{'Recorder':4732,'hard_payloads':640,'lower_provider':40,'lower_inner':200,'LINEARIZE':32,'VJP':8,'native_nonstderr_callbacks':167},
        'same_before_step_one_over16_independent_Direct_mask15':True,'old_base_lower_shared_direct_sources_unchanged':True,
        'resource_limits':proto['resource_limits'],'remaining_actual_admission':['independent V2 delta peer','root source publication/review','create-only source installation','exact old ROG27 files/environment','actual12GiB disk and3800s/3GiB normal','root sole scientific START'],
        'preflight_attachment':'separate source-only package must bind this new MF; not self authorization',
        'new_target_or_N7_access':0,'actual_results_or_gain':None,'automatic_adoption_or_retry':False}
    hp=save(root/'HANDOFF.json',handoff);keep(Path(a.persistent_handoff),(root/'HANDOFF.json').read_bytes())
    for name in members:(root/name).chmod(0o444)
    print(json.dumps({'handoff':hp,'manifest':mp,'archive':archive,'payloads':len(payloads),'AST':len(syntax),'changed':len(delta),'unchanged':len(unchanged),'science':0},sort_keys=True))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('root','old','canonical','peer','persistent-zip','persistent-handoff'):p.add_argument('--'+key,required=True)
    main(p.parse_args())
