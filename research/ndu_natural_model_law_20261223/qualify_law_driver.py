"""Synthetic archive/interface tests only; never read a natural bank or outcome."""
import argparse
from copy import deepcopy
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch

import law_driver as driver
import law_driver_io as io

sys.path.insert(0,str(io.READER))
from qualify_bundle import fixture as source_fixture,zip_bytes
from qualify_bank_state import checkpoint
from qualify_codec_tree import fixture as tree_fixture,synthetic_media


def write(path, raw):
    path.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
    with path.open('xb') as stream:
        path.chmod(0o600)
        stream.write(raw)


def fixture(root, mode, source_root):
    files,config_raw,build_raw = source_fixture(source_root)
    files.pop('verification.json'); files.pop('ARTIFACT_MANIFEST.json')
    config = io.parse(config_raw); config['mode'] = mode
    files['evidence/execution_binding.json'] = io.canonical(config)
    prefixes = driver.PILOT_PREFIXES if mode == 'pilot' else driver.TRAIN_PREFIXES
    raw,layout = checkpoint('phase_trainable')
    checked,descriptors = [],[]
    for number in range(1 if mode == 'pilot' else 5):
        # Exact full-sized synthetic checkpoint words; no model or optimizer.
        words = bytearray(raw)
        words[0:4] = bytes((number,0,0,0))
        body = bytes(words)
        meta = deepcopy(layout); meta['sha256'] = io.sha(body)
        prefix = 'checkpoints/initial' if number == 0 else 'checkpoints/proposal_%02d'%number
        files[prefix+'.f32le'],files[prefix+'.layout.json'] = body,io.canonical(meta)
        descriptors.append(dict(name=prefix+'.f32le',bytes=len(body),sha256=io.sha(body)))
        checked.append(dict(arm='phase_trainable',parameters=827147,active_parameters=827147,
            bytes=len(body),whole_sha256=io.sha(body),base_sha256=io.sha(body[:4*827123]),
            body_sha256=io.sha(body[4*827123:]),blocks=deepcopy(meta['layout']),
            all_stored_words_finite=True,all_declared_parameter_boxes_checked=True))
    media,values = synthetic_media()
    _payloads,tree,_mask = tree_fixture(media,values)
    batches = []
    for prefix in prefixes:
        contexts = list(range(8)) if prefix.startswith('eval_') else list(range(8,16))
        identities = []
        for position,context in enumerate(contexts):
            value = deepcopy(tree); value['context_index'] = context
            body = io.canonical(value)
            files[prefix+'/tree_%02d.json'%position] = body
            identities.append(dict(bytes=len(body),sha256=io.sha(body)))
        batches.append(dict(prefix=prefix,passed=True,trees=8,atom_count=584,total_count=8192,
                            context_indices=contexts,tree_json_identities=identities))
    report = dict(completed=True,mode=mode,arm='phase_trainable',initial_checkpoint=descriptors[0],
        actual_batches=len(prefixes),actual_tree_count=8*len(prefixes),actual_trees=8*len(prefixes))
    decisions,rounds,retained = [],[],0
    if mode == 'train':
        for i,accepted in enumerate((True,False,True,False),1):
            original = dict(round=i,candidate_checkpoint=descriptors[i],committed=accepted,
                old_checkpoint_sha256=descriptors[retained]['sha256'],selection_uses_evaluation=False)
            if accepted:
                retained = i
            original['retained_checkpoint_sha256'] = descriptors[retained]['sha256']
            files['round_%02d/decision.json'%i] = io.canonical(original)
            rounds.append(original)
            decisions.append(dict(round=i,strictly_accepted=accepted,
                                  retained_checkpoint_sha256=descriptors[retained]['sha256']))
        report.update(rounds=rounds,final_checkpoint=descriptors[retained])
    report.update(completed_file_count=len(files),completed_file_bytes=sum(map(len,files.values())))
    files['verification.json'] = io.canonical(report)
    rows = [dict(name=name,bytes=len(body),sha256=io.sha(body)) for name,body in files.items()]
    files['ARTIFACT_MANIFEST.json'] = io.canonical(dict(schema='natural-phase-artifact-manifest-v1',
        files=rows,verification_sha256=io.sha(files['verification.json']),
        bytes_before_manifest=sum(map(len,files.values())),count_before_manifest=len(rows),
        partial_files_require_directory_collection=True))
    archive_raw = zip_bytes(files)
    archive = root/(mode+'.synthetic.zip'); write(archive,archive_raw)
    reader = io.parse((io.READER/'NATURAL_AUDIT_SOURCE_MANIFEST.json').read_bytes())
    build = io.parse(build_raw)
    audit = dict(schema='natural-phase-independent-complete-artifact-audit-v1',passed=True,
        source_manifest_sha256=io.READER_SHA,reader_sources=reader['files'],
        actual_model_training_or_reexecution=False,original_bytes_modified=False,
        private_originals_and_audit=True,original_archive_sha256=io.sha(archive_raw),
        original_archive_bytes=len(archive_raw),original_members=len(files),
        original_member_bytes=sum(map(len,files.values())),
        source_binding=dict(source_files=build['source_files'],scientific_core_files=21,
            scientific_core_bytes=182756,entry_sha256=build['entry']['sha256']),
        execution_record_binding=dict(passed=True,whole_bank_files=295,
            whole_bank_identity_sha256='ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'),
        schedule=dict(mode=mode,arm='phase_trainable',batches=batches,checkpoints=checked,
            initialization=dict(initial_sha256=descriptors[0]['sha256']),decisions=decisions),
        scope='SYNTHETIC: prior audit, numeric quality and runtime provenance are mocked, not claims about real science.')
    if mode == 'train':
        audit['schedule']['final_checkpoint_sha256'] = descriptors[retained]['sha256']
    audit_raw = io.canonical(audit)
    audit_path = root/(mode+'.synthetic.audit.json'); write(audit_path,audit_raw)
    return SimpleNamespace(audit=audit_path,audit_sha256=io.sha(audit_raw),archive=archive,
        archive_sha256=io.sha(archive_raw),source_manifest_sha256=io.sha((io.ROOT/'DRIVER_SOURCE_MANIFEST.json').read_bytes()),
        output=None),audit,files


def changed_args(args, output, **changes):
    return SimpleNamespace(**{**vars(args),**changes,'output':output})


def rejected(call):
    try:
        call()
    except (ValueError,OSError):
        return
    raise AssertionError('Malformed synthetic interface was accepted')


def checks(root, rows, source_root):
    def passed(name):
        rows.append(dict(case=name,passed=True))
    train,audit,files = fixture(root,'train',source_root)
    train_output = root/'train_result'
    result = driver.run(changed_args(train,train_output))
    assert result['passed'] and result['progress']['laws_written'] == 56
    assert [batch['prefix'] for batch in result['batches']] == list(driver.TRAIN_PREFIXES)
    expected_indices = [0,1,2,3,4,0,3]
    for batch_index,(batch,model) in enumerate(zip(result['batches'],expected_indices)):
        assert batch['checkpoint']['descriptor']['sha256'] == audit['schedule']['checkpoints'][model]['whole_sha256']
        assert sum(len(g['occurrence_ids']) for g in batch['public_groups']) == 72
        for position,row in enumerate(batch['trees']):
            value = io.parse((train_output/row['name']).read_bytes())['source_and_typed_law']
            assert bytes.fromhex(value['original_tree_bytes']['exact_bytes_hex']) == files[batch['prefix']+'/tree_%02d.json'%position]
            assert len(value['states']) == 82 and len(value['action_laws']) == 45
    passed('all_seven_train_batches_56_lossless_trees_and_rejected_last_proposal_not_selected')
    pilot,pilot_audit,_files = fixture(root,'pilot',source_root)
    pilot_result = driver.run(changed_args(pilot,root/'pilot_result'))
    assert pilot_result['passed'] and pilot_result['progress']['laws_written'] == 8
    assert [row['context_index'] for row in pilot_result['batches'][0]['trees']] == list(range(8,16))
    assert len(pilot_result['checkpoints']) == 1
    passed('pilot_exactly_one_train_only_batch_and_one_original_checkpoint')
    for field in ('audit_sha256','archive_sha256','source_manifest_sha256'):
        out = root/('bad_'+field)
        failed = driver.run(changed_args(pilot,out,**{field:'0'*64}))
        assert not failed['passed'] and failed['progress']['laws_written'] == 0
        assert (out/'FAILURE_00_TRACEBACK.txt').exists() and (out/'OUTPUT_MANIFEST.json').exists()
    passed('each_external_original_and_driver_closure_hash_rejects_before_conversion')
    for name,mutate in (
        ('checkpoint',lambda value:value['schedule']['checkpoints'][0].update(whole_sha256='0'*64)),
        ('coverage',lambda value:value['schedule']['batches'].pop())):
        value = deepcopy(audit); mutate(value)
        raw = io.canonical(value); path = root/(name+'.synthetic.audit.json'); write(path,raw)
        failed = driver.run(changed_args(train,root/('bad_'+name),audit=path,audit_sha256=io.sha(raw)))
        assert not failed['passed'] and failed['progress']['laws_written'] == 0
    passed('checkpoint_substitution_and_audited_batch_omission_reject_without_reselection')
    before = train.archive.read_bytes()
    rejected(lambda:driver.run(changed_args(train,train_output)))
    link = root/'symlink_parent'; link.symlink_to(root,target_is_directory=True)
    rejected(lambda:driver.run(changed_args(train,link/'new_output')))
    assert train.archive.read_bytes() == before and not (root/'new_output').exists()
    passed('existing_output_and_symlink_parent_rejected_without_changing_originals')
    original_write = io.PrivateOutput.write
    long_marker = 'SYNTHETIC_FULL_EXCEPTION_MARKER_'*700
    def interrupted(self,name,raw,cap=1048576):
        if name == 'typed_laws/batch_00/tree_02.json':
            raise ExceptionGroup('synthetic writer interruption',[ValueError(long_marker),RuntimeError('last child')])
        return original_write(self,name,raw,cap)
    out = root/'interrupted_prefix'
    with patch.object(io.PrivateOutput,'write',interrupted):
        failed = driver.run(changed_args(pilot,out))
    assert not failed['passed'] and failed['progress']['laws_written'] == 2
    trace = (out/'FAILURE_00_TRACEBACK.txt').read_text()
    assert long_marker in trace and 'last child' in trace and len(trace) > 16384
    assert len(list((out/'typed_laws'/'batch_00').glob('tree_*.json'))) == 2
    assert failed['original_archive_unchanged'] and failed['all_source_identities_unchanged']
    passed('full_large_exception_group_and_exact_completed_two_law_prefix_preserved')
    raw = pilot.audit.read_bytes(); path = root/'mutable.synthetic.audit.json'; write(path,raw)
    original_convert = driver.convert_all
    def mutate_after(*args):
        result = original_convert(*args)
        path.write_bytes(raw+b'\n')
        return result
    with patch.object(driver,'convert_all',mutate_after):
        failed = driver.run(changed_args(pilot,root/'changed_after',audit=path))
    assert not failed['passed'] and failed['progress']['laws_written'] == 8
    assert any(row['stage'] == 'final-original-audit' for row in failed['failures'])
    assert (root/'changed_after'/'original'/'AUDIT_RESULT.private.json').read_bytes() == raw
    passed('postconversion_original_identity_mutation_fails_and_preserves_before_bytes')
    assert not any(name in sys.modules for name in ('torch','numpy','scipy','mpmath',
        'neural_media_model','neural_media_tree','neural_media_codecs','model_bridge','phase_initial'))
    passed('stdlib_only_no_ML_producer_neural_or_optimizer_execution')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--core-snapshot',type=Path,required=True)
    args = parser.parse_args()
    root = args.output.absolute()
    io.need(root.resolve() == root and not root.exists() and not root.is_relative_to(io.ROOT),
            'New external private synthetic evidence directory')
    root.mkdir(parents=True,mode=0o700)
    raw_sources,sources,paths,_manifests = io.source_admission(io.sha((io.ROOT/'DRIVER_SOURCE_MANIFEST.json').read_bytes()))
    helpers = {name:io.read_original(io.READER/name,262144)[1] for name in
        ('qualify_bundle.py','qualify_bank_state.py','qualify_codec_tree.py')}
    result = dict(schema='natural-model-law-driver-synthetic-qualification-v1',passed=False,
        driver_source_manifest_sha256=io.sha(raw_sources['driver/DRIVER_SOURCE_MANIFEST.json']),
        sources=sources,synthetic_fixture_sources=helpers,real_natural_bank_or_results_read=False,
        producer_or_ML_executed=False,prior_audit_numeric_and_runtime_attestation_mocked=True,
        actual_Bundle_and_typed_law_adapter_executed=True,original_failure_prefixes_retained=True)
    started,rows = time.monotonic(),[]
    try:
        checks(root,rows,args.core_snapshot)
        assert io.source_postcheck(paths,sources) == sources
        assert {name:io.read_original(io.READER/name,262144)[1] for name in helpers} == helpers
        result['passed'] = True
    except BaseException as error:
        full = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        write(root/'QUALIFICATION_FAILURE_TRACEBACK.txt',full.encode('utf-8'))
        result.update(failure_type=type(error).__name__,failure=str(error))
    result.update(checks=rows,checks_completed=len(rows),wall_seconds=time.monotonic()-started)
    write(root/'QUALIFICATION.json',io.canonical(result))
    print(io.canonical({key:result[key] for key in ('passed','checks_completed','wall_seconds')}).decode(),end='')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
