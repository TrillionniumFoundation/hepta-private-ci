"""Read complete saved oracle evidence; verify exact recurrence and scope.

No candidate import or exp/log evaluation. Terminal exp/log enclosures inherit
the frozen, previously reviewed source. All saved interval Bellman arithmetic
is independently checked with rational endpoint operations.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from review_stage449_actuals import normal, tool, pin

ROOT = Path(__file__).resolve().parent
GRID = 1 << 96


def q(v):
    return F(int(v['numerator']), int(v['denominator']))


def interval(v):
    a, b = q(v['lower']), q(v['upper'])
    assert a <= b
    return a, b


def outward(a, b):
    return F((a.numerator * GRID) // a.denominator, GRID), F(-((-b.numerator * GRID) // b.denominator), GRID)


def add(*x):
    return outward(sum((a for a, _ in x), F()), sum((b for _, b in x), F()))


def scale(x, a):
    assert a >= 0
    return outward(a * x[0], a * x[1])


def path(x):
    return tuple(map(tuple, x))


def main():
    status = tool(ROOT / 'STATUS_TOOL.original.json')
    logs = tool(ROOT / 'LOGS_TOOL.original.json')
    streams = normal(status, logs, '1a2b5911891-d253-39178', (1221, 0))
    receipt = json.loads(streams['stdout'])
    assert receipt['passed'] and receipt['process']['error'] is None and receipt['process']['finalization_errors'] == []
    assert receipt['process']['counts'] == {'attempted': 5, 'raised': 0, 'requested': 5, 'retained': 5, 'returned': 5}
    raw = (ROOT / 'ORACLE_EVIDENCE.original.zip').read_bytes()
    info = tool(ROOT / 'ARCHIVE_INFO_TOOL.original.json')
    assert pin(raw) == receipt['archive']['archive_record'] == {'bytes': info['size'], 'sha256': info['sha256']}
    end = raw.rfind(b'PK\x05\x06')
    assert end >= 0 and end + 22 + struct.unpack_from('<H', raw, end + 20)[0] == len(raw)
    records = []
    recurrence_checks = 0
    with zipfile.ZipFile(ROOT / 'ORACLE_EVIDENCE.original.zip') as z:
        names = z.namelist(); assert len(names) == len(set(names)) == 66
        manifest = json.loads(z.read('FILE_MANIFEST.json'))
        assert manifest['inventory_errors'] == []
        assert set(names) == set(manifest['files']) | {'FILE_MANIFEST.json'}
        for n in names:
            b = z.read(n)
            if n in manifest['files']:
                assert pin(b) == manifest['files'][n]
            records.append({'path': n, **pin(b)})
        assert z.read('RESULT.json') == (ROOT / 'RESULT.original.json').read_bytes()
        source = json.loads(z.read('source/SOURCE_MANIFEST.json'))['files']
        assert {n.removeprefix('source/') for n in names if n.startswith('source/')} == set(source) | {'SOURCE_MANIFEST.json'}
        for n in source:
            assert pin(z.read('source/' + n)) == source[n]
            assert z.read('source/' + n) == (BASE / 'ndu_actor72_payoff_oracle_adapter_v2/source' / n).read_bytes()
        before, after = [json.loads(z.read(n)) for n in ['SOURCE_BEFORE.json', 'SOURCE_AFTER.json']]
        assert before == source and after == {'files': source, 'unchanged': True}
        result = json.loads(z.read('RESULT.json'))
        assert result['passed'] and result['top_level_counts'] == receipt['process']['counts']
        assert result['original_G_status'] == 'FAILED' and result['original_G_relabelled_success'] is False
        assert result['new_exp_log_interval_Bellman_evaluations'] == 1
        assert result['new_model_target_codec_C0_gradient_or_training_calls'] == 0
        assert not result['C_executed_by_this_job'] and not result['adoption_or_reselection']
        assert result['publication'] == pin((ROOT / 'ROOT_ACTUAL_PUBLICATION.json').read_bytes())
        assert z.read('PUBLICATION.original.json') == (ROOT / 'ROOT_ACTUAL_PUBLICATION.json').read_bytes()
        syn = json.loads(z.read('synthetic8/RESULT.json'))
        assert syn == result['synthetic8'] and syn['passed'] and all(x['passed'] for x in syn['cases'])
        assert (syn['requests'], syn['returns'], syn['expected_refusals']) == (8, 1, 7)
        for i, stem in enumerate(['synthetic_adapter8', 'saved_evidence_admission', 'exact_payoff_projection', 'oracle_decode_input', 'finite_floor_oracle'], 1):
            assert f'{i:02d}_{stem}_REQUEST.json' in names and f'{i:02d}_{stem}_RETURN.json' in names
        oracle = result['oracle_return']; inputs = json.loads(z.read('ORACLE_INPUT.json'))
        assert oracle['precision_bits'] == 96 and q(oracle['floor']) == F(1, 16) and q(oracle['eta']) == 4
        for row, inp in zip(oracle['rows'], inputs['rows']):
            nodes = {path(x['path']): x for x in row['nodes']}
            assert len(nodes) == 21
            law = {(path(x['path']), x['action']): F.from_float(struct.unpack('>d', bytes.fromhex(x['probability_plus_f64_be']))[0]) for x in inp['innovations']}
            assert len(law) == 10
            for p, node in nodes.items():
                v = interval(node['value'])
                if len(p) == 2:
                    assert node['forced_emit'] is True
                    continue
                assert not node['forced_emit']
                acts = [interval(x) for x in node['action_moments']]
                for a in (1, 2):
                    prob = law[p, a]
                    expected = add(scale(interval(nodes[p + ((a, -1),)]['value']), 1 - prob),
                                   scale(interval(nodes[p + ((a, 1),)]['value']), prob))
                    assert acts[a] == expected
                    recurrence_checks += 1
                least = min(a for a, b in acts), min(b for a, b in acts)
                assert v == add(scale(add(*acts), F(1, 16)), scale(least, F(13, 16)))
                assert node['unique_minimizer_proved'] and node['upper_witness_action'] == 0
                assert acts[0][1] < min(acts[a][0] for a in (1, 2))
                assert [q(x) for x in node['relaxed_vertex_policy']] == [F(7, 8), F(1, 16), F(1, 16)]
                recurrence_checks += 1
            assert interval(row['dynamic_moment']) == interval(nodes[()]['value'])
        assert interval(oracle['relaxed_dynamic_moment']) == scale(add(*(interval(r['dynamic_moment']) for r in oracle['rows'])), F(1, 2))
        assert interval(oracle['same_owner_static_moment']) == scale(add(*(interval(r['static_moment']) for r in oracle['rows'])), F(1, 2))
        gap = interval(oracle['relaxed_CE_minus_static_CE'])
        assert gap[0] <= gap[1] < -F(113, 64000) < 0
        assert 0 < gap[1] - gap[0] < F(1, 10**26)
        assert oracle['conclusion'] == 'all_ideal_actor72_policies_strictly_worse_than_same_owner_static'
        for key in ['IEEE_logword_policy_law_bound_claimed', 'general_recursive_NDU_bound_claimed',
                    'shared_bounded_actor_attainment_claimed', 'unseen_or_population_gain_claimed', 'new_training_or_adoption']:
            assert oracle[key] is False
    out = {'schema': 'ndu.actual-finite-oracle.root-review.v2', 'passed': True,
        'job_id': status['job_id'], 'normal_complete_durable_bytes': [1221, 0],
        'work_wall_seconds': receipt['process']['wall_before_archive'],
        'source_commit': 'a1c91a2a82cdc5f0dd1a816dab9b10aba1303f4c',
        'archive': pin(raw), 'complete_members': records, 'recurrence_checks': recurrence_checks,
        'all_ten_active_nodes_unique_emit_minimizer': True,
        'exact_CE_gap_interval': oracle['relaxed_CE_minus_static_CE'],
        'analytic_floor_cost_gap_upper': {'numerator': '-113', 'denominator': '64000'},
        'new_scientific_exp_log_native_model_target_gradient_calls_in_root_review': 0,
        'scope': 'Finite exact-p normalized floored policy relaxation; unchanged hard payoffs on two retained training contexts.'}
    (ROOT / 'ROOT_COMPLETE_REVIEW.json').write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps({k: out[k] for k in ['passed', 'recurrence_checks', 'exact_CE_gap_interval', 'analytic_floor_cost_gap_upper']}))


if __name__ == '__main__':
    main()
