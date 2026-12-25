"""Run exactly one pinned QF_LIA query; no HIA service operation is performed."""

import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import z3


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def main():
    root = Path(sys.argv[1])
    protocol = json.loads((root / 'PROTOCOL.json').read_text())
    assert digest(__file__) == protocol['runner_sha256']
    assert digest(root / 'BASE.smt2') == protocol['base_smt2_sha256']
    assert digest(root / 'QUERY.smt2') == protocol['query_smt2_sha256']
    package = Path(protocol['solver_package'])
    before = {name: digest(package / name) for name in protocol['solver_file_sha256']}
    assert before == protocol['solver_file_sha256']
    assert z3.get_version_string() == protocol['solver_version']
    result = {'schema': 'hepta-q24-exact-integer-smt-result-v1',
              'protocol_sha256': digest(root / 'PROTOCOL.json'),
              'base_smt2_sha256': digest(root / 'BASE.smt2'),
              'query_smt2_sha256': digest(root / 'QUERY.smt2'),
              'runner_sha256': digest(__file__), 'solver_version': z3.get_version_string(),
              'solver_file_sha256_before': before, 'python': sys.version,
              'platform': platform.platform(), 'solver_queries': 0,
              'native_runtime_calls': 0, 'model_calls': 0, 'backward_calls': 0}
    write(root / 'STARTED.json', result)
    started = time.monotonic()
    try:
        ctx = z3.Context(proof=True)
        solver = z3.Solver(ctx=ctx)
        solver.set(timeout=protocol['timeout_ms'], random_seed=protocol['random_seed'])
        solver.from_string((root / 'BASE.smt2').read_text())
        result['base_assertions'] = len(solver.assertions())
        solver.add(z3.Int('t', ctx) <= protocol['queried_upper_bound_q24'])
        canonical = '(set-logic QF_LIA)\n' + solver.sexpr() + '\n(check-sat)\n'
        (root / 'EXECUTED_QUERY.smt2').write_text(canonical)
        result['executed_query_sha256'] = digest(root / 'EXECUTED_QUERY.smt2')
        result['assertions'] = len(solver.assertions())
        result['solver_queries'] = 1
        begin = time.monotonic()
        cpu_begin = time.process_time()
        answer = solver.check()
        result.update(solver_status=str(answer), solver_wall_seconds=time.monotonic()-begin,
                      solver_process_cpu_seconds=time.process_time()-cpu_begin)
        stats = solver.statistics()
        result['statistics'] = {key: stats.get_key_value(key) for key in stats.keys()}
        if answer == z3.sat:
            model = solver.model()
            values = {name: model.eval(z3.Int(name, ctx), model_completion=True).as_long()
                      for name in protocol['model_integer_names']}
            write(root / 'SAT_MODEL.json', {'values': values})
            (root / 'SAT_MODEL.smt2').write_text(model.sexpr()+'\n')
            result['sat_model_sha256'] = digest(root / 'SAT_MODEL.json')
            result['sat_model_smt2_sha256'] = digest(root / 'SAT_MODEL.smt2')
        elif answer == z3.unsat:
            (root / 'UNSAT_PROOF.z3').write_text(solver.proof().sexpr()+'\n')
            result['unsat_proof_sha256'] = digest(root / 'UNSAT_PROOF.z3')
            result['unsat_proof_bytes'] = (root / 'UNSAT_PROOF.z3').stat().st_size
        else:
            result['reason_unknown'] = solver.reason_unknown()
        result['completed'] = True
    except Exception as error:
        result.update(completed=False, error={'type': type(error).__name__, 'message': str(error),
                                             'traceback': traceback.format_exc()})
    result['solver_file_sha256_after'] = {name: digest(package / name) for name in before}
    assert result['solver_file_sha256_after'] == before
    result['total_wall_seconds'] = time.monotonic()-started
    write(root / 'RESULT.json', result)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result.get('completed') else 2


if __name__ == '__main__':
    raise SystemExit(main())
