"""Recheck byte-pinned prior-work sources and report arithmetic, not model execution.

Run from any directory with Python 3; requires only the standard library.
The source manifest contains GitHub tree blob identities retrieved at fixed commits.
This verifier does not download corpora, fit models, or independently recount binary logits.
"""

import hashlib
import json
import math
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads((ROOT / path).read_text())


def close(actual, expected, tol=1e-12):
    assert math.isclose(actual, expected, rel_tol=tol, abs_tol=tol), (actual, expected)


def main():
    manifest = read('SOURCE_MANIFEST.json')
    for rec in manifest['files']:
        raw = (ROOT / rec['local_path']).read_bytes()
        assert len(raw) == rec['bytes'] == rec['expected_bytes']
        assert hashlib.sha256(raw).hexdigest() == rec['sha256']
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        assert blob == rec['git_blob'] == rec['expected_git_blob']

    audio = read('audio_edit/PRIMARY.json')
    arms = audio['arms']
    for arm in ('direct', 'bp', 'lora', 'wrong'):
        item = arms[arm + '_45']
        close(mean(item['new_seed_accuracy']), item['new_accuracy'])
        close(mean(item['old_seed_accuracy']), item['old_accuracy'])
        new = [(a-b)*100 for a,b in zip(item['new_seed_accuracy'], arms['keep_0']['new_seed_accuracy'])]
        old = [(a-b)*100 for a,b in zip(item['old_seed_accuracy'], arms['keep_0']['old_seed_accuracy'])]
        passes = [n >= 2-1e-10 and o >= -2-1e-10 for n,o in zip(new, old)]
        assert passes == item['passes_both_by_parent']
    for arm in ('direct', 'bp'):
        assert arms[arm + '_3']['confirmatory_all_parents']
        assert audio['time_to_joint_registered_endpoint'][arm]['earliest_eligible_cpu_budget'] == 3
        close(audio['time_to_joint_registered_endpoint'][arm]['mean_end_to_end_measured_wall'], arms[arm + '_3']['pipeline_wall_mean'])
    delta = audio['direct_paired']['direct_minus_bp_45']['new']
    close(delta['delta_pp'], (arms['direct_45']['new_accuracy'] - arms['bp_45']['new_accuracy'])*100)
    assert delta['cluster_bootstrap95_pp'][0] < 0 < delta['cluster_bootstrap95_pp'][1]
    reserve = read('audio_edit/RESERVE_CHECK.json')
    assert (reserve['recordings'], reserve['speakers']) == (4800,40)
    assert reserve['checked']['direct_minus_bp']['speaker_paired_ci95_pp'][0] < 0 < reserve['checked']['direct_minus_bp']['speaker_paired_ci95_pp'][1]

    img = read('raw_image_text/RESULTS.json')
    data = read('raw_image_text/DATA.json')
    seal = read('raw_image_text/SEAL.json')
    assert data['counts'] == [6308,742,964,2099]
    param = {arm: sorted({r['n_param'] for r in seal['neural'] if r['arm']==arm}) for arm in ('literal','smooth','sdpa')}
    assert param == {'literal':[201800], 'smooth':[201800], 'sdpa':[198720]}
    for gallery in ('rsicd','ucm'):
        for arm in ('literal','smooth','sdpa'):
            close(mean(img[gallery]['means'][arm]['seed_concordance']), img[gallery]['means'][arm]['concordance'])
    for other in ('smooth','sdpa'):
        c = img['ucm']['contrasts']['literal-minus-'+other]
        close(c['difference'], img['ucm']['means']['literal']['concordance']-img['ucm']['means'][other]['concordance'])
        assert c['caption_cluster_ci95'][0] < 0 < c['caption_cluster_ci95'][1]
    assert not img['ucm']['specific_pass']
    assert all(img['ucm']['quality_costs'][a]['first_all_seed_observed_target'] is None for a in ('literal','smooth','sdpa'))
    assert min(img['ucm']['means']['literal']['seed_concordance']) < .60

    scale = read('image_text_scale/SOURCE_BUDGET_30.json')
    assert scale['test_scores_observed'] is False
    assert len(scale['source_only_observations']) == 12
    scale_summary = {k: {'max_step': max(r['step'] for r in v), 'last_train_cpu_s':v[-1]['train_cpu_s'], 'last_dev_mean':v[-1]['dev_mean']} for k,v in scale['source_only_observations'].items()}
    assert all(30 in v[-1]['budgets'] for v in scale['source_only_observations'].values())

    billion = read('billion_cremad/CPU_LITERAL_EARLY_STEPS.json')
    development = read('billion_cremad/CPU_LITERAL_EARLY_DEVELOPMENT.json')
    assert [r['step'] for r in billion] == list(range(1,9))
    assert billion[0]['trainable'] == billion[0]['grad_scalars'] == 1016475200
    assert billion[0]['tensor_count'] == billion[0]['changed_probes'] == 117
    assert [r['step'] for r in development] == [0,4]
    nll_change = development[-1]['panel']['aligned']['nll']-development[0]['panel']['aligned']['nll']
    assert nll_change > 0

    joint = read('pretrained_av/results/run001/RESULT.json')
    raw = read('raw_video/results/run002/RESULT.json')
    close(joint['AVT_minus_AT_unique']['accuracy'],joint['relation']['AVT']['accuracy']-joint['relation']['AT_unique']['accuracy'])
    close(raw['AVT_minus_AT_unique']['accuracy'],raw['relation']['AVT']['accuracy']-raw['relation']['AT_unique']['accuracy'])
    assert not joint['joint_gate'] and not raw['video_gate']
    ledger = read('raw_video/COST_LEDGER.json')
    close(sum(r['cpu_seconds'] for r in ledger['nonoverlapping_complete_child_envelopes']),ledger['known_cpu_seconds_lower_bound'])

    out = {
        'scope':'Byte verification plus JSON arithmetic; not training, full producer replay or logits recount',
        'source_files_verified':len(manifest['files']),
        'source_bytes_verified':sum(r['bytes'] for r in manifest['files']),
        'source_commits':sorted({r['commit'] for r in manifest['files']}),
        'audio_45s_passes_by_parent':{a:arms[a+'_45']['passes_both_by_parent'] for a in ('direct','bp','lora','wrong')},
        'audio_first_registered_joint_quality':audio['time_to_joint_registered_endpoint'],
        'image_parameters':param,
        'image_test_counts':{g:img[g]['n'] for g in ('rsicd','ucm')},
        'image_external_specific_pass':img['ucm']['specific_pass'],
        'scale_source_only_30s':scale_summary,
        'billion_first_step':billion[0],
        'billion_first_to_step4_dev_nll_change':nll_change,
        'av_gates':{'raw_video':raw['video_gate'],'pretrained_joint':joint['joint_gate']},
        'raw_video_measured_cpu_lower_bound_s':ledger['known_cpu_seconds_lower_bound'],
        'all_audit_checks_passed':True,
    }
    dest=ROOT/'AUDIT_CHECKS.json'
    dest.write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({'verified_files':len(manifest['files']),'all_audit_checks_passed':True,'output':str(dest)}))


if __name__ == '__main__':
    main()
