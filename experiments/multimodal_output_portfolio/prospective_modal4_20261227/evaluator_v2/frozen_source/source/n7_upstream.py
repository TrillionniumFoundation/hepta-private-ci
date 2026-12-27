"""Join actual window/GPU provenance and staged public words, without targets."""
from pathlib import Path
import importlib
import sys
from pp_io import (external,read,parse,pin,normal,require_archive,verify_archive,
    verify_expanded,source,file_pin,save,relative)
from pe_contract import EPISODES,PARTICIPANTS,PROFILE,digest
from pe_public import preparation_plan,admit
from n7_artifacts import argument
from n7_contract import WINDOW_SOURCE


def window_collect(binding,freeze,*,dependency_root):
    fields={'original_root','staged_root','job_id','normal_key','normal_originals',
        'receipt','archive','result','transport_receipt'}
    if type(binding) is not dict or set(binding)!=fields:raise ValueError('Actual complete collected-window transport')
    original=Path(binding['original_root']);local=Path(binding['staged_root'])
    proof=normal(binding['normal_originals'],expected_job=binding['job_id'],expected_key=binding['normal_key'])
    args=proof['request']['args']
    if (proof['request']['host']!='desktop' or argument(args,'--phase')!='collect'
            or argument(args,'--source-manifest')!=WINDOW_SOURCE
            or argument(args,'--output')!=str(original)):
        raise ValueError('Actual frozen desktop collect job; no codec replay on ROG')
    transport=parse(external(binding['transport_receipt'],1<<20))
    if (transport['schema']!='ndu.modal4.n7.public-window-transport.v2'
            or transport['original_root']!=str(original) or transport['staged_root']!=str(local)
            or transport['source_host']!='desktop' or transport['destination_host']!='rog'
            or transport['whole_archive']!=binding['archive']
            or transport['accepted_normal_originals']!=binding['normal_originals']
            or transport['private_target_bodies_transferred']!=0):
        raise ValueError('Original-byte public-only transport and complete control provenance')
    expected={'receipt':Path(str(local)+'.RECEIPT.json'),'archive':Path(str(local)+'.original.zip'),
        'result':local/'RESULT.json'}
    if any(binding[k]['path']!=str(p) for k,p in expected.items()):raise ValueError('Exact staged original products')
    receipt=parse(external(binding['receipt'],2<<20));archive=require_archive(receipt['archive'])
    if (receipt['passed'] is not True or receipt['error'] is not None or receipt['phase']!='collect'
            or receipt['source_manifest_sha256']!=WINDOW_SOURCE
            or archive['archive_record']!={k:binding['archive'][k] for k in ('bytes','sha256')}):
        raise ValueError('Successful collected public archive, not seven unadmitted fragments')
    verify_archive(binding['archive']['path'],archive['archive_record'],archive['members'],cap=16<<20)
    expanded=verify_expanded(local,archive['members'],cap=16<<20)
    result=parse(external(binding['result'],16<<20));process=parse(read(local/'PROCESS.json',1<<20))
    after=parse(read(local/'SOURCE_AFTER.json',1<<20));files=source(dependency_root,WINDOW_SOURCE)
    if (process['status']!='PASSED' or process['error'] is not None or process['finalization_errors']
            or after!={'source_manifest_sha256':WINDOW_SOURCE,'files':files,'unchanged':True}
            or result['schema']!='ndu.modal4.prospective-seven-window-readback.v2'
            or result['passed'] is not True or result['model_freeze_identity']!=freeze['identity']
            or result['all7_original_windows_complete'] is not True
            or result['observed_files']!=28 or result['private_payloads_verified']!=28
            or result['all_model_decode_score_native_calls']!=0 or len(result['checks'])!=7):
        raise ValueError('Actual all-seven producer readback under the same frozen model')
    manifests={}
    for key in ('public_manifest','gpu_input_manifest'):
        rec=result[key];raw=read(local/rec['name'],1<<20,rec)
        if archive['members'].get(rec['name'])!=pin(raw):raise ValueError('Public manifest inside exact collected archive')
        manifests[key]=(parse(raw),{'path':str(local/rec['name']),**pin(raw)})
    public,public_pin=manifests['public_manifest'];gpu,gpu_pin=manifests['gpu_input_manifest']
    if (public['schema']!='ndu.modal4.prospective-observed-seven.v2'
            or public['model_freeze_identity']!=freeze['identity']
            or tuple(public['episodes'])!=EPISODES or tuple(public['participants'])!=PARTICIPANTS
            or public['observed_files']!=28 or public['independent_participant_clusters']!=2
            or public['target_descriptor_body_or_paths_in_public_export'] is not False
            or gpu['schema']!='ndu.modal4.prospective-gpu-input-seven.v2'
            or gpu['model_freeze_identity']!=freeze['identity'] or gpu['expected_encoder_pairs']!=28
            or gpu['private_descriptor_or_target_content_or_paths_present'] is not False
            or {k:gpu['source_public_manifest'][k] for k in ('bytes','sha256')}!={k:public_pin[k] for k in ('bytes','sha256')}):
        raise ValueError('Exact public-only observed/GPU manifests and participant units')
    return public,gpu,{'normal':proof,'archive':binding['archive'],'expanded':expanded,
        'original_root':str(original),'staged_root':str(local),'result':binding['result'],
        'public_manifest':public_pin,'gpu_input_manifest':gpu_pin,
        'selection':result['selection'],'source_after':after}


def gpu_admit(binding,*,source_root,output,expected_lock):
    """The separately reviewed GPU admission is pinned in this source closure."""
    port=parse(read(Path(source_root)/'GPU_ADMISSION_PORT.json',1<<20))
    if (port['schema']!='ndu.modal4.n7.gpu-admission-port.v2' or port['frozen'] is not True
            or port['function']!='admit_encoder' or not port['files']):
        raise ValueError('Real frozen GPU source interface is required; pending templates cannot run')
    root=Path(source_root)/'dependencies/gpu'
    for name,rec in port['files'].items():
        p=relative(root,name)
        if file_pin(p,4<<20)!=rec:raise ValueError('Exact complete GPU admission source')
    for name in port['import_paths']:
        p=root if name=='.' else relative(root,name)
        if not p.is_dir():raise ValueError('Frozen GPU readonly import path')
        sys.path.insert(0,str(p))
    module=importlib.import_module(port['module'])
    if Path(module.__file__).resolve()!=root/port['entry_member']:
        raise ValueError('No replaced or already-imported alternative admission module')
    from n7_encoder_lock import actual_lock,bind_saved_execution
    lock,lock_proof=actual_lock(expected_lock,port=port,source_root=source_root)
    # This is an explicit read-only decoder source relocation. No original
    # normal, cloud request, science binding, input, result or word is edited.
    reader_binding=dict(binding,reader_source_root=str(root/'science'))
    relocation=save(Path(output).parent/'GPU_READ_ONLY_READER_LOCATION.json',{
        'original_reader_source_root':binding['reader_source_root'],
        'current_reader_source_root':reader_binding['reader_source_root'],
        'reader_sources':binding['reader_sources'],
        'only_changed_invocation_field':'reader_source_root',
        'original_actual_binding_retained_unchanged':True,
        'new_model_or_encoder_calls':0})
    saved_lock=bind_saved_execution(reader_binding,lock,port=port,source_root=source_root)
    returned=getattr(module,port['function'])(reader_binding,str(output))
    original_return=save(Path(output).parent/'GPU_ADMISSION_RETURN.original.json',returned)
    if returned['source_manifest_sha256']!=port['source_manifest_sha256']:
        raise ValueError('Actual GPU run belongs to the exact predeclared encoder source')
    return dict(returned,preselection_encoder_lock_admission=lock_proof,
        saved_execution_lock_admission=saved_lock,read_only_reader_relocation=relocation,
        actual_admission_return=original_return)


def admit_upstream(binding,freeze,*,source_root,output):
    required={'preparation_plan','plan_pins','window_collect','selection_normal_originals',
        'selection_publication','gpu_actual','staged_rows','public_transfer_receipt'}
    if type(binding) is not dict or set(binding)!=required:raise ValueError('Complete public-source and encoder admission')
    output=Path(output);output.mkdir(parents=False,exist_ok=False)
    pins=binding['plan_pins'];plan=preparation_plan(freeze,**pins)
    if plan!=binding['preparation_plan']:raise ValueError('Same predeclared window/encoder plan')
    for value in pins.values():external(value,4<<20)
    public,gpu,window=window_collect(binding['window_collect'],freeze,
        dependency_root=Path(source_root)/'dependencies/window')
    selection=window['selection']['normal'];sel=normal(binding['selection_normal_originals'],
        expected_job=selection['job_id'],expected_key=selection['request']['idempotency_key'])
    pubraw=external(binding['selection_publication'],1<<20);publication=parse(pubraw)
    if (sel['originals']!=selection['originals'] or sel['request']!=selection['request']
            or argument(sel['request']['args'],'--publication-sha256')!=pin(pubraw)['sha256']
            or publication['prospective_plan_identity']!=plan['identity']
            or publication['prospective_encoder_lock']!=pins['encoder_lock_pin']):
        raise ValueError('Actual selector command bound the model/plan/encoder lock before selection')
    encoded=gpu_admit(binding['gpu_actual'],source_root=source_root,output=output/'GPU_ADMISSION',
        expected_lock=pins['encoder_lock_pin'])
    if (encoded['schema']!='ndu.modal4.gpu-encoder-admission.v1' or encoded['passed'] is not True
            or encoded['model_freeze_identity']!=freeze['identity'] or len(encoded['rows'])!=7
            or {k:encoded['input_manifest'][k] for k in ('bytes','sha256')}!=
               {k:window['gpu_input_manifest'][k] for k in ('bytes','sha256')}
            or {k:encoded['source_public_manifest'][k] for k in ('bytes','sha256')}!=
               {k:window['public_manifest'][k] for k in ('bytes','sha256')}):
        raise ValueError('The original28 successful GPU pairs belong to this exact public cohort')
    transfer=parse(external(binding['public_transfer_receipt'],2<<20));rows=binding['staged_rows']
    if (transfer['schema']!='ndu.modal4.n7.public-staging.v2' or transfer['model_freeze_identity']!=freeze['identity']
            or transfer['accepted_rows']!=rows or transfer['original_window_manifest']!=window['public_manifest']
            or transfer['accepted_distinct_files']!=56 or transfer['private_body_files']!=0 or len(rows)!=7):
        raise ValueError('Actual staged28 observed plus28 original F32 pairs, without private bodies')
    for i,(row,original,vector) in enumerate(zip(rows,public['rows'],encoded['rows'])):
        identity_keys=('episode_id','participant_id','source_asset_identity','window_identity','public_producer_identity')
        if (any(row[k]!=original[k] or vector[k]!=original[k] for k in identity_keys)
                or (row['episode_id'],row['participant_id'])!=(EPISODES[i],PARTICIPANTS[i])
                or row['private_descriptor_commitment']!=original['private_descriptor_commitment']
                or len(row['observed'])!=4 or len(row['embeddings'])!=4):
            raise ValueError('No video/window/observation substitution across hosts')
        for m,(obs,emb,old,vec) in enumerate(zip(row['observed'],row['embeddings'],original['observed'],vector['embeddings'])):
            if ({k:obs[k] for k in ('bytes','sha256')}!={k:old[k] for k in ('bytes','sha256')}
                    or emb['mode']!=m or emb['input_sha256']!=obs['sha256']
                    or any(emb[k]!=vec[k] for k in ('mode','input_sha256','raw_f32_sha256','unit_f32_sha256'))
                    or {k:emb['file'][k] for k in ('bytes','sha256')}!={k:vec['file'][k] for k in ('bytes','sha256')}):
                raise ValueError('Exact original public input and raw/unit F32 words, not renormalized vectors')
            external(obs,65536);external(emb['file'],6144)
    audit={'schema':'ndu.modal4.prospective-public-producer-admission.v1','passed':True,
        'model_freeze_identity':freeze['identity'],'preparation_plan_identity':plan['identity'],'episodes':EPISODES,
        'public_rows':rows,'normal_exit0_complete':True,'all_archives_sha_crc_eof':True,
        'sources_after_unchanged':True,'model_and_plan_published_before_new_public_preparation':True,
        'encoder_lock_matches_plan':True,'private_supervision_excluded_from_generator':True,
        'window':window,'gpu':encoded,'transfer':transfer,
        'operator_window_and_historical_CSV_exposure_not_erased':True}
    audit_pin=save(output/'UPSTREAM_ADMISSION.json',audit)
    public_binding={'schema':'ndu.modal4.prospective-public-input.v1','profile':PROFILE,
        'preparation_plan_identity':plan['identity'],'model_freeze_identity':freeze['identity'],
        'upstream_audit':audit_pin,'rows':rows,'target_bodies_present_in_public_binding':False}
    admitted=admit(public_binding,freeze,plan,upstream_audit_raw=external(audit_pin,16<<20))
    return admitted,public_binding,plan,{'audit':audit_pin,'window':window,'gpu_admission_schema':encoded['schema']}
