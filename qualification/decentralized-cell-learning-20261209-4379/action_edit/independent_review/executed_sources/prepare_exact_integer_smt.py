"""Freeze the one-query integer optimization protocol before any SMT check."""

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

HERE = Path(__file__).parent
OUT = HERE / 'integer_smt_v1'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def integer(n):
    return str(n) if n >= 0 else '(- '+str(-n)+')'


def main():
    OUT.mkdir(exist_ok=False)
    spec = importlib.util.spec_from_file_location('audit', HERE / 'independent_exact_review.py')
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    review = json.loads((HERE / 'INDEPENDENT_EXACT_REVIEW.json').read_text())
    request_path = Path(review['source_manifest'][0]['snapshot_path'])
    request = json.loads(request_path.read_text())
    problem = audit.build_exact(request)
    head, q = request['parent'], audit.Q
    width, actions, count = head['input_width'], head['action_width'], problem['count']
    lower, upper = review['integer_optimum_interval_q24']
    assert actions == 2 and count == 32 and len(problem['rows']) == 16
    dnames = ['d_%02d' % i for i in range(actions * count)]
    snames = ['s_%02d_%d' % (r, a) for r in range(16) for a in range(actions)]
    lines = ['; Exact native toward-zero arithmetic. Integer constants only.', '(set-logic QF_LIA)']
    lines += ['(declare-const '+name+' Int)' for name in dnames + ['t'] + snames]
    lines += ['(assert (<= 0 t))', '(assert (<= t '+str(upper)+'))']
    for act in range(actions):
        for k, index in enumerate(problem['indices']):
            name = dnames[act * count + k]
            old = head['bias_q24'][act] if index == width else head['weights_q24'][act * width + index]
            lines += ['(assert (<= (- t) '+name+'))', '(assert (<= '+name+' t))',
                      '(assert (<= '+integer(-audit.BOUND-old)+' '+name+'))',
                      '(assert (<= '+name+' '+integer(audit.BOUND-old)+'))']
    metadata = []
    for row_index, (role, row) in enumerate(problem['rows']):
        before = problem['parent'][row['request_id']]
        target = before['unique_action'] if role == 'guard' else row['action_index']
        margin = 1 if role == 'guard' else row['minimum_margin_q24']
        metadata.append({'row_index': row_index, 'role': role, 'request_id': row['request_id'],
                         'parent_accumulators': before['accumulators'][:actions],
                         'parent_scores': before['action_logits_q24'], 'target': target, 'minimum_margin_q24': margin})
        for act in range(actions):
            aname, sname = 'a_%02d_%d' % (row_index, act), 's_%02d_%d' % (row_index, act)
            terms = [integer(before['accumulators'][act])]
            for k, index in enumerate(problem['indices']):
                coefficient = q if index == width else row['features_q24'][index]
                terms.append('(* '+integer(coefficient)+' '+dnames[act * count + k]+')')
            lines.append('(define-fun '+aname+' () Int (+ '+' '.join(terms)+'))')
            multiple = '(* '+str(q)+' '+sname+')'
            positive = '(and (>= '+aname+' 0) (<= '+multiple+' '+aname+') (<= '+aname+' (+ '+multiple+' '+str(q-1)+')))'
            negative = '(and (<= '+aname+' 0) (<= (- '+multiple+' '+str(q-1)+') '+aname+') (<= '+aname+' '+multiple+'))'
            lines.append('(assert (or '+positive+' '+negative+'))')
            lines += ['(assert (<= '+integer(-audit.BOUND)+' '+sname+'))',
                      '(assert (<= '+sname+' '+str(audit.BOUND)+'))']
            if role == 'guard':
                old = before['action_logits_q24'][act]
                tolerance = row['maximum_logit_change_q24']
                lines += ['(assert (<= '+integer(old-tolerance)+' '+sname+'))',
                          '(assert (<= '+sname+' '+integer(old+tolerance)+'))']
        lines.append('(assert (>= (- s_%02d_%d s_%02d_%d) %d))' % (row_index, target, row_index, 1-target, margin))
    base = '\n'.join(lines)+'\n'
    query = '(set-option :produce-models true)\n(set-option :produce-proofs true)\n(set-option :timeout 60000)\n'+base+'(assert (<= t '+str(lower)+'))\n(check-sat)\n'
    (OUT / 'BASE.smt2').write_text(base)
    (OUT / 'QUERY.smt2').write_text(query)
    shutil.copyfile(HERE / 'run_exact_integer_smt.py', OUT / 'RUNNER.py')
    identity_path = HERE / 'SMT_Z3_IDENTITY_RESULT.json'
    identity = json.loads(identity_path.read_text())
    protocol = {'schema': 'hepta-q24-exact-integer-smt-protocol-v1',
                'frozen_at_utc': datetime.now(timezone.utc).isoformat(),
                'request_sha256': sha(request_path), 'exact_review_sha256': sha(HERE / 'INDEPENDENT_EXACT_REVIEW.json'),
                'generator_sha256': sha(__file__), 'runner_sha256': sha(OUT / 'RUNNER.py'),
                'base_smt2_sha256': sha(OUT / 'BASE.smt2'), 'query_smt2_sha256': sha(OUT / 'QUERY.smt2'),
                'solver_version': identity['solver'], 'solver_package': identity['package'],
                'solver_file_sha256': identity['files'],
                'host': 'x230', 'executable': identity['executable'],
                'remote_output': '/home/qian/HeptaRuntimeTasks/hepta-action-q24-smt-4379-v1',
                'logic': 'QF_LIA', 'all_variables_mathematical_integers': True,
                'model_integer_names': dnames + ['t'] + snames,
                'declared_integer_variables': len(dnames) + 1 + len(snames),
                'exact_truncation_branches': 32,
                'reference_integer_optimum_interval_q24': [lower, upper],
                'queried_upper_bound_q24': lower, 'timeout_ms': 60000, 'random_seed': 0,
                'queries_in_this_protocol': 1, 'produce_proofs': True,
                'plan': 'One exact satisfiability check at the independently proven integer lower bound. SAT plus independent integer model verification closes optimality; UNSAT retains proof and raises the bound only after review; UNKNOWN never means infeasible. Further work requires a separately frozen, reasoned protocol.',
                'model_verification': 'Recompute all accumulators and native toward-zero scores from original full head/features using independent Python integer arithmetic, parameter boxes, every guard/target, and bound t.',
                'float_use': 'No real or floating variables in SMT. The original LP only motivated a bound already justified by an exact rational primal/dual witness.',
                'i128_safety': 'Given width <=4096 and |weight_q24|,|feature_q24|,|bias_q24|<=8Q, every partial accumulator is bounded by (8+64*4096)Q^2 < 2^127; parameter boxes enforce this.',
                'unchanged_auxiliary_rows': 'Only action-row masked parameters are variables. Value/uncertainty rows and abstain threshold are identical to the legal parent.',
                'native_artifact_identity_gate_required': True,
                'rows': metadata}
    (OUT / 'PROTOCOL.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2)+'\n')
    files = {name: (OUT/name).read_text() for name in ('BASE.smt2','QUERY.smt2','RUNNER.py','PROTOCOL.json')}
    payload = {'files': files, 'sha256': {name: sha(OUT/name) for name in files}, 'remote_output': protocol['remote_output']}
    (OUT / 'DISPATCH.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')))
    print(json.dumps({'protocol_sha256': sha(OUT/'PROTOCOL.json'), 'base_sha256':sha(OUT/'BASE.smt2'),
                      'query_sha256':sha(OUT/'QUERY.smt2'),'dispatch_sha256':sha(OUT/'DISPATCH.json'),
                      'dispatch_bytes':(OUT/'DISPATCH.json').stat().st_size,'queries':1,'timeout_ms':60000}))


if __name__ == '__main__':
    main()
