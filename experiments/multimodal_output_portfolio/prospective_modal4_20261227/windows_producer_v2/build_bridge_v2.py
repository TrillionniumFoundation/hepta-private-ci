"""Create a new bridge revision from immutable V1 bytes; no candidate import."""
from pathlib import Path
import ast
import difflib
import hashlib
import json

BASE=Path('/workspace/scratch/29c21622cfa1')
OLD=BASE/'ndu_modal4_prospective_bridge_v1'
NEW=BASE/'ndu_modal4_prospective_bridge_v2'
SOURCE='128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
EXECUTOR='fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
OLD_SOURCE='d0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
OLD_EXECUTOR='a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd'

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw
def one(s,a,b):
    assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)

def main():
    if NEW.exists():raise FileExistsError('Independent bridge v2 root already exists')
    before={p.name:p.read_bytes() for p in (OLD/'source').glob('*.py')}
    assert len(before)==7
    texts={k:v.decode() for k,v in before.items()}
    c=texts['pe_contract.py']
    c=one(c,"PROFILE = 'ndu.modal4.prospective-seven-fixed-forward.v1'","PROFILE = 'ndu.modal4.prospective-seven-fixed-forward.v2'")
    c=one(c,"SOURCE_SHA = '"+OLD_SOURCE+"'","SOURCE_SHA = '"+SOURCE+"'\nORIGINAL_A_SOURCE_SHA = '"+OLD_SOURCE+"'")
    c=one(c,"EXECUTOR_SHA = '"+OLD_EXECUTOR+"'","EXECUTOR_SHA = '"+EXECUTOR+"'\nORIGINAL_A_EXECUTOR_SHA = '"+OLD_EXECUTOR+"'")
    c=one(c,"'schema': 'ndu.modal4.prospective-freeze.v1'","'schema': 'ndu.modal4.prospective-freeze.v2'")
    texts['pe_contract.py']=c
    c=texts['pe_checkpoint.py']
    c=one(c,'TRAINING_LABEL, freeze_metadata, digest, sha, DEVELOPMENT, ORDINALS)',
        'TRAINING_LABEL, freeze_metadata, digest, sha, DEVELOPMENT, ORDINALS,\n    ORIGINAL_A_SOURCE_SHA, ORIGINAL_A_EXECUTOR_SHA)\nimport mm4_recovery as recovery')
    c=one(c,"binding['schema'] != 'ndu.modal4.prospective-checkpoint-input.v1'",
        "binding['schema'] != 'ndu.modal4.prospective-checkpoint-input.v2'")
    c=one(c,"    a_binding = {'schema': 'ndu.modal4.stage-a-readonly-input.v2',\n        'source_manifest_sha256': SOURCE_SHA, 'executor_manifest_sha256': EXECUTOR_SHA,",
        "    compatibility = recovery.source_compatibility(SOURCE_SHA, source_files)\n    old_source_files, old_executor_files = recovery._parents()\n    a_binding = {'schema': 'ndu.modal4.stage-a-readonly-input.v2',\n        'source_manifest_sha256': ORIGINAL_A_SOURCE_SHA, 'executor_manifest_sha256': ORIGINAL_A_EXECUTOR_SHA,")
    c=one(c,'prior = admit_stage_a(a_binding, source_sha=SOURCE_SHA, executor_sha=EXECUTOR_SHA,\n        source_files=source_files,',
        'prior = admit_stage_a(a_binding, source_sha=ORIGINAL_A_SOURCE_SHA, executor_sha=ORIGINAL_A_EXECUTOR_SHA,\n        source_files=old_source_files,')
    c=one(c,"'science_archive', 'control_archive', 'training_capture_manifest_sha256'}",
        "'science_archive', 'control_archive', 'training_capture_manifest_sha256', 'recovery_source_bridge'}")
    c=one(c,"root.name != 'first_training_q1'","root.name != 'first_training_recovery_q1'")
    c=one(c,"'ndu-modal4-stage-b-first-29c21622-20261226-v2r1'",
        "'ndu-modal4-stage-b-recovery-first-29c21622-20261226-v2r2'")
    c=one(c,"    result = products['result']; study = result['study']",
        "    result = products['result']; study = result['study']\n    if (b['recovery_source_bridge']['path'] != str(science/'RECOVERY_SOURCE_BRIDGE.json')\n            or study.get('recovery_profile') != 'ndu.modal4.stage-b-recovery.v2r2'\n            or study.get('original_A_source_manifest_sha256') != ORIGINAL_A_SOURCE_SHA\n            or study.get('original_A_executor_manifest_sha256') != ORIGINAL_A_EXECUTOR_SHA\n            or study.get('original_failed_B_remains_FAILED') is not True\n            or study.get('cumulative_named_attempts_including_failed_B') != 3895\n            or study['actual_prior_failed_B']['normal']['job_id'] != recovery.FAILED_JOB):\n        raise ValueError('Explicit successful recovery with the original FAILED attempt preserved')\n    bridge_raw = pinned(b['recovery_source_bridge'], 1 << 20)\n    write(output/'PRIOR_B_RECOVERY_SOURCE_BRIDGE.original.json', bridge_raw)\n    prior = dict(prior, consumer_source_bridge=b['recovery_source_bridge'])\n    recovery.require_consumer_bridge(prior, {'source_manifest_sha256': SOURCE_SHA})")
    c=one(c,"live_A, A_restore = restore_A(prior, source_sha=SOURCE_SHA, output=output)",
        "live_A, A_restore = restore_A(prior, source_sha=ORIGINAL_A_SOURCE_SHA, output=output)")
    c=one(c,"'source_files': source_files, 'executor_files': executor_files,",
        "'source_files': source_files, 'executor_files': executor_files,\n        'original_A_source_manifest_sha256': ORIGINAL_A_SOURCE_SHA,\n        'original_A_executor_manifest_sha256': ORIGINAL_A_EXECUTOR_SHA,\n        'consumer_source_compatibility': compatibility,\n        'original_failed_B_preserved': study['actual_prior_failed_B'],\n        'recovery_source_bridge': b['recovery_source_bridge'],")
    texts['pe_checkpoint.py']=c
    c=texts['export_checkpoint_once.py']
    c=c.replace(OLD_SOURCE,SOURCE).replace(OLD_EXECUTOR,EXECUTOR)
    c=one(c,"'ndu.modal4.prospective-checkpoint.publication.v1'","'ndu.modal4.prospective-checkpoint.publication.v2'")
    c=one(c,"'first_checkpoint_export_v1'","'first_checkpoint_export_v2'")
    c=one(c,"'ndu.modal4.prospective-checkpoint-export.v1'","'ndu.modal4.prospective-checkpoint-export.v2'")
    c=one(c,"            archive = preserve(args.output, Path(str(args.output)+'.original.zip'), 256 << 20)",
        "            archive = preserve(args.output, Path(str(args.output)+'.original.zip'), 256 << 20)\n            # preserve() retains failures as a returned dict; no exception is required.\n            # The full original return goes outside the already sealed archive.\n            save(Path(str(args.output)+'.ARCHIVE_RETURN.original.json'), archive)\n            if (type(archive) is not dict or archive.get('preservation_passed') is not True\n                    or archive.get('errors') != []\n                    or archive.get('full_member_sha_and_eof_crc_checked') is not True\n                    or type(archive.get('archive_record')) is not dict\n                    or type(archive.get('verification')) is not dict):\n                raise RuntimeError('Complete original archive preservation/readback did not pass')")
    texts['export_checkpoint_once.py']=c
    for name,text in texts.items():
        ast.parse(text,filename=name);compile(text,name,'exec');save(NEW/'source'/name,text.encode())
    for name in ('SEVEN_VIDEO_METADATA.json',):
        save(NEW/'metadata'/name,(OLD/'metadata'/name).read_bytes())
    diff=''.join(''.join(difflib.unified_diff(before[k].decode().splitlines(True),texts[k].splitlines(True),
        fromfile='v1/source/'+k,tofile='v2/source/'+k)) for k in sorted(texts) if before[k]!=texts[k].encode())
    save(NEW/'MINIMAL_V1_TO_V2.patch',diff.encode())
    report={'schema':'ndu.modal4.prospective-bridge-revision.static.v2','candidate_imports':0,
        'new_B_results_or_target_media_reads':0,'AST_compile_only':7,
        'preserved_V1':'HOLD: ignored preserve() failure return',
        'changed':[k for k in sorted(texts) if before[k]!=texts[k].encode()],
        'unchanged':[k for k in sorted(texts) if before[k]==texts[k].encode()],
        'files':{k:{'old':pin(before[k]),'new':pin(texts[k].encode())} for k in sorted(texts)},
        'new_B_source_manifest_sha256':SOURCE,'new_B_executor_manifest_sha256':EXECUTOR,
        'actual_B_success_and_checkpoint_unknown':True}
    save(NEW/'STATIC_DELTA.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({'root':str(NEW),'AST':7,'changed':report['changed'],'candidate_imports':0}))

if __name__=='__main__':main()
