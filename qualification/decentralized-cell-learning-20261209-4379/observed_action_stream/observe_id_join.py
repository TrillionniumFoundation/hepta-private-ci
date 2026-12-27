"""A sealed shadow stream from already measured native child readouts."""
from hashlib import sha256
import json
import lzma
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'semantic_circuit'))
from evaluate import digest, run_public
from slots import Circuit, visible


def read(path, expected):
    b = path.read_bytes()
    if sha256(b).hexdigest() != expected:
        raise ValueError('source changed')
    return b


def source(path):
    data = json.loads(read(path, 'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'))
    root = Path(__file__).resolve().parent
    a = read(root / 'prepare.jsonl', '00ce9eeddc98546930513a9a84fb769d5d34162ab7b321cf791a0e8b22ba1ca1')
    b = read(root / 'resume.jsonl', '57b81c3068c66cafd771785636e40008540c019a2686fe77d63e9c18feb4cec3')
    frozen = json.loads(read(root / 'center_checks.json', '87fb872ccdca3fbcda36a1e3a20808130dac3b89afd3a64d92f3122960309aea'))
    splits = data['splits']
    entries, seen = {}, set()
    raw_profile = lzma.decompress(read(root / 'edited.profile.json.xz',
        '7fcaf1e18cda45d1a547e8055ea52eef166da768a5c72ee2f47c3b5dac49f67f'))
    profile_sha = sha256(raw_profile).hexdigest()
    ordered = splits['router_fit'] + splits['router_select']
    sources = {r['episode']['episode_id']: r for r in ordered}
    assert len(sources) == len(ordered) == 16
    for i, (case, x, y, check) in enumerate(zip(json.loads(raw_profile)['cases'],
                                               a.splitlines(), b.splitlines(),
                                               frozen['center_checks'], strict=True)):
        pre, post = json.loads(x), json.loads(y)
        rid = case['request_id']
        r = sources[rid]
        assert profile_sha == pre['profile_digest']
        assert case['features_q24'] == r['features_q24'] and len(r['features_q24']) == 3072
        assert i == pre['case'] == post['case']
        assert pre['request_id'] == rid == check['request_id'] and rid not in seen
        seen.add(rid)
        assert pre['decision_digest'] == post['decision_digest'] and post['recovered_exact_decision']
        assert pre['profile_digest'] == 'fd3e0ef4c1b35032a3511dd85d217943a77190a4d9964da35c070dd735f89c39'
        assert post['child_evaluations'] == 1 and not post['child_abstain']
        assert post['selected_edge'] == pre['selected_edge'] == 'edge:expert-' + 'AB'[check['route_index']]
        assert post['circuit_state'] == 'succeeded' and not post['task_success_claimed']
        assert check['matched_actual_native']
        logits = post['child_logits_q24']
        assert len(logits) == 4 and logits.index(max(logits)) == check['semantic_action_index']
        obs = r['original_encoding_cost']['observation']
        assert digest(obs) == r['observation_digest'] and obs['actions_remaining'] == 6
        assert obs['known_tool_controller']['semantic_decision_actions'] == list('ABCD')
        entries[rid] = (rid, obs, post['decision_digest'], post['child_action_digest'],
                        'ABCD'[check['semantic_action_index']])
    assert len(splits['router_fit']) == 8 and len(entries) == 16
    rows = [entries[r['episode']['episode_id']] for r in ordered]
    return rows[:8], rows[8:]


def repair(model, contract, candidates, first):
    # No teacher logits or score access. Prefer maximal corroboration, minimizing
    # direct contradiction. Break ties by content, independent of action index.
    def key(a):
        pairs = model.entries(contract, candidates[a])
        support = sum(model.weights[p] for p in pairs)
        oppose = sum(n for k, v in pairs for (z, u), n in model.weights.items() if z == k and v != u)
        return oppose, -support, digest([contract, candidates[a]])
    return min((a for a in candidates if a != first), key=key)


def stream(fit, strategy):
    model = Circuit('shared')
    log = []
    for rid, obs, claim, output, first in fit:
        c, actions = visible(obs)
        row = {'task': rid, 'decision': claim, 'child_output': output,
               'state': digest(obs), 'teacher_proposal': first, 'known_behavior_probability': None,
               'weights_before': digest(model.active()), 'shadow_steps': [], 'probes': []}
        admit = first if strategy == 'proposal' else None
        if strategy != 'proposal':
            patch = first
            for trial in range(1 + int(strategy == 'repair')):
                if trial:
                    patch = repair(model, c, actions, first)
                row['shadow_steps'].extend([patch, 'E'])
                verdict = run_public(obs, patch)
                row['probes'].append(verdict)
                if all(verdict):
                    row['shadow_steps'].append('F')
                    admit = patch
                    break
        if admit is not None:
            model.update(c, actions[admit])
        row['admitted'] = admit
        row['weights_after'] = digest(model.active())
        assert len(row['shadow_steps']) <= 6
        log.append(row)
    return model, log

def main(path):
    fit, test = source(path)
    strategies = ('proposal', 'verified', 'repair')
    learned = {a: stream(fit, a) for a in strategies}
    choices = {a: [model.choose(*visible(o)) for _, o, *_ in test]
               for a, (model, _) in learned.items()}
    choices['native'] = [row[-1] for row in test]
    seal = digest(choices)
    out = {}
    for a, predictions in choices.items():
        train = learned[a][1] if a in learned else []
        rows = []
        for (rid, obs, _, _, first), chosen in zip(test, predictions, strict=True):
            test_results = [] if chosen is None else run_public(obs, chosen)
            ok = bool(test_results) and all(test_results)
            rows.append({'task': rid, 'choice': chosen, 'match_native': chosen == first,
                         'public': test_results, 'pass': ok, 'shadow_steps': [] if chosen is None
                         else [chosen, 'E'] + (['F'] if ok else [])})
        out[a] = {'training_rows': train, 'select': rows, 'admit': sum(r['admitted'] is not None for r in train),
                  'repaired_labels': sum(r['admitted'] not in (None, r['teacher_proposal']) for r in train),
                  'fit_probes': sum(len(r['probes']) for r in train),
                  'fit_steps': sum(len(r['shadow_steps']) for r in train),
                  'select_attempts': sum(x is not None for x in predictions),
                  'select_pass': sum(r['pass'] for r in rows),
                  'select_agree': sum(r['match_native'] for r in rows),
                  'select_steps': sum(len(r['shadow_steps']) for r in rows)}
    assert digest(choices) == seal
    print(json.dumps({'schema': 'hepta.native-observed-action-shadow.v1', 'choices_sha256': seal,
                      'arms': out, 'new_native_forwards': 0, 'actual_submissions': 0, 'new_user_tasks': 0,
                      'hidden_grades': 0, 'teacher_behavior_probabilities_supplied': 0}, indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
