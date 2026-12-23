"""Orchestrate the NEW complete fixed-eval audit; no producer or ML execution."""
import traceback
import eval_source as source
import eval_inputs as inputs
import eval_output as retention
import eval_binding as binding
import eval_checkpoints as checkpoints
import eval_execution as execution
import eval_metrics as metrics
import eval_pairing as pairing
import eval_schedule as schedule
from eval_bank import EvaluationBank
from eval_common import *
from audit_bundle import Bundle

CHECKS=('source','outer_gate_reference','execution','checkpoints','initial','head8',
        'paired','schedule','namespace','content_pairing','input_accesses')


def run(request_path,request_sha256,admission,modules):
    # All input identities and the output/bank/source exclusion precede mkdir.
    bound=inputs.bind(request_path,request_sha256,admission['manifest_sha256'])
    output=modules['io'].PrivateOutput(bound['output'],
        list(bound['paths'].values())+[admission['paths']['SOURCE_MANIFEST.json']])
    result=dict(schema='fixed-checkpoint-eval-independent-audit-v1',
        source_manifest_sha256=admission['manifest_sha256'],request_sha256=request_sha256,
        original_archive_sha256=bound['request']['archive']['sha256'],mode=MODE,
        old_b86_or_a16_completion_relabelled=False,checks={},errors=[])
    bundle,bank,failed,retained=None,None,False,True
    stage='retain-complete-source-and-originals'
    def failure(label,error):
        nonlocal failed,retained
        failed=True
        try:
            result['errors'].append(retention.error_record(output,label,error))
        except BaseException as capture_error:
            retained=False
            traceback.print_exception(type(capture_error),capture_error,capture_error.__traceback__)
    def record(name,value,cap=1048576):
        need(name not in result['checks'],'No replaced audit result')
        item=output.json('checks/'+name+'.json',pack(value),cap)
        result['checks'][name]=dict(original=item,passed=True)
    try:
        retention.initialize(output,bound,admission)
        del bound['originals']['archive']
        stage='whole-original-ZIP-and-complete-Store-manifest'
        bundle=Bundle(bound['paths']['archive'],bound['request']['archive']['sha256'])
        report=bundle.complete_manifest()
        stage='new-complete-source-config-entry-binding'
        config,source_check=binding.verify(bundle,bound['originals']['configuration'],
            bound['originals']['build_receipt'],admission['manifest_sha256'],
            admission['originals']['frozen/producer/ENTRY_TEMPLATE.py.txt'])
        record('source',source_check)
        record('outer_gate_reference',inputs.gate_reference(bound['originals']['native_precollect_gate'],
                                                          bundle,source_check))
        stage='full295-bank-hash-before-any-eval-semantics'
        bank=EvaluationBank(bound['request']['bank_root'])
        output.json('bank/ADMISSION.json',bank.admission,65536)
        record('execution',execution.verify(bundle,config,report,source_check,bank))
        record('checkpoints',checkpoints.verify(bundle,config,report),1048576)
        stage='explicit-eval0-through7-decode'
        packets=bank.load()
        checked={}
        for label in LABELS:
            stage='complete-independent-law-'+label
            checked[label]=metrics.verify_label(bundle,label,packets)
            saved={k:v for k,v in checked[label].items() if k not in ('records','payloads')}
            record(label,saved,1048576)
        stage='complete-paired-controls-and-differences'
        record('paired',metrics.verify_pair(bundle,checked,report))
        record('schedule',schedule.verify_report(report,config,checked))
        record('namespace',schedule.namespace(bundle,checked))
        stage='all640-content-cells-and9344-leaf-target-combinations'
        record('content_pairing',pairing.evaluate(checked,packets,output))
        record('input_accesses',bank.verify_accesses(read_json(bundle,'input_accesses.json',65536)))
        need(set(result['checks'])==set(CHECKS),'All eleven new audit obligations completed')
        stage='complete'
    except BaseException as error:
        failure(stage,error)
    finally:
        result['last_stage']=stage
        if bank is not None:
            try:output.json('bank/POSTCHECK.json',bank.postcheck(),65536)
            except BaseException as error:failure('bank-postcheck',error)
        if bundle is not None:
            try:bundle.close_checked()
            except BaseException as error:
                failure('original-ZIP-postcheck',error)
                try:bundle.close()
                except BaseException as close_error:failure('original-ZIP-close',close_error)
        source_after,input_after={},{}
        source_complete=input_complete=False
        try:
            source.postcheck(admission,source_after);source_complete=True
        except BaseException as error:failure('complete-source-postcheck',error)
        try:
            inputs.postcheck(bound,input_after);input_complete=True
        except BaseException as error:failure('complete-input-postcheck',error)
        try:
            output.json('SOURCE_AFTER.json',dict(complete=source_complete,observations=source_after),262144)
            output.json('INPUTS_AFTER.json',dict(complete=input_complete,observations=input_after),65536)
        except BaseException as error:failure('identity-observation-retention',error)
        result.update(complete_source_postcheck=source_complete,complete_input_postcheck=input_complete,
            full_error_capture_complete=retained,scientific_results_or_inputs_modified=False,
            only_eval_targets_semantically_read=True,training_targets_semantically_read=False,
            neural_or_actor_reexecuted=False,new_checkpoint_or_policy_selected=False,
            native30_originals_not_read_here_and_require_separate_verification=True)
    try:
        need(retained,'Full error capture failed; success is forbidden')
        terminal=retention.finish(output,result,not failed)
    except BaseException as error:
        retention.failure_override(output,error)
        return dict(passed=False,mode=MODE,finalization_failed=True,
                    output=str(output.root),source_manifest_sha256=admission['manifest_sha256']),1
    return dict(passed=terminal['passed'],mode=MODE,output=str(output.root),
        source_manifest_sha256=admission['manifest_sha256'],
        original_archive_sha256=bound['request']['archive']['sha256'],
        actual_trees=16 if terminal['passed'] else None,
        content_cells=640 if terminal['passed'] else None,
        final_terminal_and_real_exit_required=True),0 if terminal['passed'] else 1
