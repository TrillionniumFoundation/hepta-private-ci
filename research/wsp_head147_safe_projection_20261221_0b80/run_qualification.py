"""One bounded synthetic qualification with an independent exact oracle."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
EVENT = 'wsp0b80-head147-projection-synthetic-once-v1'
OUT = ROOT / 'run_once_v1'
OUTPUT_CAP, RESERVE = 4 << 20, 65536
written = 0


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(name, value, mandatory=False):
    global written
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    if written + len(raw) > OUTPUT_CAP - (0 if mandatory else RESERVE):
        raise RuntimeError('aggregate output cap')
    with (OUT/name).open('xb') as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    written += len(raw)
    return pin(raw)


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_NPROC, (1, 1))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15-os.nice(0))
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        if os.environ.get(name) != '1':
            raise RuntimeError('single-thread environment')
    def timeout(_signum, _frame):
        raise TimeoutError('qualification wall cap')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(80)


def main():
    started, cpu_start = time.monotonic(), time.process_time()
    limits()
    sys.dont_write_bytecode = True
    raw = (ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    if len(sys.argv) != 2 or pin(raw)['sha256'] != sys.argv[1]:
        raise RuntimeError('protocol identity')
    protocol = json.loads(raw)
    if protocol['event'] != EVENT or protocol['status'] != 'FROZEN_FOR_ONE_SYNTHETIC_RUN':
        raise RuntimeError('frozen event')
    for name, expected in protocol['source_files'].items():
        if pin((ROOT/name).read_bytes()) != expected:
            raise RuntimeError('source identity')
    OUT.mkdir(mode=0o700)
    save('START.json', dict(event=EVENT, protocol=pin(raw), new_model_calls=0,
                            actual_checkpoint_reads=0, repeat_permitted=False))
    records, negative_checks = [], []
    try:
        sys.path.insert(0, str(ROOT))
        import numpy as np
        from fractions import Fraction
        from dual_projection import DenseOracle, Limits, propose
        from exact_projection import Arithmetic, exhaustive_oracle, qualify
        from fixtures import cases
        data = cases()
        if len(data) != 32 or np.__version__ != protocol['numpy_version']:
            raise RuntimeError('fixed case or library identity')
        for ordinal, problem in enumerate(data):
            oracle = exhaustive_oracle(problem, Arithmetic())
            f = lambda value: float(Fraction(value))
            reference = [f(v) for v in problem['reference']]
            matrix = [[f(v) for v in row] for row in problem['matrix']]
            bounds = [f(v) for v in problem['bounds']]
            proposal = propose(reference, DenseOracle(matrix, bounds, len(reference)), Limits())
            exact = qualify(problem, proposal, Arithmetic())
            point = [Fraction.from_float(float.fromhex(v)) for v in proposal['point']]
            truth = [Fraction(v) for v in oracle['point']]
            maximum_error = max(abs(a-b) for a, b in zip(point, truth))
            float_qualified = proposal['status'] == 'FLOAT_TOLERANCE_REACHED' and maximum_error <= Fraction(1, 10**8)
            dual_bound = exact['dual_nonnegative'] and Fraction(exact['dual_lower_bound']) <= Fraction(oracle['objective'])
            primal_bound = not exact['exact_linear_feasible'] or Fraction(exact['objective']) >= Fraction(oracle['objective'])
            report = dict(name=problem['name'], problem=problem, proposal=proposal,
                          exact=exact, independent_oracle=oracle,
                          maximum_coordinate_error=str(maximum_error),
                          float_close_to_independent_optimum=float_qualified,
                          dual_lower_bound_valid=dual_bound, feasible_primal_upper_bound_valid=primal_bound)
            filename = f'CASE_{ordinal:02d}.json'
            identity = save(filename, report)
            records.append(dict(name=problem['name'], file=filename, **identity,
                                float_close=float_qualified, dual_bound=dual_bound,
                                primal_bound=primal_bound, exact_feasible=exact['exact_linear_feasible'],
                                proposal_work=proposal['work'], oracle_work=oracle['counts'],
                                exact_operations=exact['exact_operations']+oracle['operations']))
        basic = dict(reference=[-1, 2], matrix=[[1, 0]], bounds=[0])
        tiny_bad = dict(point=[(-2.0**-52).hex(), (2.0).hex()],
                        active_indices=[0], multipliers=[(1.0).hex()])
        check = qualify(basic, tiny_bad, Arithmetic())
        negative_checks.append(dict(name='sub_tolerance_infeasible_word',
                                    passed=not check['exact_linear_feasible'], evidence=check))
        bad_dual = dict(point=[(0.0).hex(), (2.0).hex()], active_indices=[0],
                        multipliers=[(-1.0).hex()])
        check = qualify(basic, bad_dual, Arithmetic())
        negative_checks.append(dict(name='negative_dual_rejected_as_lower_bound',
                                    passed=not check['dual_nonnegative'] and check['dual_lower_bound'] is None,
                                    evidence=check))
        for name, candidate in (
            ('nonfinite_word', dict(point=['inf', (2.0).hex()], active_indices=[], multipliers=[])),
            ('duplicate_support', dict(point=[(0.0).hex(), (2.0).hex()],
                                      active_indices=[0, 0], multipliers=[(0.5).hex(), (0.5).hex()]))):
            rejected = False
            try:
                qualify(basic, candidate, Arithmetic())
            except ValueError:
                rejected = True
            negative_checks.append(dict(name=name, passed=rejected))
        for name, expected in protocol['source_files'].items():
            if pin((ROOT/name).read_bytes()) != expected:
                raise RuntimeError('source changed')
        qualified = all(r['float_close'] and r['dual_bound'] and r['primal_bound'] for r in records)
        qualified = qualified and all(r['passed'] for r in negative_checks)
        result = dict(event=EVENT, complete=True, synthetic_functional_qualification_passed=qualified,
                      actual_model_quality_claimed=False, actual_checkpoint_reads=0,
                      new_model_forwards=0, neural_gradient_steps=0,
                      synthetic_projections=len(records), negative_validation_checks=negative_checks,
                      exactly_feasible_float_proposals=sum(r['exact_feasible'] for r in records),
                      float_feasibility_failures_are_retained=True, cases=records,
                      python=sys.version, numpy=np.__version__, affinity=sorted(os.sched_getaffinity(0)),
                      CPU_before_result=time.process_time()-cpu_start,
                      wall_before_result=time.monotonic()-started,
                      peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        identity = save('RESULT.json', result, mandatory=True)
        terminal = dict(event=EVENT, result=identity, qualified=qualified,
                        CPU_after_result_fsync=time.process_time()-cpu_start,
                        wall_after_result_fsync=time.monotonic()-started,
                        output_bytes=written, original_process_exit0_still_required=True)
        print(json.dumps(terminal, sort_keys=True), flush=True)
        if time.process_time()-cpu_start >= 60 or time.monotonic()-started >= 80:
            raise RuntimeError('postflush resource gate')
        return 0 if qualified else 1
    except BaseException as error:
        failure = dict(event=EVENT, complete=False, completed_cases=len(records),
                       failure_type=type(error).__name__, reason=str(error)[:1000],
                       CPU=time.process_time()-cpu_start, wall=time.monotonic()-started,
                       no_retry=True, actual_checkpoint_reads=0)
        save('FAILURE.json', failure, mandatory=True)
        print(json.dumps(failure, sort_keys=True), flush=True)
        return 1
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    raise SystemExit(main())
