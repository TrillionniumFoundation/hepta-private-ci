"""Prospective14 new-wiring groups. Never opens natural bank/results or imports ML."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import types

ROOT=Path(__file__).resolve().parent
CASES=(
 'initial8_complete_laws_and_new_summaries','head8_8_complete_laws_and_new_summaries',
 'paired_controls_and_exact_CE_envelopes','all640_cells9344_leaf_targets_hand_results',
 'empty_text_joint_completion','context_CE_three_rejection_boundaries',
 'paired_record_two_rejection_boundaries','exact130_file_namespace',
 'full_byte_span_and512_zero_feedback_words','entry_AST_and_embedded_originals',
 'recorded_resource_contract','eval_split_before72_semantic_reads',
 'output_admission_before_mkdir','new_finalizer_and_complete_gate')


def bootstrap(wanted):
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize:
        raise ValueError('-I -B without -O required')
    raw=(ROOT/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=wanted:raise ValueError('External complete source pin')
    manifest=json.loads(raw)
    for name in ('audit_eval.py','qualify_eval.py'):
        body=(ROOT/name).read_bytes()
        if manifest['files'][name]!=dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest()):
            raise ValueError('Exact bootstrap/qualifier bytes')
    body=(ROOT/'audit_eval.py').read_bytes()
    if manifest['files']['audit_eval.py']!=dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest()):
        raise ValueError('Bootstrap changed')
    module=types.ModuleType('_eval_frozen_bootstrap');module.__file__=str(ROOT/'audit_eval.py')
    exec(compile(body,module.__file__,'exec'),module.__dict__)
    return module.bootstrap(wanted)


def empty_case(helper,modules,packets,writer):
    codec,tree=modules['audit_codec'],modules['audit_tree']
    common,_=helper.synthetic_media()
    raws=[b'',*common[1:]];values=[codec.decode(m,b)[1] for m,b in enumerate(raws)]
    files,record,mask=helper.fixture(raws,values)
    record['target_sha256']=packets[0]['target_sha256']
    for row in record['payloads']:
        m=codec.MODES.index(row['mode'])
        row['quality']=codec.pair(F(0 if m==0 else 1))
    for row in record['leaves']:
        reward=F(3,8)-F((10,15,19)[row['depth']],64)
        row.update(quality=codec.pair(F(3,8)),reward=codec.pair(reward),reward_q32_raw=tree.q32(reward))
    for name,raw in files.items():writer.raw('empty_fixture/'+name,raw)
    writer.json('empty_fixture/tree.json',record)
    verified=tree.verify_tree(files.__getitem__,record,packets[0]['targets'],mask_f32=mask,
        context_index=0,target_sha256=packets[0]['target_sha256'])
    payloads=[dict(raw=raws[codec.MODES.index(row['mode'])],
        decoded=codec.decode(codec.MODES.index(row['mode']),raws[codec.MODES.index(row['mode'])]),
        quality=F(0 if row['mode']=='text' else 1)) for row in record['payloads']]
    metric,_=modules['eval_metrics'].context_metrics(record,payloads)
    want=dict(completion=['0','1'],failure=['1','1'],text_empty=['1','1'],
              text_invalid=['0','1'],text_bytes=['0','1'],G=['3','8'])
    assert all(metric['exact_expectations'][k]==v for k,v in want.items())
    return dict(passed=True,original_tree_independently_verified=True,
        exact_new_expectations=metric,atom_count=len(verified['atoms']))


def checks(admission,modules,writer,source):
    def load(name,key=None):
        return source.load_one(name,key or name+'.py',admission)
    fixture=load('eval_fixture_laws');guards=load('eval_fixture_guards')
    helper=load('_eval_frozen_media_fixture','frozen/fixtures/qualify_codec_tree.py')
    bundle,packets,report,scope=fixture.build(helper)
    writer.json('FIXTURE_SCOPE.json',scope)
    for name,raw in sorted(bundle.raw.items()):writer.raw('fixture_originals/'+name,raw)
    writer.json('fixture_originals/PACKETS.json',[dict(index=p['index'],split=p['split'],
        mask_f32_hex=p['mask_f32'].hex(),target_sha256=p['target_sha256']) for p in packets])
    checked={};metrics=modules['eval_metrics']
    for index,label in enumerate(('initial','head8')):
        checked[label]=metrics.verify_label(bundle,label,packets)
        assert checked[label]['summary']['pooled']['exact_expectations']['G']==(
            ['1','1'] if label=='initial' else ['29','64'])
        writer.case(CASES[index],dict(passed=True,
            audit={k:v for k,v in checked[label].items() if k not in ('records','payloads')}))
    pair=metrics.verify_pair(bundle,checked,report)
    assert pair['pooled']['exact_expectation_changes']['G']==['-35','64']
    assert pair['pooled']['exact_modal_quality_changes']==[['-7','8'],['0','1'],['0','1'],['0','1']]
    for i,row in enumerate(pair['per_context']):
        lo,hi=(fixture.pair_value(v) for v in row['CE_difference']['quantized_interval'])
        exact=F(0) if i==0 else F(-5,8)
        assert lo<=exact<=hi
        u,v=(fixture.pair_value(x) for x in row['CE_difference']['unquantized_interval'])
        assert lo-u==v-hi==F(1,1<<32)
    writer.case(CASES[2],dict(passed=True,comparison=pair,exact_per_context_shift_checked=True))
    numeric=modules['io'].PrivateOutput(writer.root/'numeric',list(admission['paths'].values()))
    paired=modules['eval_pairing'].evaluate(checked,packets,numeric)
    assert paired['cells']==640 and paired['leaf_target_combinations']==9344 and len(numeric.files)==20
    for label in ('initial','head8'):
        tables=source.parse((numeric.root/'pairing'/label/'MATRICES.json').read_bytes())['tables']
        for name in ('text','image','audio','video','G'):
            matrix=[[fixture.pair_value(v) for v in row] for row in tables[name]['matrix']]
            for i in range(8):
                for j in range(8):
                    match=(i==j if label=='initial' else j==0)
                    expected=F(int(match)) if name=='text' else (
                        F(1) if name!='G' or match else F(3,8))
                    assert matrix[i][j]==expected
        want=scope['hand_initial'] if label=='initial' else scope['hand_head8']
        assert all(tables['G'][k]==v for k,v in want.items())
        assert tables['G']['diagonal_minus_uniform']==(['35','64'] if label=='initial' else ['0','1'])
    writer.json('NUMERIC_COMPONENT_INDEX.json',numeric.files)
    writer.case(CASES[3],dict(passed=True,report=paired,every_cell_compared_to_closed_form=True,
        constant_output_contrast_zero_not_a_converse=True))
    writer.case(CASES[4],empty_case(helper,modules,packets,writer))

    record=checked['initial']['records'][0]
    atoms=[dict(count=r['count'],reward_q32_raw=r['reward_q32_raw'],
                continuation_f64_bits='0000000000000000') for r in record['leaves']]
    path='evaluations/initial/context_00'
    original_input=bundle.read(path+'.interval_input.json')
    original_interval=bundle.json(path+'.interval.json')
    writer.reject('context_CE_whitespace',lambda:metrics.context_interval(
        atoms,original_input+b'\n',original_interval),dict(appended_byte_hex='0a'))
    wrong=deepcopy(original_interval);wrong['total_count']=True
    writer.reject('context_CE_boolean_count',lambda:metrics.context_interval(
        atoms,original_input,wrong),wrong)
    outside=deepcopy(original_interval)
    outside['ce_interval']={'lower':{'numerator':'0','denominator':'1'},
                            'upper':{'numerator':'0','denominator':'1'}}
    writer.reject('context_CE_wrong_interval',lambda:metrics.context_interval(
        atoms,original_input,outside),outside)
    writer.case(CASES[5],dict(passed=True,expected_rejections=3))
    bad_checked=deepcopy(checked)
    bad_checked['head8']['records'][1]['policy_nodes'][0]['state_f32_hex']='0'*128
    writer.reject('paired_hidden_state_changed',lambda:metrics.verify_pair(
        bundle,bad_checked,report),dict(context=1,node=0,new_state_hex='0'*128))
    bad_bundle=deepcopy(bundle)
    bad_pair=bad_bundle.json('evaluations/paired.json')
    bad_pair['pooled']['exact_expectation_changes']['completion']=['1','1']
    raw=source.canonical(bad_pair)
    bad_bundle.raw['evaluations/paired.json']=raw
    bad_bundle.files['evaluations/paired.json']=dict(name='evaluations/paired.json',
        bytes=len(raw),sha256=source.sha(raw))
    writer.reject('paired_summary_changed',lambda:metrics.verify_pair(bad_bundle,checked,report),bad_pair)
    writer.case(CASES[6],dict(passed=True,expected_rejections=2))
    writer.case(CASES[7],guards.namespace_case(bundle,checked,writer,writer.reject))
    writer.case(CASES[8],guards.checkpoint_case(writer,writer.reject))
    writer.case(CASES[9],guards.entry_case(admission,fixture.MemoryBundle,writer,writer.reject))
    writer.case(CASES[10],guards.resource_case(writer,writer.reject))
    writer.case(CASES[11],guards.bank_case(helper,writer,writer.reject))
    writer.case(CASES[12],guards.path_case(writer.root/'path_arena',writer,writer.reject))
    writer.case(CASES[13],guards.completion_case(writer.root/'completion_arena',
        admission,modules,numeric.root,writer,writer.reject))
    assert tuple(row['name'] for row in writer.rows)==CASES and len(writer.rejects)==20
    source.no_ml()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    source,admission,modules=bootstrap(args.source_manifest_sha256)
    qio=source.load_one('eval_qualification_io','eval_qualification_io.py',admission)
    writer=qio.Originals(args.output)
    started=time.monotonic();error=None;source_after={}
    try:
        for name,raw in sorted(admission['originals'].items()):writer.raw('source/'+name,raw)
        writer.json('SOURCE_BEFORE.json',admission['identities'])
        checks(admission,modules,writer,source)
    except BaseException as caught:
        rendered=''.join(traceback.TracebackException.from_exception(caught,capture_locals=False).format())
        sys.stderr.write(rendered);sys.stderr.flush()
        item=writer.raw('FIRST_FAILURE.traceback.original.txt',rendered.encode())
        error=dict(type=type(caught).__name__,traceback=item)
    try:
        source.postcheck(admission,source_after)
    except BaseException as caught:
        rendered=''.join(traceback.format_exception(type(caught),caught,caught.__traceback__))
        sys.stderr.write(rendered);sys.stderr.flush()
        item=writer.raw('SOURCE_POSTCHECK_FAILURE.traceback.original.txt',rendered.encode())
        error=error or dict(type=type(caught).__name__,traceback=item)
    writer.json('SOURCE_AFTER.json',source_after)
    passed=error is None and len(writer.rows)==14 and len(writer.rejects)==20
    report=dict(schema='fixed-eval-reader-focused-synthetic-qualification-v1',passed=passed,
        source_manifest_sha256=admission['manifest_sha256'],expected_case_names=list(CASES),
        expected_checks=14,checks=len(writer.rows),expected_rejections=20,
        results=writer.rows,rejections=writer.rejects,error=error,
        elapsed_seconds=time.monotonic()-started,python=sys.version,
        natural_bank_or_results_read=False,producer_imported=False,ML_imported=False,
        old17_helper_qualification_suite_reexecuted=False,actual_eval_CLI_integration_qualified=False,
        full_native_environment_and_real_checkpoint_identity_positive_cases_not_executed=True,
        full_runtime_or_OS_identity_checks_have_source_review_but_no_synthetic_execution_claim=True,
        all_synthetic_numeric_originals_and_deliberate_failure_prefixes_retained=True)
    try:
        terminal=qio.complete(writer,report)
        archive=qio.archive(writer)
        receipt=dict(schema='fixed-eval-reader-qualification-complete-originals-v1',
            passed=passed,checks=len(writer.rows),rejections=len(writer.rejects),
            source_manifest_sha256=admission['manifest_sha256'],terminal=terminal,**archive)
        raw=source.canonical(receipt)
        path=writer.root.with_name(writer.root.name+'.archive_receipt.private.json')
        import os
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as f:
            if f.write(raw)!=len(raw):raise OSError('Short archive receipt write')
            f.flush();os.fsync(f.fileno())
        print(json.dumps(receipt,sort_keys=True),flush=True)
        return 0 if passed else 1
    except BaseException as caught:
        rendered=''.join(traceback.format_exception(type(caught),caught,caught.__traceback__))
        sys.stderr.write(rendered);sys.stderr.flush()
        try:
            writer.raw('FINALIZATION_FAILURE.traceback.original.txt',rendered.encode())
            writer.json('FINALIZATION_FAILURE.private.json',dict(passed=False,
                any_earlier_terminal_success_invalid=True,error_type=type(caught).__name__,
                original_directory_and_partial_archive_require_preservation=True))
        except BaseException as retention_error:
            traceback.print_exception(type(retention_error),retention_error,retention_error.__traceback__)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
