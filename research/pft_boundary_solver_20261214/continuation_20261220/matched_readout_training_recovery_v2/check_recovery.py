"""Synthetic recovery checks; never opens actual candidate arrays or a model."""
from __future__ import annotations

import ast
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

import numpy as np
import prepare_registered_inputs as prep
import run_recovery_study as gate

SOURCE = Path(__file__).resolve().parent


def run_checks():
    start = time.perf_counter()
    records = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        records.append({'name':name, 'passed':True})
    def rejects(function):
        try:
            function()
        except ValueError:
            return True
        return False
    sha = lambda data: hashlib.sha256(data).hexdigest()
    original_bytes = (SOURCE/'ORIGINAL_SOURCE_FREEZE.json').read_bytes()
    check('original_freeze_is_exact_published_bytes', sha(original_bytes)=='3d409636145fe5744d4654df668b7187b2406bb9e8dd0370e6e46e1dea17acb8')
    original = json.loads(original_bytes)
    for name in ('matched_readout.py','run_registered_arrays.py','run_registered_study.py',
                 'PROTOCOL.json','check_synthetic.py','check_independent_review.py',
                 'SOURCE_REFERENCES.json','THEORY_ZH.md','README_ZH.md'):
        check('byte_identical_original_'+name, sha((SOURCE/name).read_bytes())==original['files'][name])
    old = (SOURCE/'ORIGINAL_PREPARER.py.txt').read_text()
    check('original_preparer_exact', sha(old.encode())==original['files']['prepare_registered_inputs.py'])
    before = {n.name:ast.dump(n, include_attributes=False) for n in ast.parse(old).body if isinstance(n, ast.FunctionDef)}
    after_text = (SOURCE/'prepare_registered_inputs.py').read_text()
    after = {n.name:ast.dump(n, include_attributes=False) for n in ast.parse(after_text).body if isinstance(n, ast.FunctionDef)}
    check('all_preparation_function_names_preserved', set(before)==set(after))
    for name in before:
        if name != 'terminal_metadata':
            check('unchanged_preparation_function_'+name, before[name]==after[name])
    old_terminal = next(n for n in ast.parse(old).body if isinstance(n, ast.FunctionDef) and n.name=='terminal_metadata')
    expected_terminal = ast.get_source_segment(old, old_terminal)
    expected_terminal = expected_terminal.replace("Path(flag_value(argv, '--model')).resolve() != model.resolve()", "Path(flag_value(argv, '--model')).resolve() != ORIGINAL_MODEL_IDENTITY")
    expected_terminal = expected_terminal.replace("Path(flag_value(argv, '--output')).resolve() != (UPSTREAM/(case_id+'_run_v1')).resolve()", "Path(flag_value(argv, '--output')).resolve() != ORIGINAL_UPSTREAM_IDENTITY/(case_id+'_run_v1')")
    expected_terminal = expected_terminal.replace("str((UPSTREAM/'run_model_experiment.py').resolve()) not in argv", "str(ORIGINAL_UPSTREAM_IDENTITY/'run_model_experiment.py') not in argv")
    check('terminal_function_changes_only_identity_paths', ast.dump(ast.parse(expected_terminal).body[0],include_attributes=False)==after['terminal_metadata'])
    check('storage_is_current_checkout_sibling', prep.UPSTREAM==prep.SOURCE.parent/'probability_resume_v2')
    check('receipt_upstream_identity_still_original', str(prep.ORIGINAL_UPSTREAM_IDENTITY)=='/workspace/scratch/4864fb75520e/repo/research/pft_boundary_solver_20261214/continuation_20261220/probability_resume_v2')
    check('receipt_model_identity_still_original', str(prep.ORIGINAL_MODEL_IDENTITY)=='/workspace/scratch/4864fb75520e/model_cache/pythia-14m')
    recovery = json.loads((SOURCE/'RECOVERY_PROTOCOL.json').read_text())
    check('original_three_prepared_archives_pinned', recovery['prepared_archive_sha256']==gate.EXPECTED_ARCHIVES)
    check('same_27_plan_no_resume_and_no_independent_confirmation', recovery['registered_new_workers']==27 and recovery['resume_or_selective_completion_of_original'] is False and recovery['independent_confirmation'] is False)
    with tempfile.TemporaryDirectory(prefix='pft-recovery-synthetic-') as temporary:
        root = Path(temporary)
        manifest_path = root/'REGISTERED_INPUTS.json'
        manifest = {'cases':{}, 'upstream_source_commit':recovery['historical_upstream_commit'],
                    'upstream_source_freeze_sha256':recovery['historical_upstream_source_freeze_sha256']}
        pins = {}
        for number, case_id in enumerate(('case_01','case_02','case_03')):
            archive = root/(case_id+'.npz')
            archive.write_bytes(b'SYNTHETIC RAW BYTE FIXTURE NOT A NUMPY ARCHIVE '+bytes([number]))
            pins[case_id] = sha(archive.read_bytes())
            manifest['cases'][case_id] = {'archive':archive.name, 'archive_sha256':pins[case_id]}
        synthetic_protocol = copy.deepcopy(recovery)
        synthetic_protocol['prepared_archive_sha256'] = pins
        (root/'RECOVERY_PROTOCOL.json').write_text(json.dumps(synthetic_protocol))
        with patch.object(gate,'SOURCE',root), patch.object(gate,'EXPECTED_ARCHIVES',pins), \
             patch.object(gate,'validate_manifest',return_value=manifest), \
             patch.object(np,'load',side_effect=AssertionError('no NPZ members allowed in gate')):
            check('gate_accepts_exact_three_synthetic_byte_archives', gate.validate_recovery_inputs(manifest_path,'synthetic',{}) is manifest)
            target = root/'case_02.npz'
            old_bytes = target.read_bytes(); target.write_bytes(old_bytes+b'corruption')
            check('gate_rejects_changed_archive_bytes', rejects(lambda:gate.validate_recovery_inputs(manifest_path,'synthetic',{})))
            target.write_bytes(old_bytes)
            manifest['cases']['case_01']['archive_sha256']='0'*64
            check('gate_rejects_changed_manifest_archive_identity', rejects(lambda:gate.validate_recovery_inputs(manifest_path,'synthetic',{})))
            manifest['cases']['case_01']['archive_sha256']=pins['case_01']
            manifest['upstream_source_commit']='0'*40
            check('gate_rejects_changed_historical_commit', rejects(lambda:gate.validate_recovery_inputs(manifest_path,'synthetic',{})))
            manifest['upstream_source_commit']=recovery['historical_upstream_commit']
            synthetic_protocol['prepared_archive_sha256']={}
            (root/'RECOVERY_PROTOCOL.json').write_text(json.dumps(synthetic_protocol))
            check('gate_rejects_changed_protocol_pins', rejects(lambda:gate.validate_recovery_inputs(manifest_path,'synthetic',{})))
        for label, returncode, study_complete, quality, expected_complete, expected_success, expected_exit in (
                ('success',0,True,True,True,True,0),
                ('quality_failed_complete_plan',2,True,False,True,False,2),
                ('incomplete_plan',2,False,False,False,False,1)):
            output = root/label
            commit, freeze, manifest_sha = '1'*40, '2'*64, '3'*64
            registration = {'source_commit':commit, 'freeze_sha256':freeze}
            class Child:
                pid = -99999
                def wait(self,timeout=None): return returncode
                def poll(self): return returncode
            def start_child(command, **kwargs):
                output.mkdir()
                study = {'source_commit':commit,'source_freeze_sha256':freeze,
                    'input_manifest_sha256':manifest_sha,'records':[{}]*27,
                    'integrity_errors':[],'complete':study_complete,
                    'summary':{'all_primary_pairs_matched':quality}}
                (output/'STUDY_RESULTS.json').write_text(json.dumps(study))
                return Child()
            argv = ['run_recovery_study.py','--source-commit',commit,'--input-manifest',str(manifest_path),
                    '--input-manifest-sha256',manifest_sha,'--output',str(output)]
            exit_code = 0
            with patch.object(sys,'argv',argv), patch.object(gate,'validate_source',return_value=registration), \
                 patch.object(gate,'validate_recovery_inputs',return_value={}), \
                 patch.object(gate.subprocess,'Popen',side_effect=start_child), \
                 patch.object(gate.os,'killpg',side_effect=AssertionError('no actual process signalling')), \
                 contextlib.redirect_stdout(io.StringIO()):
                try: gate.main()
                except SystemExit as exc: exit_code=exc.code
            receipt = json.loads(output.with_name(output.name+'_RECOVERY_EXECUTION.json').read_text())
            check('separates_execution_and_scientific_success_'+label,
                receipt['complete'] is expected_complete and receipt['scientific_success'] is expected_success and exit_code==expected_exit)
    check('no_torch_imported', 'torch' not in sys.modules)
    report = {'schema':'pft.matched-readout-recovery-synthetic.v2','passed':True,
        'check_count':len(records),'records':records,'actual_candidate_array_reads':0,
        'actual_model_calls':0,'actual_scientific_worker_processes':0,
        'wall_seconds':time.perf_counter()-start,
        'source_sha256':{name:sha((SOURCE/name).read_bytes()) for name in
            ('prepare_registered_inputs.py','check_preparation.py','run_recovery_study.py','check_recovery.py','RECOVERY_PROTOCOL.json')},
        'scope':'Original source preservation, portable storage/immutable identity separation, synthetic archive integrity and mocked terminal controller outcomes.'}
    print(json.dumps(report,ensure_ascii=False,allow_nan=False))
    return report


if __name__=='__main__':
    run_checks()
