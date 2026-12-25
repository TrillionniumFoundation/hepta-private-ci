"""Posthoc saved-summary analysis only; no model/array/scorer/sampler imports."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'ndu_state_flag_edit_20261222_ec2b'
RAW = BASE/'search_v1_recovered'
SEEDS = (7103, 8207, 9301)
GRID = tuple(range(-32, 33, 2))


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def main():
    bindings = json.loads((HERE/'INPUT_BINDINGS.json').read_bytes())
    before = {r['path']: identity(BASE/r['path']) for r in bindings['files']}
    assert before == {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in bindings['files']}
    self_before = identity(Path(__file__))
    manifest = json.loads((RAW/'MANIFEST.json').read_bytes())
    outer = json.loads((RAW/'RESULT.json').read_bytes())
    assert outer['passed'] is True and outer['actual_child_exit'] == 0
    assert outer['output_complete'] is True and not outer['errors'] and not outer['io_errors']
    assert outer['identity_before'] == outer['identity_after']
    assert outer['descendant_cleanup']['complete'] is True
    assert outer['descendant_cleanup']['final_waitid'] == 'ECHILD'
    receipt = json.loads((BASE/'PUBLICATION_RECEIPT.json').read_bytes())
    assert receipt['publication'] == bindings['source_publication']
    assert receipt['readback_all_equal'] is True and receipt['actual_ls_remote']['exit_code'] == 0
    for name in ('state_flag_kernel.py', 'state_flag_runner.py', 'proposal_masses.py'):
        key = 'source/'+name
        actual = before['publication_material_v1/'+key]
        assert actual == receipt['files'][key] == outer['identity_before']['files'][key]
    rows, summaries = [], []
    order = lambda r: (-r['p_ce5'], abs(r['c']), r['c'])
    for seed in SEEDS:
        relative = 'science/'+str(seed)+'/RESULT.json'
        assert identity(RAW/relative) == manifest[relative]
        saved = json.loads((RAW/relative).read_bytes())
        assert saved['passed'] is True and saved['seed'] == seed
        assert saved['identity_before'] == saved['identity_after']
        assert saved['c_accept'] == 0 and saved['completed_candidates'] == 33
        assert saved['input_candidates'] == 33*512 and saved['sampled_paths'] == 0
        assert saved['optimizer_updates'] == saved['backward_calls'] == 0
        candidates = saved['candidates']
        assert tuple(r['c'] for r in candidates) == GRID
        for r in candidates:
            assert all(math.isfinite(r[k]) for k in ('p_ce5', 'p_quality', 'p_macs', 'p_return'))
            if r['q_valid']:
                assert r['q_unavailable_rows'] == 0
                assert all(math.isfinite(r[k]) for k in ('q_ce5', 'q_quality', 'q_macs', 'q_return'))
            else:
                assert 0 < r['q_unavailable_rows'] <= 512 and r['q_unavailable_rows'] % 32 == 0
                assert all(r[k] is None for k in ('q_ce5', 'q_quality', 'q_macs', 'q_return'))
        baseline = next(r for r in candidates if r['c'] == 0)
        assert baseline['q_valid'] is True
        winner = min(candidates, key=order)
        assert winner['c'] == saved['c_P'] == -32 and winner['q_valid'] is False
        assert winner['p_ce5']-baseline['p_ce5'] == saved['delta_p_ce5']
        complete = [r for r in candidates if r['q_valid']]
        guarded = [r for r in complete if r['q_ce5'] >= baseline['q_ce5']]
        best = min(complete, key=order)
        eligible = min(guarded, key=order)
        proposed_c = eligible['c'] if eligible['p_ce5'] > baseline['p_ce5'] else 0
        summaries.append(dict(seed=seed, original_c_P=saved['c_P'], original_c_accept=saved['c_accept'],
            original_P_winner=winner, baseline=baseline, q_complete_count=len(complete),
            q_incomplete_count=len(candidates)-len(complete), q_guarded_count=len(guarded),
            q_complete_c=[r['c'] for r in complete], best_q_complete_by_P=best,
            posthoc_guarded_candidate=eligible, posthoc_proposed_c=proposed_c,
            posthoc_is_original_acceptance=False, checkpoint_exported=False, deployed=False,
            selected_deltas={k: eligible[k]-baseline[k] for k in
                ('p_ce5', 'q_ce5', 'p_quality', 'q_quality', 'p_macs', 'q_macs', 'p_return', 'q_return')},
            P_unconstrained_minus_q_complete=winner['p_ce5']-best['p_ce5'],
            original_returned_forward_macs=saved['returned_forward_macs']))
        for r in candidates:
            rows.append(dict(seed=seed, **r, p_ce5_delta_from_c0=r['p_ce5']-baseline['p_ce5'],
                q_ce5_delta_from_c0=None if not r['q_valid'] else r['q_ce5']-baseline['q_ce5'],
                original_selected_P=r['c'] == saved['c_P'], original_accepted_c=saved['c_accept'],
                posthoc_q_guard_eligible=r['q_valid'] and r['q_ce5'] >= baseline['q_ce5'],
                posthoc_guarded_selection=r['c'] == proposed_c))
    assert len(rows) == 99
    cost = outer['science']['forward_macs']
    assert sum(cost.values()) == 4443389952
    assert before == {r['path']: identity(BASE/r['path']) for r in bindings['files']}
    assert identity(Path(__file__)) == self_before
    output = HERE/'saved_analysis_v1'
    output.mkdir(exist_ok=False)

    def put(name, data):
        assert all(s not in data for s in (b'/home/', b'/workspace/', b'launch_nonce', b'job_id'))
        with (output/name).open('xb') as stream:
            stream.write(data)

    payload = dict(schema='hepta.state-flag-sampler-feasibility.posthoc.v1',
        analysis='saved F64 summaries only; no CE recomputation, tensors, models or sampler',
        source_publication=bindings['source_publication'], seeds=summaries,
        total_candidates=len(rows), original_accepted_edits=0, new_model_calls=0,
        original_cost=dict(returned_forward_macs=cost, total_macs=sum(cost.values()),
            outer_before_final_artifacts_seconds=outer['elapsed_before_final_artifacts_seconds']),
        input_identities_before_after_equal=True, projection_source=self_before,
        coverage='selected saved RESULT/manifest/source bytes; not a fresh full-array audit',
        validation_inputs=0, independent_holdout=False, posthoc=True)
    put('SUMMARY.json', (json.dumps(payload, sort_keys=True, separators=(',', ':'))+'\n').encode())
    put('ALL_CANDIDATES.json', (json.dumps(rows, sort_keys=True, separators=(',', ':'))+'\n').encode())
    table = io.StringIO(newline='')
    writer = csv.DictWriter(table, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    put('ALL_CANDIDATES.csv', table.getvalue().encode())
    files = [dict(path=p.name, **identity(p)) for p in sorted(output.iterdir())]
    put('MANIFEST.json', (json.dumps(dict(files=files, candidate_rows=99,
        original_accepted_edits=0, model_calls=0, posthoc=True), sort_keys=True,
        separators=(',', ':'))+'\n').encode())
    print(json.dumps(dict(output=str(output), manifest=identity(output/'MANIFEST.json'),
        seeds=[dict(seed=r['seed'], complete=r['q_complete_count'], c=r['posthoc_proposed_c'],
            deltas=r['selected_deltas']) for r in summaries], model_calls=0), sort_keys=True))


if __name__ == '__main__':
    main()
