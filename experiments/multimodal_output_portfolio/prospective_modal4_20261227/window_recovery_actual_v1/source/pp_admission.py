"""Actual normal/archive/source gates for the new prospective preparation."""
from pathlib import Path
from pp_io import external,read,pin,parse,file_pin,verify_archive,verify_expanded,require_archive,normal,source
from pp_contract import freeze,sha


def admit_export(binding):
    required={'root','job_id','normal_key','normal_originals','source_manifest_sha256',
        'published_commit','result','receipt','archive','model_freeze','staged_root','transport_receipt'}
    if type(binding) is not dict or set(binding)!=required:
        raise ValueError('Complete real checkpoint exporter, not an approval boolean')
    sha(binding['source_manifest_sha256'])
    proof=normal(binding['normal_originals'],expected_job=binding['job_id'],expected_key=binding['normal_key'])
    original_root=Path(binding['root']);root=Path(binding['staged_root']);request=proof['request']
    if (not original_root.is_absolute() or not root.is_absolute()
            or request['args'][request['args'].index('--output')+1]!=str(original_root)
            or request['args'][request['args'].index('--published-commit')+1]!=binding['published_commit']
            or request['args'][request['args'].index('--source-manifest')+1]!=binding['source_manifest_sha256']):
        raise ValueError('Actual checkpoint export command and publication')
    transport=None
    if root!=original_root:
        transport=parse(external(binding['transport_receipt'],1<<20))
        if (transport['schema']!='ndu.modal4.checkpoint-export-transport.v1'
                or transport['source_host']!='rog' or transport['destination_host']!='desktop'
                or transport['original_root']!=str(original_root) or transport['staged_root']!=str(root)
                or transport['whole_original_archive_identity']!={k:binding['archive'][k] for k in ('bytes','sha256')}
                or transport['accepted_local_receipt']!=binding['receipt']
                or transport['accepted_normal_originals']!=binding['normal_originals']
                or transport['no_model_replay_or_reserved_input_reads'] is not True):
            raise ValueError('Explicit original-byte cross-host transport, not a remote Path read')
    elif binding['transport_receipt'] is not None:
        raise ValueError('No fictitious cross-host receipt for an unchanged local root')
    paths={'result':root/'EXPORT_RESULT.json','receipt':Path(str(root)+'.RECEIPT.json'),
        'archive':Path(str(root)+'.original.zip'),'model_freeze':root/'MODEL_FREEZE.proposed.json'}
    if any(binding[k]['path']!=str(p) for k,p in paths.items()):raise ValueError('Exact exporter products')
    receipt=parse(external(binding['receipt'],2<<20));archive=require_archive(receipt['archive'])
    if receipt['passed'] is not True or receipt['error'] is not None:
        raise ValueError('The exporter including archive must have actually passed')
    if archive['archive_record']!={k:binding['archive'][k] for k in ('bytes','sha256')}:
        raise ValueError('Checkpoint whole archive identity')
    manifest_raw=read(root/'FILE_MANIFEST.json',8<<20);manifest=parse(manifest_raw)
    if (set(manifest)!={'files','inventory_errors'} or manifest['inventory_errors']
            or archive['verification']['manifest']!=pin(manifest_raw)):
        raise ValueError('Inherited complete exporter archive manifest and no inventory errors')
    members=dict(manifest['files'],**{'FILE_MANIFEST.json':pin(manifest_raw)})
    verify_archive(binding['archive']['path'],archive['archive_record'],members,cap=256<<20)
    expanded=verify_expanded(root,members,cap=256<<20)
    result=parse(external(binding['result'],16<<20));frozen=freeze(parse(external(binding['model_freeze'],16<<20)))
    if (result['passed'] is not True or result['model_freeze']!=frozen
            or result['new_model_native_solver_targets']!=0
            or result['reserved_public_or_private_data_accesses']!=0
            or result['automatic_scientific_followup'] is not False):
        raise ValueError('Actual frozen checkpoint, no prospective evaluation performed')
    for k in ('result','model_freeze'):
        rel=Path(binding[k]['path']).relative_to(root).as_posix()
        if members.get(rel)!={x:binding[k][x] for x in ('bytes','sha256')}:
            raise ValueError('Checkpoint original is inside the complete admitted archive')
    cp=frozen['value']['checkpoint']
    cp_name=Path(cp['path']).relative_to(original_root).as_posix()
    if (members.get(cp_name)!={k:cp[k] for k in ('bytes','sha256')}
            or file_pin(root/cp_name,16<<20)!={k:cp[k] for k in ('bytes','sha256')}):
        raise ValueError('Actual complete checkpoint words, without numerical restoration')
    return frozen,{'schema':'ndu.modal4.prospective-checkpoint-prerequisite.v2',
        'normal':proof,'archive':binding['archive'],'expanded':expanded,'model_freeze':binding['model_freeze'],
        'checkpoint':{k:cp[k] for k in ('path','bytes','sha256')},
        'local_checkpoint_path':str(root/cp_name),'original_export_root':str(original_root),
        'staged_export_root':str(root),'actual_transport_receipt':transport,
        'new_model_native_solver_target_source_calls':0,
        'already_retained_development_archive_bytes_read_for_integrity':True}


def admit_phase(binding,*,source_sha,phase,ordinal=None):
    from recovery_lineage import inherited_phase
    source_root,source_sha=inherited_phase(binding,phase,source_sha)
    required={'root','job_id','normal_key','normal_originals','result','receipt','archive'}
    if type(binding) is not dict or set(binding)!=required:raise ValueError('Complete actual preparation phase')
    root=Path(binding['root']);proof=normal(binding['normal_originals'],
        expected_job=binding['job_id'],expected_key=binding['normal_key'])
    request=proof['request'];args=request['args']
    if (args[args.index('--phase')+1]!=phase or args[args.index('--source-manifest')+1]!=source_sha
            or args[args.index('--output')+1]!=str(root)
            or (ordinal is not None and args[args.index('--ordinal')+1]!=str(ordinal))):
        raise ValueError('This frozen normal phase and exact ordinal')
    if (binding['result']['path']!=str(root/'RESULT.json')
            or binding['receipt']['path']!=str(Path(str(root)+'.RECEIPT.json'))
            or binding['archive']['path']!=str(Path(str(root)+'.original.zip'))):
        raise ValueError('Exact complete preparation products')
    receipt=parse(external(binding['receipt'],8<<20));archive=require_archive(receipt['archive'])
    if (receipt['passed'] is not True or receipt['error'] is not None
            or receipt['source_manifest_sha256']!=source_sha or receipt['phase']!=phase
            or receipt['ordinal']!=ordinal
            or archive['archive_record']!={k:binding['archive'][k] for k in ('bytes','sha256')}):
        raise ValueError('Actual whole phase including archive succeeded')
    verify_archive(binding['archive']['path'],archive['archive_record'],archive['members'],cap=256<<20)
    expanded=verify_expanded(root,archive['members'],cap=256<<20)
    process=parse(read(root/'PROCESS.json',8<<20));after=parse(read(root/'SOURCE_AFTER.json',1<<20))
    result_raw=external(binding['result'],16<<20)
    if (process['status']!='PASSED' or process['error'] is not None or process['finalization_errors']
            or after['source_manifest_sha256']!=source_sha or after['unchanged'] is not True
            or after['files']!=source(source_root,source_sha)
            or archive['members'].get('RESULT.json')!=pin(result_raw)):
        raise ValueError('Successful actual process, source-after and archived complete result')
    return parse(result_raw),{'normal':proof,'receipt':binding['receipt'],'archive':binding['archive'],
        'root':str(root),'source_manifest_sha256':source_sha,'phase':phase,'ordinal':ordinal,
        'all_member_SHA_CRC_EOF':True,'expanded':expanded,'source_after':after}
