#!/usr/bin/env python3
"""Freeze the actually published C20 files and source-closure review. HOST only."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=R/'controller020-integration-r2'
C=R/'controller568766020-r1/controller'


def need(value,message):
    if not value:raise ValueError(message)


def ref(path):
    raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def put(path,value):
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
    with path.open('xb') as out:out.write(raw)
    return ref(path)


def check(pin):
    p=Path(pin['path']);need(not p.is_symlink() and p.is_file(),'regular input required')
    actual=ref(p);need(all(actual[k]==pin[k] for k in ('path','bytes','sha256')),'bound source changed: '+str(p))
    return actual


def main():
    need(Path(__file__).resolve().parent==D,'fixed preparation root required')
    b=json.loads((C/'BINDING.json').read_text());delivery=json.loads((C/'DELIVERY.json').read_text())
    q=json.loads((D/'PREPARATION-QUALIFICATION.json').read_text())
    pub=json.loads((D/'publish-r1/stdout.txt').read_text())
    need(q['passed'] is True and q['check_count']==176 and pub['passed'] is True and pub['published'] is True,
         'actual source qualification and completed publication required')
    need(ref(C/'BINDING.json')==delivery['binding']==pub['binding'],'actual binding chain differs')
    need(b['root']==str(C) and b['source_count']==len(b['sources'])==41,'complete controller closure required')
    need(b['product']=={'apk_sha256':'d1a6dcfcc78f028d3aef2b1179c6e61157a4288e9a2fb429be9dc95861e741ee',
        'version_code':568766020,'version_name':'0.568766020.0-hcsn-local-bg'},'actual installed product differs')
    for pin in list(b['sources'].values())+[b['helper']]+b['additional_runtime_dependencies']:check(pin)
    for key in ('actual_signed_result','actual_signing_input','actual_install_result','actual_install_binding'):
        check(b[key])
    scope=[]
    for name,pin in b['sources'].items():
        raw=Path(pin['path']).read_bytes();tree=ast.parse(raw)
        hits=[]
        for n in ast.walk(tree):
            if isinstance(n,ast.Constant) and isinstance(n.value,str) and any(x in n.value for x in
                ('model_profile','compute','hepta.local-runtime','568766019')):
                hits.append({'line':n.lineno,'literal':n.value[:400]})
        scope.append({'source':name,'pin':pin,'matching_literals':hits})
    source_tree=ast.parse((C/'source/ordinary_task_driver.py').read_bytes())
    functions={n.name:n for n in source_tree.body if isinstance(n,ast.FunctionDef)}
    main=functions['main']
    admiss=[n.lineno for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
            and n.func.attr=='admitted']
    phone=[n.lineno for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='Phone']
    need(len(admiss)==2 and len(phone)==1 and max(admiss)<phone[0],
         'both new and existing state require closed profile admission before Phone construction')
    a=(D/'overlays/source/ordinary_task_driver.py').read_text();z=(C/'source/ordinary_task_driver.py').read_text()
    diff=''.join(difflib.unified_diff(a.splitlines(True),z.splitlines(True),
        fromfile='frozen-NPU-driver',tofile='bound-C20-driver'))
    with (D/'FINAL-DRIVER-DERIVATION.diff').open('x') as out:out.write(diff)
    closure={
        'schema':'hepta020.controller-runtime-closure-review.v1','passed':True,
        'scope':'Actual41sources plus unchanged probe and admission dependency; source analysis, not device qualification',
        'sources':scope,'source_count':len(scope),'phone_operations':0,
        'create_and_existing_state_admitted_lines':admiss,'first_Phone_construction_line':phone[0],
        'conclusions':[
            'CREATE_AND_REVIEW admits exactly GPU or NPU Notes. Original driver independently requires user10/general and the exact pair before Phone construction.',
            'Start reads actual runtime-config bytes, checks exact profile/compute/target, preserves raw bytes and their SHA; no fixture SHA is substituted.',
            'Original Main/readiness review and frame120s/helper900s/business300or600s/cleanup reserve remain unchanged. Readiness display is not runtime authority.',
            'StartAttempt joins add only exact NPU schema and actual producer metadata (context0/thread1/nonvisual/min268435456); original GPU body and five callers stay intact.',
            'Exact NPU Notes terminal joins the existing4MiB cap; unrelated domains retain262144 and GPU/JD/Flight retain their original limits.',
            'General reconcile checks current runtime against the original Start raw hash and saved expected profile, independent of terminal claims.',
            'NPU Notes routes only to the separate frozen NPU consumer and numeric ledger. Original Notally helpers used are effect/AX/owner proof, not legacy model admission.',
            'GPU Notes/JD/Flight numeric consumers retain GPU-only schemas intentionally; they cannot validate an NPU terminal.',
            'Activation, handoff, owner-preselection and protocol dependencies have no GPU-only profile gate. Activation actual APK and version are rebound; all original input/physical/lease gates remain.',
            'Legacy optional consumers and ten external historical references are retained, unqualified, and are not admitted by the closed create/resume profile gate.',
            'Old version integers remain only as explicit historical refusal-domain members or historical metadata; current product is exact020 and is checked by activation before Phone.'
        ],
        'source_preservation':{'approved_baselines':'exactC19 or respective frozenNPU/JD consumer',
            'identical_runtime_definition_count':len(q['preserved_runtime_definitions']),
            'additional_C20_function_changes':['CREATE_AND_REVIEW.main closed pair','ordinary_start_refusal.require_hcsn_configuration explicit NPU branch',
                'ordinary_start_refusal._hcsn_ui_model_domain adds020 historical domain member',
                'ordinary_task_driver.hcsn_terminal_read_limit exactNPU Notes branch'],
            'other_changes':'exact product/root literals, actualAPK activation identity and source digest links'},
        'earlier_scan':ref(R/'controller020-integration-r1/RUNTIME-CLOSURE-SCAN.json'),
        'NPU_device_business_pass_claimed':False}
    closure_ref=put(D/'RUNTIME-CLOSURE-REVIEW.json',closure)
    freeze={
        'schema':'hepta020.complete-controller-freeze.v1','status':'HOST_BOUND_TO_ACTUAL_INSTALLED020_DEVICE_NPU_TEST_PENDING',
        'controller_root':str(C),'binding':ref(C/'BINDING.json'),'delivery':ref(C/'DELIVERY.json'),
        'published_qualification':ref(C/'QUALIFICATION.json'),'host_preparation_qualification':ref(D/'PREPARATION-QUALIFICATION.json'),
        'host_preparation_checks':q['check_count'],'inherited_definition_count':len(q['preserved_runtime_definitions']),
        'source_count':41,'source_files':b['sources'],'helper':b['helper'],
        'additional_runtime_dependencies':b['additional_runtime_dependencies'],'runtime_closure_review':closure_ref,
        'parent_binding':q['parent_binding'],'overlay_manifest':q['overlay_manifest'],
        'assembler':ref(D/'assemble_controller020.py'),'stage_runner':ref(D/'stage_sources.py'),
        'qualifier':ref(D/'qualify_preparation.py'),'deriver':ref(D/'derive_integration_r2.py'),
        'actual_publish_argv':ref(D/'publish-r1/ARGV.json'),'actual_publish_result':ref(D/'publish-r1/RESULT.json'),
        'actual_publish_stdout':ref(D/'publish-r1/stdout.txt'),'actual_release_chain':{k:b[k] for k in
            ('actual_signed_result','actual_signing_input','actual_install_result','actual_install_binding','installed_identity','compiled_jar')},
        'derivations':[ref(D/n) for n in ('REVISION-R2.json','assemble_controller020.py.diff','qualify_preparation.py.diff',
            'stage_sources.py.diff','START-METADATA-DERIVATION.diff','CREATE-WRAPPER-DERIVATION.diff','FINAL-DRIVER-DERIVATION.diff')],
        'frozen_NPU_and_JD_inputs_rewritten':False,'new_sessions_only':True,'phone_operations':0,'signing_operations':0,
        'configuration_changed_by_host':False,'diagnostic_selector_used':False,'GPU_default_preserved':True,
        'historical_install_receipt_is_current_phone_authority':False,'business_qualified':False,
        'validation_counts_do_not_include_previous196_consumer_checks_twice':True}
    freeze_ref=put(D/'FREEZE-C20-CONTROLLER.json',freeze)
    handoff={
        'schema':'hepta020.complete-controller-handoff.v1','passed':True,'freeze':freeze_ref,
        'binding':freeze['binding'],'controller_root':str(C),'preparation_checks':176,
        'host_bind_publish_already_executed_do_not_replay':True,'actual_publish_argv':freeze['actual_publish_argv'],
        'root_only_device_entry':str(C/'CREATE_AND_REVIEW.py'),
        'NPU_profile':'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business','NPU_compute':'npu',
        'NPU_target_package':'com.philkes.notallyx','target_user':10,'selection_mode':'general','ordinary_main_vd_required_for_settings_UI':True,
        'App_UI_selection':['选择本地模型','NPU · 备忘录','保存 NPU 配置'],
        'next':'ROOT creates fresh owned Main VD, uses original reviewed UI taps for configuration, re-reviews Start, dispatches original Start once.',
        'note':'Do not use old diagnostic selector. Start binds actual saved configuration bytes; all original deadlines remain.',
        'phone_operations':0,'actual_NPU_business_device_qualified':False}
    handoff_ref=put(D/'HANDOFF-C20-CONTROLLER.json',handoff)
    publication={
        'schema':'hepta020.controller-publication-inputs.v1',
        'source_files':[ref(C/name) for name in ('CREATE_AND_REVIEW.py','REVIEW_START.py','OBSERVE.py',
            'source/ordinary_task_driver.py','source/ordinary_start_refusal.py','source/ordinary_activation_consumer.py',
            'source/hcsn_npu_business_receipts.py','source/ordinary_hcsn_npu_note_workflow.py','source/ordinary_hcsn_jd_workflow.py')],
        'build_and_review_tools':[ref(D/name) for name in ('assemble_controller020.py','stage_sources.py','qualify_preparation.py',
            'derive_integration_r2.py','freeze_host.py')],
        'exclude':['BINDING/DELIVERY and installed identity','raw device evidence','APK/SO/SDK/probe.dex','keys/credentials','live sessions'],
        'sanitize_before_publication':'ROOT owns Git publication; omit device identity and private receipt references from narrative summaries.',
        'phone_operations':0}
    publication_ref=put(D/'PUBLICATION.json',publication)
    print(json.dumps({'passed':True,'freeze':freeze_ref,'handoff':handoff_ref,'publication':publication_ref,
        'binding':freeze['binding'],'runtime_closure':closure_ref},indent=2))


if __name__=='__main__':main()
