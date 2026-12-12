"""Portable, offline verification of the archived exact action-edit review.

Requires Python 3 and NumPy. No optimizer, model, network or native runtime call.
"""

from copy import deepcopy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import tarfile
import tempfile

import numpy as np

HERE = Path(__file__).parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    manifest = read(HERE / 'ARCHIVE_MANIFEST.json')
    archive = HERE / manifest['archive']['path']
    assert sha(archive) == manifest['archive']['sha256']
    assert archive.stat().st_size == manifest['archive']['bytes'] <= 512000
    expected = {m['path']: m for m in manifest['members']}
    assert len(expected) == manifest['member_count']
    assert sum(m['bytes'] for m in expected.values()) <= 16 << 20
    with tempfile.TemporaryDirectory(prefix='hepta-independent-review-') as temporary:
        root = Path(temporary)
        with tarfile.open(archive, 'r:xz') as tf:
            infos = tf.getmembers()
            assert len(infos) == len(expected) and {m.name for m in infos} == set(expected)
            for item in infos:
                name = PurePosixPath(item.name)
                assert item.isfile() and not item.issparse()
                assert not name.is_absolute() and '..' not in name.parts
                raw = tf.extractfile(item).read()
                assert len(raw) == item.size == expected[item.name]['bytes']
                assert hashlib.sha256(raw).hexdigest() == expected[item.name]['sha256']
                destination = root.joinpath(*name.parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(raw)
        audit = module(root / 'independent_exact_review.py', 'archived_independent_review')
        smt = module(root / 'verify_smt_model_independently.py', 'archived_smt_review')
        record = read(root / 'INDEPENDENT_EXACT_REVIEW.json')
        assert sha(root / 'independent_exact_review.py') == record['script_sha256']
        frozen = [root / 'frozen_inputs' / Path(item['snapshot_path']).name for item in record['source_manifest']]
        for path, item in zip(frozen, record['source_manifest']):
            assert sha(path) == item['sha256'] and path.stat().st_size == item['bytes']
        request, protocol = read(frozen[0]), read(frozen[4])
        problem = audit.build_exact(request)
        with np.load(frozen[6], allow_pickle=False) as z:
            for key, values in {'a_ub':problem['a'], 'b_ub':problem['b'],
                                'bounds':problem['bounds'], 'objective':problem['c']}.items():
                actual, exact = z[key], np.asarray(values, dtype=object)
                assert actual.shape == exact.shape
                assert all(v == audit.rat(f) for v,f in zip(exact.flat, actual.flat))
                assert hashlib.sha256(np.asarray(actual,dtype='<f8').tobytes(order='C')).hexdigest() == protocol['matrix_bytes_sha256'][key]
        trials = [read(frozen[i]) for i in range(7,11)]
        for trial in trials:
            audit.assess_trial(problem, request, trial)
        witness = audit.primal_dual_witness(problem, trials[0]['raw_solution'])
        assert audit.encode(witness) == record['exact_sufficient_lp_primal_dual_witness']
        adam = read(frozen[2])
        adam_protocol = read(frozen[3])
        assert sha(frozen[3]) == adam['protocol_sha256']
        assert adam_protocol['request_sha256'] == sha(frozen[0])
        for i in range(6):
            trial = read(root/'adam_runs'/('RUN_%02d.json'%i))
            assert trial['trial'] == adam['trials'][i]
            assert len(trial['checkpoints']) == 3
            for checkpoint in trial['checkpoints']:
                assert not checkpoint['assessment']['passed']
        selected = read(HERE / 'OPTIMAL_REQUEST.json')
        assert sha(HERE/'OPTIMAL_REQUEST.json') == sha(root/'integer_constructive_v2/SELECTED_REQUEST.json')
        original_fields = deepcopy(selected)
        original_fields['plan']['action_updates'] = request['plan']['action_updates']
        assert original_fields == request
        updates = [[int(v['numerator']) for v in row] for row in selected['plan']['action_updates']]
        assert all(v['denominator'] == str(audit.Q) for row in selected['plan']['action_updates'] for v in row)
        K = max(abs(v) for row in updates for v in row)
        candidate = deepcopy(request['parent'])
        for action in range(2):
            for k,index in enumerate(problem['indices']):
                if index == candidate['input_width']:
                    candidate['bias_q24'][action] += updates[action][k]
                else:
                    candidate['weights_q24'][action*candidate['input_width']+index] += updates[action][k]
        native = read(HERE/'NATIVE_MATERIALIZER_READBACK.json')
        assert native['status'] == 'completed' and native['completed_native_processes'] == 6
        assert native['request_source']['sha256'] == sha(HERE/'OPTIMAL_REQUEST.json')
        native_rows = {r['request_id']:r['candidate']['router'] for r in native['comparisons']}
        after = {}
        for role,row in problem['rows']:
            new = audit.forward(candidate,row['features_q24'])
            before = problem['parent'][row['request_id']]
            target = before['unique_action'] if role=='guard' else row['action_index']
            assert all(new[k]==before[k] for k in ('value_q24','uncertainty_q24','abstain'))
            assert new['unique_action']==target and not new['abstain']
            assert new['action_logits_q24'][target]-new['action_logits_q24'][1-target] >= (1 if role=='guard' else row['minimum_margin_q24'])
            if role=='guard':
                assert max(abs(a-b) for a,b in zip(new['action_logits_q24'],before['action_logits_q24'])) <= row['maximum_logit_change_q24']
            assert all(native_rows[row['request_id']][k]==new[k] for k in ('action_logits_q24','value_q24','uncertainty_q24','abstain'))
            after[row['request_id']] = new
        cut = read(root/'integer_smt_v1/NECESSARY_DEFICIT_CUT.json')
        guard = next(r for r in request['guards'] if r['request_id']==cut['guard_request_id'])
        target = next(r for r in request['targets'] if r['request_id']==cut['target_request_id'])
        g = [0 if k==candidate['input_width'] else target['features_q24'][k]-guard['features_q24'][k] for k in problem['indices']]
        ga,ta = (problem['parent'][r['request_id']]['accumulators'] for r in (guard,target))
        parent_combined = ta[1]-ta[0]+ga[0]-ga[1]
        required = (target['minimum_margin_q24']-1)*audit.Q+2
        denominator=2*sum(abs(v) for v in g)
        lower = -((-(required-parent_combined))//denominator)
        assert g==cut['feature_contrasts_q24'] and parent_combined==cut['parent_combined_accumulator']
        assert lower==K==11442199
        search = read(root/'integer_constructive_v2/RESULT.json')
        assert [r['u'] for r in search['attempts']]==list(range(11))
        assert all(r['outcome']=='no_common_integer_bias_for_hard_pair' for r in search['attempts'][:10])
        assert search['attempts'][-1]['outcome']=='pass' and search['attempts'][-1]['bias_shift_q24']==5
        assert search['updates_q24']==updates
        unknown = read(root/'integer_smt_v1/RESULT_REMOTE_ORIGINAL.json')
        sat = read(root/'integer_smt_verify_v3/REMOTE_RESULT.json')
        assert unknown['solver_status']=='unknown' and unknown['reason_unknown']=='timeout'
        assert sat['solver_status']=='sat'
        model_path=root/'integer_smt_verify_v3/REMOTE_SAT_MODEL.json'
        assert sha(model_path)==sat['sat_model_sha256']
        model=read(model_path)['values']
        assert [model['d_%02d'%i] for i in range(64)] == [v for row in updates for v in row]
        assert model['t']==K
        for i,(_,row) in enumerate(problem['rows']):
            assert [model['s_%02d_%d'%(i,a)] for a in range(2)]==after[row['request_id']]['action_logits_q24']
        checked=smt.evaluate_program((root/'integer_smt_verify_v3/QUERY.smt2').read_text(),model)
        assert checked['passed'] and checked['assertions']==495
        print(json.dumps({'status':'PASS','archive_members':len(expected),'all_original_member_bytes_verified':True,
                          'paired_solver_runs_recomputed':4,'adam_runs_retained':6,'adam_checkpoints_retained':18,
                          'exact_primal_dual_witness_verified':True,'integer_contract_optimum_q24':K,
                          'native_readouts_equal_all_16':True,'smt_assertions_verified':495,
                          'initial_smt_unknown_preserved':True,'new_solver_calls':0,'new_model_calls':0,
                          'new_backward_calls':0,'native_runtime_calls':0,'r32_robust_optimality_claimed':False}))


if __name__ == '__main__':
    main()
