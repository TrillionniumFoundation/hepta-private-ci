"""Metadata/AST preparation only. It must never import the six new modules."""
from pathlib import Path
import ast
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parent
WORKSPACE = Path('/workspace/scratch/29c21622cfa1')
REPO = WORKSPACE / 'hepta-private-ci/experiments/multimodal_output_portfolio'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()
    path = ROOT / name
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise IOError('Metadata full readback differs')
    return pin(path)


def main():
    old = REPO / 'four_modal_training_20261227/recovery_source_v2r2/source'
    joint = REPO / 'supervised_joint_once_20261227_9325/frozen_source'
    direct = REPO / 'supervised_direct_once_20261227_9325/frozen_source'
    dependency_paths = {
        'recovery_source_manifest': old / 'SOURCE_MANIFEST.json',
        'joint_source_manifest': joint / 'SOURCE_MANIFEST.json',
        'Direct_source_manifest': direct / 'SOURCE_MANIFEST.json',
        'shared_checkpoint_metadata': joint / 'CHECKPOINT_METADATA.json',
        'public_binding': REPO / 'four_modal_training_20261227/generation_A_actual_v2r1/ROOT_PUBLIC_INPUT_BINDING.json',
        'memory_codec': old / 'vendor/memory_codec.py',
        'neural_media_codecs': old / 'vendor/neural_media_codecs.py',
        'modal_finite_objective': old / 'core/modal_finite_objective.py',
        'modal_native_adapter': old / 'core/modal_native_adapter.py',
        'modal_proposals': old / 'core/modal_proposals.py',
        'text_block': old / 'vendor/text_block.py',
        'natural400_heads': old / 'vendor/natural400_heads.py',
        'learned_mass_readout': old / 'vendor/learned_mass_readout.py',
        'StateStep_ABI': old / 'vendor/hcsn_weighted_adapter.py',
        'input_admission': old / 'research/mm4_inputs.py',
        'joint_live_reverse': joint / 'mm4_live_reverse.py',
        'joint_frozen_alignment': joint / 'frozen_alignment.py',
        'joint_old_SmoothTerminal': joint / 'supervised_terminal.py',
        'original_block_direction': joint / 'once_support.py',
        'joint_runner': joint / 'run_supervised_once.py',
        'Direct_live': direct / 'direct_live.py',
        'Direct_target_exports': direct / 'direct_target_cache.py',
        'Direct_support': direct / 'direct_support.py',
        'Direct_runner': direct / 'run_direct_once.py',
    }
    dependencies = {key: {'path': str(path), 'repo_relative': path.relative_to(REPO).as_posix(), **pin(path)}
        for key, path in dependency_paths.items()}
    save('DEPENDENCIES.json', {'schema': 'ndu.mm4.hard-lower.dependencies.v1',
        'files': dependencies, 'runtime_source_guard': 'future live outer must verify complete original manifests before importing',
        'original_sources_copied_or_modified': False,
        'new_pure_qualification_uses_only_own_lower_math_and_standard_library': True})
    selected = [
        ('RESEARCH_BLOCKERS_20261225.json', 'parsed header/43 item identities and selected relevant observed/evidence fields; not a claim of complete historical-ledger semantic review'),
        ('hepta_conditional_target_law_20261225/THEORY_ZH.md', 'full theory'),
        ('hepta_conditional_target_law_20261225/target_law.py', 'full source'),
        ('dynamic_ndu_interface_20261225/DYNAMIC_NDU_INTERFACE_ZH.md', 'full theory'),
        ('proofs_20261227/encoder_information_and_adaptive_value_v1/ENCODER_AND_ADAPTIVE_VALUE_ZH.md', 'full theory'),
        ('bayes_weighted_interface_20261225/joint_types.py', 'full source'),
        ('bayes_weighted_interface_20261225/joint_forward.py', 'full source'),
        ('conditional_moment_training_20261226/THEORY_ZH.md', 'full theory'),
        ('codec_risk_transfer_20261225/THEORY_ZH.md', 'full theory'),
        ('supervised_sse_terminal_20261227_9325/README_ZH.md', 'full declared-objective scope'),
    ]
    reads = []
    for name, scope in selected:
        path = REPO / name
        reads.append({'path': str(path), 'scope': scope, **pin(path)})
    partial = {
        'joint_live_reverse': 'current selected _terminal/forward/pullback/native-preference ABI; prior full-source peer/actual retained, not newly rerun',
        'learned_mass_readout': 'owner/range, output and validate branches only',
        'StateStep_ABI': 'dataclass fields only',
        'joint_runner': 'current target-binding/terminal/step integration and prior full study review; no new actual evaluation',
        'Direct_runner': 'current export/baseline/terminal/proposal integration and prior full Direct review',
        'recovery_source_manifest': 'complete byte identity/metadata only',
        'joint_source_manifest': 'complete byte identity/metadata only',
        'Direct_source_manifest': 'complete byte identity/metadata only',
        'shared_checkpoint_metadata': 'complete metadata, no NPZ arrays decoded',
        'public_binding': 'complete metadata/provenance; no payload read',
    }
    for key, descriptor in dependencies.items():
        reads.append({**descriptor, 'scope': partial.get(key, 'complete source text read in this task')})
    save('READ_LIST.json', {'schema': 'ndu.mm4.hard-lower.source-read-scope.v1', 'files': reads,
        'no_new_target_body_media_embedding_array_reads': True,
        'local_ledger_version': 'v53/source9cb1434f; stale with respect to later joint/Direct actuals, not overwritten'})
    compiled = []
    imports = {}
    for path in sorted((ROOT / 'source').glob('*.py')):
        source = path.read_text()
        tree = ast.parse(source, filename=str(path))
        compile(tree, str(path), 'exec')
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.append(node.module)
        name = path.relative_to(ROOT).as_posix()
        compiled.append({'path': name, **pin(path), 'AST': True, 'compile_only': True})
        imports[name] = sorted(set(names))
    checks = []
    def check(name, predicate):
        checks.append({'name': name, 'passed': bool(predicate)})
        if not predicate:
            raise AssertionError(name)
    check('six_new_runtime_modules', len(compiled) == 6)
    check('pure_math_imports', imports['source/lower_math.py'] == ['fractions'])
    check('qualifier_imports', imports['source/qualify_lower.py'] == ['fractions', 'lower_math'])
    check('no_numpy_in_pure_runner_import_closure', 'numpy' not in imports['source/run_once.py'])
    protocol = json.loads((ROOT / 'PROTOCOL.json').read_bytes())
    check('fixed8', protocol['groups'] == ['Q01','Q02','Q03','Q04','Q05','Q06','Q07','Q08'])
    check('fixed33_25_8', (protocol['expected_named_requests'], protocol['expected_successful_returns'], protocol['expected_rejections']) == (33,25,8))
    check('source_only_status', protocol['status'] == 'SOURCE_ONLY_NOT_EXECUTED')
    check('public_binding_byte_pin', dependencies['public_binding']['bytes'] == 6220 and dependencies['public_binding']['sha256'] == '170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d')
    check('original_memory_codec_pin', dependencies['memory_codec']['sha256'] == '179c91f3ebc4d64deaa11659b01780238ab3d01087a3a339fae5cb3de2d93ca3')
    check('original_quality_codec_pin', dependencies['neural_media_codecs']['sha256'] == '434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f')
    code = (ROOT / 'source/lower_live_port.py').read_text()
    check('existing_full_reverse_used', 'reverse.forward(' in code and 'reverse.pullback(' in code)
    check('existing_Direct_reverse_used', 'direct_live.forward(' in code and 'direct_live.pullback(' in code)
    check('original_update_used', code.count('proposals.propose(') == 2 and code.count('old_update.directions_from_bars(') == 2)
    check('no_actual_directory', not (ROOT / 'actual_v1').exists())
    save('STATIC_CHECK.json', {'schema': 'ndu.mm4.hard-lower.static-source-review.v1',
        'passed': True, 'new_AST_compile_only': compiled, 'imports': imports, 'checks': checks,
        'new_candidate_imports': 0, 'candidate_function_calls': 0, 'qualification_runs': 0,
        'new_model_codec_native_target_encoder_calls': 0, 'Git_H_calls': 0,
        'not_a_numerical_or_live_qualification': True})
    files = {path.relative_to(ROOT).as_posix(): pin(path) for path in sorted(ROOT.rglob('*')) if path.is_file()}
    mf_pin = save('SOURCE_MANIFEST.json', {'schema': 'ndu.mm4.hard-lower.source-manifest.v1',
        'state': 'SOURCE_ONLY_NOT_EXECUTED', 'files': files})
    archive_path = ROOT / 'SOURCE_ONLY.original.zip'
    members = tuple(sorted(files)) + ('SOURCE_MANIFEST.json',)
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in members:
            info = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, (ROOT/name).read_bytes())
    with archive_path.open('rb') as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(archive_path) as archive:
        if tuple(archive.namelist()) != members:
            raise AssertionError('source archive member order')
        for name in members:
            if archive.read(name) != (ROOT/name).read_bytes():
                raise AssertionError('source archive full byte/CRC readback')
    persistent = WORKSPACE / 'ndu_hard_lower_terminal_SOURCE_ONLY.original.zip'
    raw = archive_path.read_bytes()
    with persistent.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if persistent.read_bytes() != raw:
        raise AssertionError('persistent source archive byte readback')
    handoff = {'schema': 'ndu.mm4.hard-lower.handoff.v1', 'status': 'SOURCE_ONLY_NOT_EXECUTED',
        'canonical_root': str(WORKSPACE/'ndu_task_consistent_hard_lower_terminal_v1'),
        'physical_root': str(ROOT), 'source_manifest': mf_pin, 'payload_members': len(files),
        'source_archive': {'path': str(persistent), **pin(persistent), 'members': len(members), 'full_EOF_CRC_byte_readback': True},
        'theory': pin(ROOT/'THEORY_ZH.md'), 'interface': pin(ROOT/'INTERFACE_ZH.md'),
        'protocol': pin(ROOT/'PROTOCOL.json'), 'static': pin(ROOT/'STATIC_CHECK.json'),
        'new_source_imports_or_candidate_calls': 0, 'new_model_codec_native_encoder_target_calls': 0,
        'root_run_entry': 'python ROOT/source/run_once.py ROOT '+mf_pin['sha256']+' ABSOLUTE_NEW_OUTPUT',
        'next_fixed_pure_matrix': {'groups':8,'requests':33,'returns':25,'expected_rejections':8},
        'live': {'terminal_and_existing_reverse_update_ports_implemented': True,
            'complete_new_live_outer_normal_artifact_budget_closed': False,
            'same_original_before_start_and_independent_Direct_required': True,
            'target_scope':'P18_08/P31_06 already exposed development only',
            'gain_or_generalization_claimed': False},
        'prior_frozen_packages_modified': False,
        'preserved_draft_before_shm_move': str(WORKSPACE/'ndu_task_consistent_hard_lower_terminal_v1_PRE_SHM_DRAFT'),
        'metadata_relocation_record': str(WORKSPACE/'ndu_hard_lower_DRAFT_RELOCATION.original.json')}
    handoff_pin = save('HANDOFF.json', handoff)
    for path in ROOT.rglob('*'):
        if path.is_file():
            path.chmod(0o444)
    persistent.chmod(0o444)
    print(json.dumps({'HANDOFF': handoff_pin, 'source_manifest': mf_pin,
        'payload_members': len(files), 'source_archive': {'path': str(persistent), **pin(persistent)},
        'AST_compile_only': len(compiled), 'metadata_checks': len(checks),
        'candidate_imports_calls': 0, 'science_runs': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
