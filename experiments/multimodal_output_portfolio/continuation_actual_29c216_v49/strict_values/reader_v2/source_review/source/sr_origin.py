"""Actual normal, source postimages, selected provenance and custody checks."""
from pathlib import Path
import json
import sys
import sr_contract as C
from sr_io import parse, pin, encoded, relative, absolute
from sr_words import need
from sr_normal import complete, producer


def no_science_imports():
    forbidden=('numpy','torch','strict_n2','literal58','extract_callbacks','gc_engine',
               'modal_finite_table','lower_terminal','h2_engine','sympy','mpmath')
    need(not any(n==p or n.startswith(p+'.') for n in sys.modules for p in forbidden),
         'No mathematical producer, model, codec, target or scientific runtime import')


def own_source(files,root,wanted,save_name):
    root=absolute(root);raw=files.read(root/'SOURCE_MANIFEST.json',2<<20)
    need(pin(raw)['sha256']==wanted,'Exact independent saved-reader source manifest')
    mf=parse(raw);members={};total=len(raw)
    need(type(mf['files']) is list and 1<=len(mf['files'])<=128,'Finite exact source namespace')
    for row in mf['files']:
        files.budget.check();need(set(row)=={'path','bytes','sha256'},'Source whole-byte descriptor')
        name=row['path'];relative(name);need(name not in members,'Unique source path')
        data=files.read(root/name,4<<20);d=pin(data)
        need(d=={k:row[k] for k in ('bytes','sha256')},'Every complete source original: '+name)
        members[name]=d;total+=len(data);need(total<=8<<20,'Fixed own-source byte cap')
    py={p.relative_to(root).as_posix() for p in root.rglob('*.py')}
    need(py=={n for n in members if n.endswith('.py')},'No undeclared Python import source')
    value={'source_manifest_sha256':wanted,'members':members,'bytes':total}
    files.json(save_name,value);no_science_imports();return value


def producer_source(archive,check):
    names=archive.by_sha.get(C.PRODUCER_SHA,())
    need(len(names)>=1,'Original producer manifest retained in the actual archive')
    raw=archive.member(names[0]);mf=parse(raw);expected={}
    for row in mf['files']:
        relative(row['path']);need(row['path'] not in expected,'Unique producer source path')
        expected[row['path']]={k:row[k] for k in ('bytes','sha256')}
    before_raw=archive.member('SOURCE_BEFORE.json');after_raw=archive.member('SOURCE_AFTER.json')
    before=parse(before_raw)
    check('producer.complete_pinned_source_before_after',before_raw==after_raw
      and before=={'source_manifest_sha256':C.PRODUCER_SHA,'members':expected,
                    'bytes':len(raw)+sum(x['bytes'] for x in expected.values())})
    return before


def origin(archive,source,raws,binding_raw,receipt_raw,check):
    normal=producer(raws,receipt_raw,binding_raw,check)
    own=producer_source(archive,check);binding=parse(binding_raw)
    check('producer.actual_binding_preserved',pin(archive.original(pin(binding_raw)))==pin(binding_raw)
      and set(binding)=={'schema','source_manifest_sha256','kernel_manifest_sha256','point','root_review'}
      and binding['schema']=='ndu.samepoint58.strict-literal-Q192.v1.input'
      and binding['source_manifest_sha256']==C.PRODUCER_SHA and binding['kernel_manifest_sha256']==C.KERNEL_SHA
      and binding['point']['job_id']==C.POINT_JOB)
    outer_req=archive.value('REQUEST.json')
    check('producer.original_arguments',outer_req=={'source_sha':C.PRODUCER_SHA,
      'binding':str(C.PRODUCER/'BINDING.json'),'binding_sha':pin(binding_raw)['sha256'],
      'output':str(C.PRODUCER_OUTPUT)})
    review=parse(archive.original(binding['root_review']));unsigned={k:v for k,v in binding.items() if k!='root_review'}
    check('producer.original_root_math_authorization',review=={
      'schema':'ndu.samepoint58.strict-literal-Q192.v1.root-review','source_manifest_sha256':C.PRODUCER_SHA,
      'input_identity':pin(encoded(unsigned))['sha256'],'source_math_reviewed':True,
      'new_interval_execution_authorized':True,'one_original_point_only':True,'changes_old_acceptance_or_models':False})
    p=archive.value('PROCESS.json')
    check('producer.complete_process_not_timeout',p['error'] is None and p['closing_errors']==[]
      and p['passed_before_archive'] is True and p['work_expired'] is False and p['math_records']==136
      and p['math_record_bytes']==sum(archive.pins['math/%04d.original'%i]['bytes'] for i in range(136))
      and normal['receipt']['elapsed_seconds']<=720)
    mapping=archive.value('generated/LITERAL_SOURCE_MAP.json',no_float=True);a=mapping['admission']
    check('point.exact_original_binding_and_normal_descriptors',a['normal_input_descriptors']==binding['point']['normal']
      and a['binding']==binding['point']['binding'] and a['point_output_root']==binding['point']['output_root']
      and a['normal']['job_id']==C.POINT_JOB and a['normal']['stderr_profile'] is None
      and a['point_current_source']['source_manifest_sha256']==C.POINT_SHA
      and a['actual_original_F_admission_inherited_from_point_root_review'] is True
      and a['independent_repeat_of_F_archives'] is False)
    oldraws={k:archive.original(d) for k,d in binding['point']['normal'].items()}
    oldreq,_,_,_,streams=complete(*(oldraws[k] for k in ('request','start','status','logs')),
                                 C.POINT_JOB,check,'point.normal')
    oldreceipt_raw=archive.original(a['receipt']);oldreceipt=parse(oldreceipt_raw)
    # Original 58b6 prints default JSON; gh_io writes indent=2. Preserve both originals.
    oldstdout_expected=(json.dumps(oldreceipt,sort_keys=True,allow_nan=False)+'\n').encode('utf-8')
    oldfile_expected=(json.dumps(oldreceipt,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('ascii')
    check('point.original_receipt_complete_normal',streams['stdout']==oldstdout_expected
      and oldreceipt_raw==oldfile_expected and streams['stderr']==b''
      and oldreceipt['passed'] is True and oldreceipt['error'] is None and oldreceipt['preservation_errors']==[]
      and oldreceipt['automatic_retry'] is False and oldreceipt['model_updates']==0
      and oldreceipt['archive']==dict(source.readback['archive_scope']['archive'],passed=True)
      and oldreceipt['archive']['sha256']==C.POINT_ARCHIVE_SHA
      and oldreceipt['archive']['bytes']==99597944 and oldreceipt['archive']['member_count']==16775)
    oldbinding=parse(source.member('BINDING.original.json'));oldrequest=parse(source.member('REQUEST.json'))
    check('point.normal_request_actual_source_and_input',oldreq==a['normal']['request']
      and {k:pin(v) for k,v in oldraws.items()}==a['normal']['originals']
      and oldrequest['source_sha']==oldbinding['source_manifest_sha256']==C.POINT_SHA
      and oldrequest['binding_sha']==pin(source.member('BINDING.original.json'))['sha256']==source.run_identity
      and source.member('BINDING.original.json')==archive.original(binding['point']['binding'])
      and oldrequest['binding']==binding['point']['binding']['path']
      and oldrequest['output']==binding['point']['output_root']
      and oldreq['args']==['-I','-B','-u',oldrequest['root']+'/source/run_point_once.py',
         '--root',oldrequest['root'],'--source-sha',C.POINT_SHA,'--binding',oldrequest['binding'],
         '--binding-sha',source.run_identity,'--output',oldrequest['output']])
    r=parse(source.member('ROOT_REVIEW.original.json'))
    flags=('source_review_passed','both_actual_F_normals_archives_and_originals_admitted',
      'actual_provider_source_and_environment_admitted','actual_native_worker_compatibility_admitted',
      'new_current_environment_resources_admitted','same_key_attempts_reconciled',
      'old_exposed_three_exports_after_new72_authorized')
    check('point.original_root_decisions_are_not_new_independent_F_admission',all(r[k] is True for k in flags)
      and r['source_manifest_sha256']==C.POINT_SHA and r['global_first_run_assertion'] is None
      and r['new_targets_authorized'] is False and pin(source.member('ROOT_REVIEW.original.json'))['sha256']==mapping['root_review_sha256'])
    before=parse(source.member('SOURCE_BEFORE.json'));after=parse(source.member('SOURCE_AFTER.json'))
    oldprocess=parse(source.member('PROCESS.json'));close=parse(source.member('RETENTION_CLOSE.json'))
    check('point.original_success_and_retention_close',before==after and oldprocess['error'] is None
      and oldprocess['preservation_errors']==[] and oldprocess['passed_before_archive'] is True
      and oldprocess['native_complete'] is True and oldprocess['work_expired'] is False
      and close['full_readback']['passed'] is True
      and {k:close['index'][k] for k in ('bytes','sha256')}==source.members['evidence/INDEX.json'])
    rb=source.readback
    check('selected_readback_exact_generated_pins',
      {k:rb['mapping'][k] for k in ('bytes','sha256')}==archive.pins['generated/LITERAL_SOURCE_MAP.json']
      and {k:rb['strict_input'][k] for k in ('bytes','sha256')}==archive.pins['generated/STRICT_INPUT.original.json']
      and pin(archive.original(rb['callback_graphs']))=={k:rb['callback_graphs'][k] for k in ('bytes','sha256')})
    literal_report=parse(archive.original(mapping['this_pass_selected_readback']))
    check('selected_literal_source_report',literal_report['passed'] is True
      and literal_report['complete_selected_graphs']==rb['selected_graphs']
      and literal_report['point_run_identity']==source.run_identity
      and literal_report['all_declared_literal_source_relations_completed'] is True
      and literal_report['all_unselected_graphs_decoded'] is False and literal_report['new_math_or_model_calls']==0)
    check('all_original_71_callback_graphs_present',sum(x['entry']['label']=='gc.native_callback' for x in rb['selected_graphs'])==71)
    return {'producer_job':C.JOB,'producer_source_manifest_sha256':C.PRODUCER_SHA,
      'point_job':C.POINT_JOB,'point_source_manifest_sha256':C.POINT_SHA,
      'producer_normal_pins':normal['original_pins'],'old_point_normal_pins':{k:pin(v) for k,v in oldraws.items()},
      'complete_producer_source_postimages':own,'old_F_and_whole_point_admission_inherited':True,
      'old_whole_point_archive_rehashed_here':False,'new_target_or_generation_calls':0}
