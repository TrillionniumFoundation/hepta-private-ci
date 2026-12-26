"""Create the explicit source/aggregate-only publication allowlist; no science."""
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parent / 'root/runs/confirmation_local_v1'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with (HERE/name).open('xb') as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    return pin(raw)


def main():
    stats_raw = (RUN/'work/science/STATISTICS_RESULT.json').read_bytes()
    assert pin(stats_raw)['sha256'] == '238d02121244a331ab0c4151f19c5e666502cd6ce01bc56653b8f18fadecfe2b'
    stats = json.loads(stats_raw)
    assert stats['completed'] and stats['worlds'] == 256 and not stats['production_adoption']
    write('CONFIRMATION_AGGREGATE.json', stats)
    failure_raw = (HERE/'adam_failure_diagnosis_v1/RESULT.json').read_bytes()
    failure = json.loads(failure_raw)
    failure.pop('arms')
    failure['complete_private_result'] = pin(failure_raw)
    write('ADAM_FAILURE_AGGREGATE.json', failure)
    obstruction_raw = (HERE/'Q147_TERMINAL_OBSTRUCTION.json').read_bytes()
    obstruction = json.loads(obstruction_raw)
    witness = obstruction.pop('first_witness')
    obstruction['private_witness_state'] = witness['state_pin']
    obstruction['complete_private_result'] = pin(obstruction_raw)
    write('Q147_TERMINAL_OBSTRUCTION_AGGREGATE.json', obstruction)
    names = '''RESULTS.zh.md NDU_Q147_MATHEMATICS.zh.md CONFIRMATION_AGGREGATE.json
ADAM_FAILURE_AGGREGATE.json Q147_TERMINAL_OBSTRUCTION_AGGREGATE.json
MATCHED_ADAM44_AGGREGATE.json MODEL_CANONICAL_IDENTITIES.json CANDIDATE_FAMILY_FREEZE.json
MATCHED_EVALUATION_PROTOCOL.json INPUT_RECOVERY_PROTOCOL.json TARGET012_RECOVERY_RECEIPT.json
AST_SERIALIZATION_COMPATIBILITY_V4.json GRADIENT_QUALIFICATION.json LAYOUT147_QUALIFICATION.json
MC_EXACT_RANKS_QUALIFICATION.json MINIMAL_AST_FEATURE_QUALIFICATION_V1.json
SIGNAL_FAILURE_QUALIFICATION_V3.json SHARD0_RECEIVE_RECEIPT.json
aggregate_development.py benchmark_confirmation_io.py build_cloud_adam.py build_confirm_private.py
cloud_adam_worker.py cloud_evidence.py cloud_features.py confirm256.py confirm256_cloud.py
confirmation_environment.py confirmation_statistics.py confirmation_worker.py development_data.py
diagnose_adam_failures.py environment_setup.py freeze_candidate_family.py freeze_history.py io_tools.py
matched_adam.py model_identities.py prepare_matched_inputs.py private_confirmation_entry.py
q147_terminal_obstruction.py qualify_ast_v4.py regenerate177.py restore_selected.py
verify_confirmation.py publish_phase1.py
cloud_development44_v3/BUILD_RECEIPT.json cloud_development44_v3/DEVELOPMENT44_PROTOCOL.json
cloud_development44_v4/BUILD_RECEIPT.json cloud_development44_v4/DEVELOPMENT44_PROTOCOL.json
confirmation_private_v1/BUILD_RECEIPT.json confirmation_private_v1/CONFIRMATION256_PROTOCOL.json
confirmation_private_v1/INPUT_MANIFEST.json confirmation_private_v1/CONFIRM_SOURCE.py
confirmation_review_v1/INDEPENDENT_REVIEW.json qualification_io_v1/BENCHMARK_RESULT.json
history/HISTORY_UNION_RECEIPT.json reference/evaluation/bootstrap_pmf.py
reference/evaluation/prospective_common.py reference/evaluation/prospective_worker.py
reference/evaluation/root_eval.py'''.split()
    assert len(names) == len(set(names))
    files = []
    for name in names:
        path = HERE/name
        assert path.is_file() and not path.is_symlink() and path.suffix in ('.py', '.json', '.md')
        files.append(dict(source=str(path), destination='neuron/'+name, **pin(path.read_bytes())))
    write('PUBLICATION_MANIFEST.json', dict(
        schema='hepta-neuron-phase1-publication-allowlist-v1',
        files=files, total_bytes=sum(row['bytes'] for row in files),
        raw_private_artifacts_included=False, scientific_reexecution=False,
        source_statistics=pin(stats_raw), new_worlds=0, model_forwards=0, gradients=0,
        exclusions=['weights', 'worlds', 'H', 'raw actions', 'full graphs', 'full PMFs',
                    'entropy tape', 'semantic signature list', 'embedded cloud development launchers'],
        publication_requires_parent_serialization=True))
    print(json.dumps(dict(files=len(files), bytes=sum(row['bytes'] for row in files),
                         manifest=str(HERE/'PUBLICATION_MANIFEST.json'))))


if __name__ == '__main__':
    main()
