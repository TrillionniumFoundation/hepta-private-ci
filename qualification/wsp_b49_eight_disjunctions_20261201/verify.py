"""Independently rebuild root-witness hidden rows from original causal states."""
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

FREED = {31089, 35986, 36228, 38768, 41824, 45719, 53275, 54116}


def baseline(graph, actions):
    @lru_cache(None)
    def value(i):
        action = int(actions[i])
        assert graph['masks'][i][action]
        if action in (0, 4, 5): return F(graph['terminal'][i][action])
        total = F(0)
        for probability, child, fee in graph['edges'][i][action-1]:
            assert probability >= 0 and graph['states'][child]['tick'] > graph['states'][i]['tick']
            total += F(probability)*(value(child)-F(fee))
        return total
    return [value(i) for i in range(len(actions))]


def qvalue(graph, values, i, a):
    if a in (0, 4, 5): return F(graph['terminal'][i][a])
    return sum((F(p)*(values[j]-F(fee)) for p, j, fee in graph['edges'][i][a-1]), F(0))


def run(root):
    started = time.process_time()
    result_root = root/'science_v2/result'
    certificate_raw = (result_root/'node_000.FARKAS.private.json').read_bytes()
    certificate = json.loads(certificate_raw)
    result = json.loads((result_root/'RESULT.json').read_text())
    assert result['all_family_exactly_excluded'] and result['nodes'] == 1
    assert certificate['assignment'] == [None]*8
    witnesses = certificate['witnesses']
    needed = {r['global_state'] for r in witnesses}
    assert not needed.intersection(FREED)
    inputs = Path('/home/qian-qi/.local/share/hepta-kaggle/workloads/neuron3fa20261201confirmationb/Hepta_Analytic_Belief_Cloud_Confirmation_Inputs_20261201.zip')
    assert hashlib.sha256(inputs.read_bytes()).hexdigest() == '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
    source = root/'science_v2/frozen_reference/original/authenticated_v1/044/outer/source'
    sys.path.insert(0, str(source/'reference'))
    import data_contract as dc
    import own_context
    import value_graph as vg
    with zipfile.ZipFile(inputs) as z:
        raw = z.read('candidates/KEEP.MODEL.json.gz')
        assert hashlib.sha256(raw).hexdigest() == 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
        model = json.loads(gzip.decompress(raw))
        pins = {}
        for name in ('checked_replay', 'legacy_task', 'joint_task', 'joint_deploy', 'run_head_edit', 'planning'):
            path = source/'semantic'/(name+'.py')
            assert path.read_bytes() == z.read('original/authenticated_v1/044/outer/source/semantic/'+name+'.py')
            pins[name] = dc.pin(path)
    ctx = own_context.load(pins); policy = ctx.NumpyPolicy(model); head = dc.head(model)
    safe = root/'library_source/Hepta_B49_Safe_Component_Exact_Exclusion_20261201.zip'
    archive = root/'library_source/Hepta_Q147_Advantage_Repair_and_Robust_Replay_20261201.zip'
    assert hashlib.sha256(safe.read_bytes()).hexdigest() == '5fb05777dce4b3f883d3fefb7d63995764624582c144133e8dc5e89291e8cede'
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == '5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
    with zipfile.ZipFile(safe) as z:
        raw_constraints = z.read('evidence/CONSTRAINTS.private.npz')
        assert hashlib.sha256(raw_constraints).hexdigest() == certificate['constraint_archive_sha256']
        with np.load(BytesIO(raw_constraints), allow_pickle=False) as a:
            stored_h, lo, hi = (a[k].copy() for k in ('H', 'lower', 'upper'))
    lo[list(FREED)] = -math.inf; hi[list(FREED)] = math.inf
    up, down = np.flatnonzero(np.isfinite(hi)), np.flatnonzero(np.isfinite(lo))
    found = {}; offset = 0
    with zipfile.ZipFile(archive) as z:
        metadata = [json.loads(line) for line in z.read('repair/confirmation/OBSERVATIONS.jsonl').splitlines()]
        for meta in metadata:
            prefix = f'repair/confirmation/world_{meta["ordinal"]:03}/'
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')), allow_pickle=False) as arrays:
                old = arrays['KEEP_actions'].copy()
                ids = sorted(i-offset for i in needed if offset <= i < offset+len(old))
                captured_h = arrays['hidden'][ids].copy() if ids else None
                captured_scores = arrays['KEEP_scores'][ids].copy() if ids else None
            if ids:
                raw = gzip.decompress(z.read(prefix+'graph.private.json.gz'))
                assert hashlib.sha256(raw).hexdigest() == meta['graph_sha256']
                graph = json.loads(raw); values = baseline(graph, old)
                states = [graph['states'][i] for i in ids]
                inputs_x, _ = vg.semantic_inputs(ctx, graph['public'], policy, states, lambda: None)
                hidden = vg.strict_hidden(model, inputs_x)
                scores = vg.strict_scores(head, hidden)[0]
                assert hidden.tobytes() == captured_h.tobytes()
                assert scores.tobytes() == captured_scores.tobytes()
                for k, i in enumerate(ids):
                    global_i = offset+i
                    assert hidden[k].tobytes() == stored_h[global_i].tobytes()
                    score = scores[k]; a = int(old[i])
                    assert int(np.where(graph['masks'][i], score, -np.inf).argmax()) == a
                    c = max((j for j in range(4) if graph['masks'][i][j]), key=lambda j: (score[j], -j))
                    m = float(score[c]); assert 0 <= m < 1
                    t = math.log1p(m)-math.log1p(-m)
                    safe_actions = [qvalue(graph, values, i, j) >= values[i] for j in (4, c, 5)]
                    selected = 0 if a == 4 else 2 if a == 5 else 1
                    left = right = selected
                    assert safe_actions[selected]
                    while left > 0 and safe_actions[left-1]: left -= 1
                    while right < 2 and safe_actions[right+1]: right += 1
                    lower = -math.inf if left == 0 else -t if left == 1 else t
                    upper = math.inf if right == 2 else t if right == 1 else -t
                    old_z = sum((F(float(x))*F(float(y)) for x, y in zip(hidden[k], head[3])), F(0))
                    if left == 2: lower += max(0., min(2.**-30, float(old_z-F(lower))/2))
                    if right == 0: upper -= max(0., min(2.**-30, float(F(upper)-old_z)/2))
                    # Parent preparation certified that no outward containment expansion was used.
                    assert not math.isfinite(lower) or F(lower) <= old_z
                    assert not math.isfinite(upper) or F(upper) >= old_z
                    if global_i == 37424: lower, upper = 2.**-20, math.inf
                    assert lower == lo[global_i] and upper == hi[global_i]
                    found[global_i] = {'world': meta['ordinal'], 'state': i, 'hidden': hidden[k],
                        'safe_pattern': ''.join(str(int(v)) for v in safe_actions), 'lo': lower, 'hi': upper,
                        'graph_sha256': meta['graph_sha256'], 'input_sha256': hashlib.sha256(inputs_x[k].tobytes()).hexdigest()}
            offset += len(old)
    assert offset == 59256 and set(found) == needed
    normal = [F(0)]*49; bound = F(0); total = F(0); provenance = []
    for row in witnesses:
        i = row['constraint_row']; global_i = int(up[i] if i < len(up) else down[i-len(up)])
        side = 'upper' if i < len(up) else 'lower'
        assert global_i == row['global_state'] and side == row['side']
        actual = found[global_i]; weight = F(row['lambda_exact']); assert weight >= 0
        direction = 1 if side == 'upper' else -1
        b = F(actual['hi']) if direction == 1 else -F(actual['lo'])
        assert b == F(float.fromhex(row['bound_hex']))
        for j, word in enumerate(actual['hidden']): normal[j] += weight*direction*F(float(word))
        total += weight; bound += weight*b
        provenance.append({k: v for k, v in actual.items() if k not in ('hidden', 'lo', 'hi')}|
            {'global_state': global_i, 'side': side})
    assert total == 1 and all(x == 0 for x in normal)
    assert bound < 0 and str(bound) == certificate['weighted_bound_exact']
    verification = {'status': 'INDEPENDENT_ACTUAL_CAUSAL_SOURCE_EXACT_ROOT_FARKAS_PASS',
        'root_all_eight_bounds_removed': True, 'original_checkpoint_and_sources_sha_bound': True,
        'witnesses': len(witnesses), 'distinct_worlds': len({x['world'] for x in provenance}),
        'all_semantic_X85_hidden49_and_scores_recomputed_bitwise': True,
        'all_witness_bounds_rederived_from_exact_KEEP_advantage': True, 'exact_zero_coordinates': 49,
        'nonnegative_multiplier_sum': str(total), 'weighted_bound_exact': str(bound),
        'weighted_bound_display': float(bound), 'new_worlds': 0, 'new_solver_calls': 0,
        'candidate_checkpoints_created': 0, 'certificate_sha256': hashlib.sha256(certificate_raw).hexdigest(),
        'safe_patterns': {s: sum(x['safe_pattern'] == s for x in provenance) for s in sorted({x['safe_pattern'] for x in provenance})},
        'scope': 'Eight-variable safe-component subfamily only; other242 components fixed. Not all250 unions, rounded execution, other targets or compensated policies.',
        'cpu_seconds': time.process_time()-started}
    for name, value in [('INDEPENDENT_READBACK.json', verification), ('WITNESS_PROVENANCE.private.json', provenance)]:
        with (result_root/name).open('x') as stream:
            json.dump(value, stream, indent=2); stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({k: v for k, v in verification.items() if k != 'weighted_bound_exact'}), flush=True)


if __name__ == '__main__':
    run(Path(sys.argv[1]))
