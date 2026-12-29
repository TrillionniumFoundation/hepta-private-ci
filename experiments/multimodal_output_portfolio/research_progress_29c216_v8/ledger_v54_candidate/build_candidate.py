"""Metadata-only ledger amendment. No candidate/scientific imports or calls.

Reads the exact saved v53 ledger and public receipts/reviews. Writes only this
owned directory. Root retains authority over publication and shared tracker.
"""
from pathlib import Path
import copy
import hashlib
import json
import os

W = Path('/workspace/scratch/29c21622cfa1')
OUT = Path(__file__).resolve().parent
BASE = W / 'hepta-private-ci/experiments/multimodal_output_portfolio/RESEARCH_BLOCKERS_20261225.json'
BASE_SHA = 'a8e2e7aec12a7de74a1022590d966579a5ac4b279588eecb4647f21d59078073'
EVIDENCE = {
    'publication_v7': 'root_progress_publication_v7/PUBLISHED.json',
    'progress_v7': 'root_research_progress_v7/PROGRESS.json',
    'text_result': 'root_text_full_readonly_actual_v1/READBACK_RESULT.json',
    'text_complete': 'root_text_full_readonly_actual_v1/ROOT_COMPLETE_READBACK.json',
    'text_values': 'root_text_full_readonly_actual_v1/SAVED_HARD_SMOOTH_AND_FEES.json',
    'text_fee_relations': 'root_text_full_readonly_actual_v1/ACTUAL_FEE_RELATIONS.json',
    'poisson_handoff': 'repo_audit_poisson_horizon_actual_peer_v1/HANDOFF.json',
    'poisson_result': 'repo_audit_poisson_horizon_actual_peer_v1/actual_readback_v1/RESULT.json',
    'hia_final': 'root_q13_hia_composed_service_v1/NATIVE_VERIFY_00_FINAL.original.json',
    'hia_evidence': 'root_q13_hia_composed_service_v1/NATIVE_EVIDENCE_00.complete.json',
    'hia_scope': 'runtime_hia_q13_native_unknown_review_v1/FIRST_OBSERVATION.json',
    'main_retention_publication': 'root_native_retention_adoption_v1/PUBLISHED.json',
    'main_retention_review': 'root_native_retention_adoption_v1/ROOT_REVIEW.json',
    'main_retention_compatibility': 'repo_audit_native_renewal_compatibility_v1/HANDOFF.json',
    'main_delta': 'repo_audit_main_0ee2e9_uncovered_v1/HANDOFF.json',
    'new7_handoff': 'repo_audit_new7_scoring_actual_peer_v1/HANDOFF.json',
    'new7_review': 'repo_audit_new7_scoring_actual_peer_v1/REVIEW_ZH.md',
    'hard_lower_peer': 'repo_audit_task_consistent_hard_lower_terminal_peer_v1/HANDOFF.json',
    'hard_lower_review': 'repo_audit_task_consistent_hard_lower_terminal_peer_v1/REVIEW.json',
    'hard_lower_source': 'ndu_task_consistent_hard_lower_terminal_v1/HANDOFF.json',
}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_raw(name, raw):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise IOError('Metadata readback differs: ' + name)
    return pin(raw)


def save(name, value):
    return write_raw(name, (json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     indent=2) + '\n').encode())


def main():
    original = BASE.read_bytes()
    if pin(original) != {'bytes': 159479, 'sha256': BASE_SHA}:
        raise ValueError('Actual v53 source changed; no silent rebase')
    base = json.loads(original)
    if base['schema'] != 'hepta.output-portfolio.research-blockers.v53' or len(base['items']) != 43:
        raise ValueError('Original schema/count differs')
    write_raw('ORIGINAL_V53.json', original)
    evidence, values = {}, {}
    for key, rel in EVIDENCE.items():
        raw = (W / rel).read_bytes()
        suffix = '.json' if rel.endswith('.json') else '.md'
        local = 'evidence/' + key + suffix
        evidence[key] = {'source_path': str(W / rel), 'snapshot': local,
                         **write_raw(local, raw)}
        if suffix == '.json':
            values[key] = json.loads(raw)

    pub, text, text_complete = values['publication_v7'], values['text_result'], values['text_complete']
    poisson, ph = values['poisson_result'], values['poisson_handoff']
    hia, hias = values['hia_evidence'], values['hia_scope']
    mainpub, mr = values['main_retention_publication'], values['main_retention_review']
    n7, lower = values['new7_handoff'], values['hard_lower_review']
    if not (pub['pushed_commit'] == '8b078127ccd8f9a14ec20ab01a80dd0cafdfbcb8'
            and pub['exact_native_tree_and_remote_tree_equal'] is True):
        raise ValueError('V7 publication receipt differs')
    if not (text['passed'] is True and text['checks'] == 12540
            and text['logical_graphs'] == 458 and text['CAS_blobs'] == 1230
            and text['named_calls'] == 201 and text['new_payloads_checked'] == 8
            and text['saved_logit_word_comparisons'] == 752 and text['unchanged_IAV_payloads'] == 6):
        raise ValueError('Actual text readback counts differ')
    if not (poisson['status'] == 'PASS' and poisson['counts']['requested'] == 4767
            and poisson['counts']['returned'] == 4767 and poisson['counts']['records'] == 10249
            and poisson['counts']['checks'] == 48 and poisson['new_scientific_calls'] == 0):
        raise ValueError('Actual Poisson readback differs')
    if not (hia['proof_binding']['status'] == 'unknown'
            and hia['proof_binding']['execution_authority_granted'] is False
            and hias['normal_job'] == '1a2b9a4c588-49c7-17db'):
        raise ValueError('Official HIA UNKNOWN scope differs')
    obligations = [{k: r.get(k) for k in ('name', 'expected', 'result', 'reason_unknown')}
                   for r in hia['validation']['obligations']]
    if [r['result'] for r in obligations] != ['sat', 'unsat', 'unsat', 'unsat', 'unknown']:
        raise ValueError('Mixed proof outcomes differ')
    if not (mainpub['main_commit'] == 'a09f6a410113eea200c5d4651d1c61d8dc7e0fea'
            and mainpub['all_remote_files_match_reviewed_bytes'] is True
            and mainpub['runtime_files_modified'] == 1
            and mr['actual_real_native_model_scientific_calls'] == 0):
        raise ValueError('Published retention fix differs')
    if not (n7['new_S']['status'] == 'succeeded'
            and n7['primary']['joint_external_CE'] < n7['primary']['direct_fixed15_external_CE']
            and n7['context']['participants'] == 2 and n7['context']['videos'] == 7):
        raise ValueError('N7 original negative comparison differs')
    if lower['decision'] != 'ADMIT_FIXED_PURE_8' or lower['live_execution_decision'] != 'NOT_ADMITTED_PENDING_OUTER':
        raise ValueError('Hard lower source-only scope differs')

    candidate = copy.deepcopy(base)
    candidate['schema'] = 'hepta.output-portfolio.research-blockers.v54'
    candidate['previous_ledger'] = {'commit': base['source_observation_commit'],
                                  'path': 'experiments/multimodal_output_portfolio/RESEARCH_BLOCKERS_20261225.json'}
    # The base published research snapshot is exact; later local evidence is
    # explicitly not asserted to have been part of V7 at its source freeze.
    for key in ('research_head', 'last_observed_research_head', 'source_observation_commit'):
        candidate[key] = pub['pushed_commit']
    candidate['observed_at_utc'] = None
    candidate['recorded_at_utc'] = None
    candidate['all_original_blockers_closed'] = False
    candidate['status_semantics'] = ('qualified applies only to the stated finite implementation or mathematical profile; '
        'v54 is a local root-review candidate, not a published tracker or a current CI/resource observation')
    obs = candidate['current_source_and_agent_observations']
    obs.update({
        'candidate_state': 'LOCAL_CANDIDATE_PENDING_ROOT_REVIEW_PUBLICATION',
        'candidate_base_v53_sha256': BASE_SHA,
        'historical_header_fields': 'base_main/latest_main_integrated and ci_observation are preserved historical values, not new merge/CI observations; new UTC fields await root publication',
        'published_evidence_base': pub['pushed_commit'],
        'later_local_evidence': 'Poisson finite-horizon actual, mixed HIA UNKNOWN evidence, hard-lower source-only peer and main retention publication are independently pinned; not retroactively placed in the V7 freeze',
        'publication_preparation': 'Independent v54 candidate only. Original v53 exact bytes and all43 historical item contents preserved; no shared tracker/ref/index modification.',
        'prospective': 'N7 G/R/T/S and independent public review have actually completed. New Joint external CE .7092975779241191 is below pre-fixed independent Direct mask15 .7167445333863063. P17/P37 are two participant clusters with7 frozen windows; historic annotation exposure/pretraining unknown persists.',
        'cloud': 'Historical owned-T4/cloud failure and UNKNOWN records retained. Later CPU28/N7 completion does not prove current cloud readiness. No fresh provider, resource or environment observation in this ledger candidate.',
        'text_complete_readback': 'V7 publishes original static15 science plus independent12540-check full readback of458graphs/1230CAS/752words/8payloads and6 unchanged IAV payloads. Only two already exposed dev inputs.',
        'poisson_finite_horizon': 'Original job1a2b99cb4d3-49c7-177c success3300/0;4767 pairs/10249records/48checks and independent saved-data audit accepted. Separate absorbing-Poisson no-Stop profile; no new oracle or ODE solve by reviewer.',
        'HIA_proof': 'Official composed candidate lowering_refinement remains UNKNOWN: four completed contract/memory/stack/model-termination obligations, final Core-to-image equivalence timeout. No native execution/adoption authority; planned4512 cases not actual execution.',
        'main_retention_adoption': 'Root published exact main a09f6a410113eea200c5d4651d1c61d8dc7e0fea over0ee2e9: one runtime file plus retained evidence,14 hermetic infrastructure cases/198checks/18 fake callbacks/0real native. No full-main CI or timing improvement claim.',
        'development_scope': 'P18_08/P31_06 text and Poisson work are exposed development; N7 seven windows are2 clusters. No fresh IID never-exposed holdout or foundation-scale conclusion.',
        'main_and_HIA_refs_changed': False,
        'main_change_by_root_recorded_not_performed_by_candidate': True,
        'all_original_blockers_closed': False,
        'remaining_main_goal': ['joint encoder/generator/controller full-model training beyond frozen encoder and two-input editing',
            'fresh independent holdout with complete exposure history and participant-level isolation',
            'genuine learned image/audio/video semantic generation rather than unchanged byte preservation or bounded task features',
            'complete same-law recursive utility/domain/IEEE and ordinary product integration where claimed',
            'official HIA required proof and all authorized actual workloads'],
    })
    changed = []
    items = {r['id']: r for r in candidate['items']}

    def amend(identifier, status, text_note, keys):
        row = items[identifier]
        old_status = row['status']
        row['status'] = status
        row['observed'] += '\nPost-v53 explicit update (root-review candidate): ' + text_note
        refs = [evidence[k]['source_path'] for k in keys]
        row['evidence'].extend(p for p in refs if p not in row['evidence'])
        changed.append({'id': identifier, 'old_status': old_status, 'new_status': status,
                        'evidence_keys': keys, 'new_observation': text_note})

    amend('repository_scope', 'fixed_main0ee2e9_delta_reviewed_retention_fix_published_a09f6a41',
        'Main beab161→0ee2e9:42commits/256paths,79 complete new bodies and177 byte-identical prior bodies;25 AST-only and10103 saved-data predicates, no rerun. Root subsequently published a09f6a410113eea200c5d4651d1c61d8dc7e0fea with only native_renewal.py plus6 evidence paths. This is not every-line approval of all current repository files and does not claim a09 was merged into the research branch.',
        ['main_delta','main_retention_publication','main_retention_review'])
    amend('strong_static_training_comparison', 'independent_Direct_mask15_N7_comparison_complete_joint_external_CE_lower',
        'The new fixed-main N7 comparison is executed, not pending: Joint external CE .7092975779241191 < independent Direct mask15 .7167445333863063, difference -.00744695546218721. Joint NDU .6600817943065472 is a separate objective. Direct other15 masks are diagnostics, not post-target selection. Independent training/parameter capacity is retained, but the arms are not claimed to consume equal actual compute. Earlier T shared-static/Direct ties remain their own historical profile.',
        ['new7_handoff','new7_review'])
    amend('terminal_codec_transfer', 'old_finite_transfer_preserved_new_fixed_memory_hard_lower_source_only_admitted',
        'New MF2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479 proves a conditional fixed-memory-codec lower terminal: same UTF8 byte extent/no EOS, all missing ASCII labels, visible equality, complete N/D, exact saved F64 input words and local RNE arithmetic error. Joint is sum/8+min/2; floor/hinge/min boundaries reject ordinary VJP. Independent source peer ADMIT_FIXED_PURE_8 (33/25/8 planned),0 numerical runs by reviewer. Complete live outer/retention/target admission and actual hard before/after remain open; lower ascent does not imply hard improvement.',
        ['hard_lower_source','hard_lower_peer','hard_lower_review'])
    amend('natural_four_modalities', 'N7_actual_G_R_T_S_completed_fixed_comparison_negative_semantic_scope_open',
        'The later N7 pipeline actually completed withCPU28 and new7 G/R/T/S; new S job1a2b9143004-49c7-e91 success292/0,280bundles/1120payloads,2673named,7native sessions/28LINEARIZE/0VJP. Independent public review fully read43 public members and bound the separately successful133/32-member full admission. It did not reopen private target graphs. Two paid conditional leaves exceed the same Joint routed Stop;54 do not, so oldN2 all-paid dominance cannot be transferred. Main external-CE comparison is still negative against pre-fixed Direct mask15. No general raw-modality semantic or full-model learning result follows.',
        ['new7_handoff','new7_review'])
    amend('hia_backend_scope', 'composed_Q13_official_refinement_UNKNOWN_mixed_obligations_no_native_execution_authority',
        'Local Q13/refactoring and previous native numeric qualifications remain separate. Official composed request1a2b9a4c588-49c7-17db returned a completed service response whose lowering_refinement status is UNKNOWN, not PASS. The nonvacuous caller contract returned sat as expected; memory bounds,SysV preservation,model termination returned unsat as expected; final Core-to-image return/abort/caller-bytes query timed out/unknown. Evidence SHA0ba8b3a59b3781f96706455a794cadd07fafe6a9247cacf2a29311a4e009972f. No execution/adoption authority; proposed4512 workload cases are not actual HIA numeric execution. This is neither a counterexample proving wrong output nor proof of whole HIA/F64/tensor behavior.',
        ['hia_final','hia_evidence','hia_scope'])
    amend('unseen_quality_and_foundation_scale', 'N7_seven_window_two_cluster_evaluation_complete_no_positive_heldout_or_foundation_claim',
        'Replace obsolete unexecuted-G/R/T/S wording only as a historical stage: actual new7 S completed. Fixed weights are1/8 for4 P17 videos and1/6 for3 P37 videos, giving each participant1/2. These are7 windows/2 clusters, not7 IID subjects; whole-annotation exposure and pretraining unknown persist. Joint loses pre-fixed Direct15. New static15 text gain and finite-horizon Poisson audits are only2 exposed development inputs; they do not close untouched heldout, foundation training, learned IAV semantics or population-generalization gates.',
        ['new7_handoff','new7_review','text_complete','poisson_handoff'])
    amend('ordinary_product_integration_and_ci', 'bounded_runtime_evidence_and_main_retention_patch_closed_full_product_CI_open',
        'Root published maina09f6a41 over0ee2e9. The minimal native-return prefix patch saves complete request/raw native return/sequence or original exception before scientific assertions.14 hermetic infrastructure cases/198checks use18 fake callbacks and0real native/model calls. Fixed main2753 Python and research9680 Python caller coverage found0 external internal-signature callers; current success path25706records fits26000 includingTorch comparison. Original CLI/math/thresholds/historical success retained. Fresh fsync overhead/complete main CI/product deployment were not measured or claimed.',
        ['main_retention_publication','main_retention_review','main_retention_compatibility'])
    amend('continuous_time_ndu_profile', 'separate_absorbing_Poisson_fixed_horizon_actual_and_saved_readback_complete',
        'A separately frozen absorbing-Poisson profile has now actually completed T=1/4,N=4 on2 exposed rows, job1a2b99cb4d3-49c7-177c.4767 pairs,10249typed records,48saved checks,20fixed point oracles,8Euler/held cells; full53-member ZIP and normal3300/0 independently read. Same oracle witness held throughout each calendar cell; I=[-1/4,1],J=[-13/16,1],incremental fees inside jump Y and common fee once outside. Original optimum intervals overlap immediateStatic15 values, so those intervals alone certify no strict ranking. Immediate Stop is excluded from this ODE action set; local Stop proof/any later analytic upper refinement must be separately bound. No QP/risk/exp/Euler/ODE reevaluation in the reader, no claim this new law equals oldB2/C0 or full-model dynamics.',
        ['poisson_handoff','poisson_result'])
    amend('retained_failure_evidence', 'historical_failures_preserved_native_return_prefix_fix_published_in_main',
        'Original failed source/normal/archives stay unchanged. Concrete native_renewal prefix gap was repaired in an isolated package, then root published exactmaina09f6a41; raw returns and exceptions precede scientific assertions and failures preserve already returned prefixes.14 bounded hermetic infrastructure tests/198checks/18fakecallbacks are actual,0real native. Text V1 SyntaxWarning/return-in-finally source-only failure and V2 minimal repair remain recorded in the source/actual chain. Complete text and Poisson readbacks are separate actual audits, not reruns or replacements of failed originals.',
        ['main_retention_publication','main_retention_review','text_complete','poisson_handoff'])
    amend('finite_parameter_step_improvement', 'two_dev_static15_hard_gain_full_readback_not_full_model_or_N7_gain',
        'Later text-static15 pipeline actual1a2b9622f20-49c7-1475 and its independent complete reader1a2b9888eb2-49c7-169b close saved hard .8171203397496236→.9067922397560976 and smooth .41625306637618303→.6978193375947664 on the same2 exposed dev inputs.752 original F64 logits,8 payloads and6 unchanged IAV payloads verified. This concrete hard gain is not an independent heldout result or improvement of new7 Joint vs Direct. New hard-lower terminal currently has source-only conditional proof/peer, not a new optimizer step or adoption result.',
        ['text_complete','text_values','text_fee_relations','new7_handoff','hard_lower_peer'])
    amend('actual_hard_text_quality_bottleneck', 'static15_text_actual_and_V7_complete_saved_graph_readback_closed_dev_only',
        'V7 complete reader has accepted science59128195B/f02871153bb9b9281ce0a0025ab6abfe39beba90771a5fccb706c264e991dd85 (1865members) and outer159333B/c075e2be0de3f119cfc39ecf2b29e3371cff06475c410cbbe12cd9b0080af690 (11members).12540checks/458logicalgraphs/1230CAS/201named/8payloads/752logitwords/6unchangedIAV; readonly normal success275/0,0newscience. Hard .8171203397496236→.9067922397560976; smooth .41625306637618303→.6978193375947664. Row0 text11/19→15/19;row1 remains1. Same two exposed development inputs, all original fee words retained. Unchanged IAV bytes prove preservation, not learned semantic improvement; no N7 or holdout claim.',
        ['publication_v7','text_result','text_complete','text_values','text_fee_relations'])
    amend('true_four_modality_control_hamiltonian_and_allocation', 'actual_N7_control_comparison_negative_separate_Poisson_model_qualified_fixed_scope',
        'Real fixed4-modal B2/N7 generation/control exists; do not relabel old16-context router as this graph. New7 fixed Joint/Direct actual main CE is negative forJoint, despite2 positive paid conditional leaves. Full-model joint encoder/generator/controller training, deployed continuous resource allocation, true IAV semantic benefit and fresh heldout gain remain open. Separately proposed/qualified absorbing-Poisson rate allocation uses its own law, fees and no-Stop ODE control set; it is not evidence that oldB2 discrete actionCE or complete Hepta dynamics gained. Original finite horizon intervals alone overlapStatic15; added analytic stop-gap structure is a separate proof scope.',
        ['new7_handoff','new7_review','poisson_handoff'])

    candidate['items'].append({
        'id': 'absorbing_poisson_fixed_horizon_saved_actual',
        'status': 'actual_complete_and_independent_inert_readback_accepted_for_two_fixed_rows',
        'observed': 'Frozen MFa8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614; original normal1a2b99cb4d3-49c7-177c exit0 complete3300/0, scientific wall0x1.ce4f745240000p+3 (about14.4472s). Original ZIP24453995B/8c5337b0d313dea41551225c316483dadcee2659194f60945bd398db73674062,53members. Independent inert readback146136 aggregated predicates in22categories verifies4767 complete pairs/10249records/48checks/20pointoracles/8cells and sourcebeforeafter.2rows×T1/4,N4; same witness held per calendar cell; I/J distinct; incremental fees insideY/common fee once outside. Reported held-policy intervals are certificates, not independently solved trajectories. Saved optimum net intervals approximately[.6542540891,.7443358051] and[.8982522243,.9865426431]; both correspondingStatic15 .7191079909/.9738504864 lie inside. No strict superiority or strict domination from these intervals alone. Later analytic structure may tighten separately, not by rewriting the actual.',
        'exit': 'Keep exact law/domain/fee/Stop scope and full saved evidence; any stronger comparison must independently certify its uniform assumptions. No model, native, risk/QP/Euler/ODE replay or foundation/heldout claim follows.',
        'evidence': [evidence['poisson_handoff']['source_path'], evidence['poisson_result']['source_path']],
    })

    updated_ids = {r['id'] for r in changed}
    # Preserve every historical item, field, evidence prefix and observation
    # prefix exactly as decoded, rather than silently deleting stale failures.
    invariants = []
    for old, new in zip(base['items'], candidate['items'][:43], strict=True):
        if old['id'] != new['id']:
            raise ValueError('Historical item order changed')
        if old['id'] in updated_ids:
            if not new['observed'].startswith(old['observed'] + '\nPost-v53'):
                raise ValueError('Historical observation rewritten')
            if new['evidence'][:len(old['evidence'])] != old['evidence']:
                raise ValueError('Historical evidence removed')
            for key in old:
                if key not in ('status','observed','evidence') and old[key] != new[key]:
                    raise ValueError('Unreviewed historical field altered: ' + key)
        elif old != new:
            raise ValueError('Unamended historical item changed')
        invariants.append({'id':old['id'], 'all_history_preserved':True,
                           'amended':old['id'] in updated_ids})
    if candidate['ci_observation'] != base['ci_observation']:
        raise ValueError('Unobserved CI state was changed')
    if BASE.read_bytes() != original:
        raise ValueError('Shared original changed during metadata preparation')
    result_pin = save('RESEARCH_BLOCKERS_20261225.v54.candidate.json', candidate)
    save('EVIDENCE_PINS.json', {'schema':'repo-audit.ledger-evidence-pins.v1',
        'all_sources_are_saved_public_metadata_or_reviews':True,'files':evidence,
        'candidate_is_not_a_new_scientific_or_H_observation':True})
    save('BASE_SCHEMA.json', {'schema':'repo-audit.ledger-base-schema.v1',
        'original_path':str(BASE),'original':pin(original),'original_schema':base['schema'],
        'top_level_types':{k:type(v).__name__ for k,v in base.items()},
        'item_shapes':[{'id':v['id'],'field_types':{k:type(x).__name__ for k,x in v.items()}} for v in base['items']],
        'no_common_required_title_field_invented':True,'top_level_key_set_unchanged':set(candidate)==set(base)})
    save('CHANGESET.json', {'schema':'repo-audit.ledger-v54-candidate-changes.v1',
        'source_v53':pin(original),'new_candidate':result_pin,'updated_items':changed,
        'added_item_ids':['absorbing_poisson_fixed_horizon_saved_actual'],
        'old_items':43,'new_items':44,'unchanged_original_items':43-len(changed),
        'historical_item_invariants':invariants,'original_ci_snapshot_unchanged':True,
        'main_publication_is_not_research_merge':True,
        'utc_headers_null_pending_root_finalization':True,
        'new_qualification_runs':0,'new_candidate_calls':0,'new_H_Git_operations':0,
        'shared_ledger_unchanged_after':pin(BASE.read_bytes()),
        'HIA_mixed_obligations':obligations})
    print(json.dumps({'status':'LOCAL_CANDIDATE_READY','candidate':result_pin,
        'updated_items':len(changed),'new_items':44,'preserved_old_items':43,
        'new_scientific_H_Git_calls':0},sort_keys=True))


if __name__ == '__main__':
    main()
