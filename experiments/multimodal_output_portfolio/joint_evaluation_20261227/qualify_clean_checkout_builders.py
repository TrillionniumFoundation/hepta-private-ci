"""Reproduce operation builders using the published repository path layout only.

No evaluator, model, dataset preparation, or generated worker is executed.
The only permitted new worker configuration differences are operation-source
identities and the hash of the release index after relocating its local paths.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace

HERE = Path(__file__).parent
BRIDGE = HERE.parent
REPO = 'experiments/multimodal_output_portfolio'
ALLOWED_DIFFERENCES = {'builder_source_sha256', 'paired_builder_sha256', 'release_index_sha256'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    assert sha(source) == sha(target)


def main():
    assert sha(HERE/'cloud_paired_evaluation_v2/PAIRED_WORKER_INDEX.json') == '0407473ccf253f17b59582b7eba4a6e27fb80eec005ba2ce570bac8d4478d8ab'
    original_index = json.loads((HERE/'cloud_paired_evaluation_v2/PAIRED_WORKER_INDEX.json').read_text())
    release = json.loads(Path('/home/agent/ndu_continuation_evidence_r2/EVALUATION_RELEASE_INDEX.json').read_text())
    source_pins = json.loads((HERE/'SOURCE_PINS.json').read_text())
    old_base = HERE/'reproduction_pre_review_v1/build_evaluation_workers.py'
    old_paired = HERE/'reproduction_pre_review_v1/build_paired_evaluation_workers.py'
    assert sha(old_base) == '65bd29a1d8efbd2da94089ba6484942d17b84547a7261262629c2a3950bb72d2'
    assert sha(old_paired) == 'b410fc678ddc19de70ba7c8e26b9ccc6d426508bde17c38b449142f00c94a98c'
    output = HERE/'reproduction_post_review_v2'
    output.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=output) as temporary:
        checkout = Path(temporary)/'checkout'
        eval_source = checkout/REPO/'joint_evaluation_20261227'
        r2_source = checkout/REPO/'root_moment_improvement_20261227'
        joint_source = checkout/REPO/'joint_training_20261227'
        diagnostics_source = checkout/REPO/'continuation_20261227'
        for name in ('build_evaluation_workers.py','build_paired_evaluation_workers.py',
                     'evaluation_worker_template.py','paired_evaluation_worker_template.py',
                     'evaluate_joint.py','scalar_reference.py','SOURCE_PINS.json'):
            copy(HERE/name,eval_source/name)
        for seed in (1103,2207,3301):
            relative = Path('qualification')/('seed_'+str(seed)+'.json')
            copy(HERE/relative,eval_source/relative)
        assert not list(eval_source.glob('qualification_seed*'))
        for name in ('PROTOCOL.json','generator_adapter.py','run_experiment.py'):
            copy(BRIDGE/'root_moment_improvement_20261227'/name,r2_source/name)
        copy(Path('/home/agent/ndu_root_moment_r2/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/method.py'),r2_source/'method.py')
        for name in source_pins['joint_sources']:
            copy(Path('/home/agent/ndu_joint_training_r2/experiments/multimodal_output_portfolio/joint_training_20261227')/name,joint_source/name)
        for name in ('output_diagnostics.py','DIAGNOSTICS_PROTOCOL.json'):
            copy(Path('/home/agent/ndu_continuation_evidence_r2')/name,diagnostics_source/name)
        for name in ('publication_record','expected_data_identity'):
            record = release[name]
            target = checkout/record['git_path']
            copy(Path(record['local_path']),target)
            record['local_path'] = str(target)
        for study in ('r2_result','r3_result'):
            for record in release[study].values():
                target = checkout/record['git_path']
                shutil.copytree(record['local_path'],target,dirs_exist_ok=True)
                record['local_path'] = str(target)
        local_index = checkout/'release_index.json'
        local_index.write_text(json.dumps(release,indent=2,sort_keys=True)+'\n')
        args = SimpleNamespace(release_index=local_index,r2_source=r2_source,r2_method=r2_source/'method.py',
            joint_source=joint_source,eval_source=eval_source,restored_root=BRIDGE/'restored',
            legacy_source=BRIDGE/'legacy_source',old_cloud_index=BRIDGE/'root_moment_improvement_20261227/cloud_source_v3_network/CLOUD_SOURCE_INDEX.json',
            diagnostics_source=diagnostics_source,resume_receipt=None,resume_artifact=None,output=output/'paired_workers')
        base = module(eval_source/'build_evaluation_workers.py','clean_base_builder')
        paired = module(eval_source/'build_paired_evaluation_workers.py','clean_paired_builder')
        with contextlib.redirect_stdout(io.StringIO()):
            paired.build(args)
        rebuilt = json.loads((args.output/'PAIRED_WORKER_INDEX.json').read_text())
        assert set(rebuilt) == set(original_index) and len(rebuilt) == 9
        changes = {}
        for name, record in rebuilt.items():
            old = original_index[name]['configuration']
            new = record['configuration']
            assert set(old) == set(new)
            differences = {key for key in old if old[key] != new[key]}
            assert differences == ALLOWED_DIFFERENCES, differences
            assert {k:v for k,v in old.items() if k not in ALLOWED_DIFFERENCES} == {k:v for k,v in new.items() if k not in ALLOWED_DIFFERENCES}
            # Bytewise normalization also verifies all executable worker code.
            old_source = (HERE/'cloud_paired_evaluation_v2'/name).read_bytes()
            assert hashlib.sha256(old_source).hexdigest() == original_index[name]['sha256']
            assert len(old_source) == original_index[name]['bytes']
            new_source = (args.output/name).read_bytes()
            normalized = new_source
            for key in sorted(ALLOWED_DIFFERENCES):
                assert len(old[key]) == len(new[key]) == 64
                normalized = normalized.replace(new[key].encode(),old[key].encode())
            assert normalized == old_source
            changes[name] = sorted(differences)
        # The prepare phase must also build without any prepublication directory.
        options = SimpleNamespace(**vars(args))
        options.phase,options.output = 'prepare',output/'prepare_worker'
        with contextlib.redirect_stdout(io.StringIO()):
            base.build(options)
        prepare = json.loads((options.output/'EVALUATION_WORKER_INDEX.json').read_text())
        assert len(prepare) == 1
        # A missing canonical seed qualification fails closed; no old layout exists.
        missing = eval_source/'qualification/seed_3301.json'
        saved = missing.read_bytes()
        missing.unlink()
        options.phase,options.output = 'evaluate',output/'missing_qualification_negative'
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                base.build(options)
        except FileNotFoundError as error:
            assert str(missing) in str(error)
            missing_rejected = True
        else:
            raise AssertionError('Missing published qualification was accepted')
        missing.write_bytes(saved)
        tampered = eval_source/'qualification/seed_2207.json'
        tampered.write_bytes(tampered.read_bytes()+b'\n')
        options.output = output/'changed_qualification_negative'
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                base.build(options)
        except ValueError as error:
            assert 'frozen source/candidate identity' in str(error)
            tamper_rejected = True
        else:
            raise AssertionError('Changed qualification bytes were accepted')
    receipt = {'schema':'hepta.ndu.clean-published-layout-builder-qualification.v2','passed':True,
        'clean_layout_has_only_published_qualification_paths':True,'paired_workers_rebuilt':9,'prepare_workers_rebuilt':1,
        'scientific_configurations_unchanged':True,'worker_code_equal_after_only_declared_identity_normalization':True,
        'allowed_operation_identity_differences':sorted(ALLOWED_DIFFERENCES),'changed_fields':changes,
        'missing_canonical_qualification_rejected':missing_rejected,'modified_qualification_bytes_rejected':tamper_rejected,
        'dataset_or_model_or_generated_worker_executed':False,'original_executed_v2_workers_modified':False,
        'source_sha256':{name:sha(HERE/name) for name in ('build_evaluation_workers.py','build_paired_evaluation_workers.py','qualify_clean_checkout_builders.py')},
        'frozen_old_paired_worker_index_sha256':sha(HERE/'cloud_paired_evaluation_v2/PAIRED_WORKER_INDEX.json'),
        'new_reproduction_worker_index_sha256':sha(output/'paired_workers/PAIRED_WORKER_INDEX.json')}
    (output/'CLEAN_CHECKOUT_QUALIFICATION.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':True,'paired_workers':9,'prepare_workers':1,'negative_controls':2}))


if __name__ == '__main__':
    main()
