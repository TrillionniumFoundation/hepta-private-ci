"""Freeze reviewed storage qualification and manufactured NDU numerical source."""
from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize

B = Path(__file__).resolve().parent
S = B / 'root_stage466'
BASE = 'experiments/multimodal_output_portfolio/'
P = {
 'retention': BASE + 'four_modal_training_20261227/segmented_retention_source_v1',
 'retention_peer': BASE + 'four_modal_training_20261227/segmented_retention_peer_v1',
 'retention_static': BASE + 'four_modal_training_20261227/segmented_retention_static_actual_v1',
 'numeric_original': BASE + 'proofs_20261227/multinoise_numeric_original_v1',
 'numeric_review': BASE + 'proofs_20261227/multinoise_numeric_review_v2',
 'numeric_root': BASE + 'proofs_20261227/multinoise_numeric_root_admission_v2',
 'numeric_directory': BASE + 'proofs_20261227/multinoise_numeric_directory_actual_v1',
 'multinoise_peer': BASE + 'proofs_20261227/multinoise_cubature_peer_v1',
 'multinoise_scope': BASE + 'proofs_20261227/multinoise_scope_clarification_v1',
 'prospective': BASE + 'four_modal_training_20261227/prospective_evaluation_metadata_v1',
 'public_peer': BASE + 'four_modal_training_20261227/public_input_actual_metadata_peer_v1',
 'workspace': BASE + 'verification_stage466/workspace_recovery',
 'disk': BASE + 'verification_stage466/derived_copy_cleanup',
 'verification': BASE + 'verification_stage466/publication',
}

def load(p):
    return json.loads(Path(p).read_bytes())

def main():
    S.mkdir(exist_ok=True)
    assert not (S / 'PUBLICATION_STATE.json').exists(), 'Resume immutable publication'
    h.S = S
    h.F = S / 'files'
    h.mapping = {}
    h.add = add_ref
    prior = load(B / 'root_stage465/PUBLICATION_STATE.json')
    assert prior['verified'] and prior['commit'] == '4f4e6f54d4222a8b6762e634b3176c9efd999d2d'
    assert load(B / 'root_mm4_fragmentation_actual_v1/ROOT_STATIC_ACTUAL_REVIEW.json')['passed']
    assert load(B / 'root_ndu_multinoise_source_admission_v2/ROOT_SOURCE_REVIEW.json')['passed']
    roots = {
      'retention': 'runtime_hia_multimodal_retention_v1',
      'retention_peer': 'repo_audit_modal4_retention_peer_v1',
      'retention_static': 'root_mm4_fragmentation_actual_v1',
      'numeric_original': 'root_ndu_multinoise_numeric_v1',
      'numeric_review': 'runtime_hia_multinoise_numeric_review_v1',
      'numeric_root': 'root_ndu_multinoise_source_admission_v2',
      'numeric_directory': 'root_ndu_multinoise_numeric_actual_v1',
      'multinoise_peer': 'repo_audit_multinoise_review_v1',
      'multinoise_scope': 'root_ndu_multinoise_followup_v1',
      'prospective': 'repo_audit_prospective_evaluation_metadata_v1',
      'public_peer': 'repo_audit_modal4_input_actual_metadata_review_v1',
      'workspace': 'root_workspace_recovery_v1',
      'disk': 'root_disk_recovery_466',
    }
    for key, root in roots.items():
        h.directory(P[key], B / root)
    for name in ('build_stage466.py', 'review_stage466_sources.py', 'publication_finalize.py'):
        h.add(P['verification'] + '/' + name, B / name)
    now = load(S / 'TIME.json')['recorded_at_utc']
    ledger = load(prior['files'][BASE + 'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(schema='hepta.output-portfolio.research-blockers.v48', recorded_at_utc=now,
                  research_head=prior['commit'], source_observation_commit=prior['commit'],
                  all_original_blockers_closed=False, twenty_hours_continuous_research_claimed=False,
                  scheduled_continuation_tasks_created=0,
                  previous_ledger={'commit': prior['commit'], 'path': BASE + 'RESEARCH_BLOCKERS_20261225.json'})
    changes = {
      'continuous_time_ndu_profile': (
        'multinoise_derivation_peer_reviewed_bounded_numeric_v2_source_ready',
        '多噪声 2m 格式的独立审阅完成；严格旋转差异要求实际 z 非零，已补充范围澄清。两风险各自的制造解、正周期插值、固定两噪声、48次隐式二分及失败保全 v2 源完成根审阅。原 v1 未运行；首次固定数值 normal 尚待执行。',
        'numeric_review'),
      'true_four_modality_control_hamiltonian_and_allocation': (
        'segmented_retention_source_and_static_preparation_closed_pure8_actual_pending',
        '20文件分片/回读源与27类字段独立审阅通过；ROG静态物化1a2b6b9d475-d253-3c2bd成功，14 AST、完整280/0日志、3原JSON及当前归档SHA核对。尚未执行8组合成资格或A/R/B科学作业。A/R/B原包发现phase_id不一致与operator_preparation缺失，保留原包等待独立修订。',
        'retention_static')}
    for row in ledger['items']:
        if row['id'] in changes:
            status, message, key = changes[row['id']]
            row['status'] = status
            row['observed'] += '\nStage466: ' + message
            row['evidence'] = list(dict.fromkeys(row.get('evidence', []) + [P[key]]))
    ledger['current_source_and_agent_observations'] = {
      'pure8': 'Exact source, static normal and independent peer closed; first synthetic qualification not yet run.',
      'numerical': 'Fixed two-noise manufactured HJB v2 published before first bounded run; zero new model/target/encoder/native calls.',
      'four_modal_wrapper': 'Original complete A/R/B source held on two deterministic ABI failures; independent revision in progress, zero science.',
      'prospective': 'P17/P37 absent in two frozen cohorts; all-history exposure remains unknown. Prospective contract is metadata only.',
      'workspace': 'Recovered; only verified reconstructable Git GROUP copies and Python bytecode caches removed; unique source/evidence retained.',
      'prior_actual_quality': 'T shared static equals Direct; dynamic lower. Development rows; no foundation-model or global-training-optimum claim.',
      'cloud_actual': 'Last explicit Colab busy/Kaggle HTTP_ERROR; no ready allocation claimed.',
      'main_and_HIA_refs_changed': False,
      'all_original_blockers_closed': False}
    h.own(BASE + 'RESEARCH_BLOCKERS_20261225.json', h.enc(ledger))
    h.own(BASE + 'PROGRESS_466_ZH.md', (B / 'PROGRESS_466_ZH.md').read_bytes())
    finalize(466, prior, P, now)

if __name__ == '__main__':
    main()
