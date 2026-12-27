"""Validate retained action-table premises for the terminal-root coupling lemma.

No imported target code, Actor, solver, world generation, or graph/PMF rollout.
The mathematical argument is in METHOD_AND_PROTOCOL_ZH.md; this checks its
finite recorded premises, rather than claiming a general program proof.
"""
import ast
import gzip
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
from fractions import Fraction as F
from pathlib import Path

START, CPU = time.monotonic(), time.process_time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'actual_v1'
READS = []
TOKENS = {}


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def encoded(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def need(x, why):
    if not x:
        raise ValueError(why)


def token(s):
    return tuple(getattr(s, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def read(p, identity):
    p = p.absolute()
    a = p.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= 1048576, 'bounded input')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        need(token(os.fstat(f.fileno())) == token(a), 'opened identity')
        b = f.read(1048577)
    need(token(p.lstat()) == token(a), 'stable read')
    need(pin(b) == {k: identity[k] for k in ('bytes', 'sha256')}, 'input content: ' + p.name)
    if str(p) in TOKENS:
        need(TOKENS[str(p)] == token(a), 'unchanged original token')
    TOKENS[str(p)] = token(a)
    READS.append({'name': p.name, **pin(b)})
    need(sum(r['bytes'] for r in READS) <= 1048576, 'aggregate read cap')
    return b


def saved(x):
    need(len(x) <= 1048576, 'compressed input cap')
    raw = gzip.decompress(x) if x[:2] == b'\x1f\x8b' else x
    need(len(raw) <= 1048576, 'decoded input cap')
    return json.loads(raw)


def record(x):
    p = {F(v['payoff']): F(v['mass']) for v in x['pmf']}
    need(len(p) == len(x['pmf']) and set(p) <= {F(-1), F(1)}, 'terminal binary payoff atoms')
    need(all(v >= 0 for v in p.values()) and sum(p.values(), F(0)) == 1, 'unit distribution')
    mean = sum((v * m for v, m in p.items()), F(0))
    need(mean == F(x['value']) and F(x['calls']) == 1, 'terminal mean and one call')
    remaining, loss = F(1, 20), F(0)
    for value, mass in sorted(p.items()):
        take = min(remaining, mass)
        loss -= take * value
        remaining -= take
    need(remaining == 0 and loss * 20 == F(x['cvar95']), 'saved terminal CVaR')
    return p


def expired(*unused):
    raise TimeoutError('fixed 10 second wall / 4 second soft CPU cap')


def main():
    os.umask(0o077)
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576,) * 2)
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(10)
    OUT.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': 'wsp.terminal-root-retained-proof.v1', 'completed': False,
              'new_Actor_calls': 0, 'new_graph_DP_calls': 0, 'new_PMF_rollouts': 0,
              'new_candidates': 0, 'new_worlds': 0, 'new_optimizer_steps': 0,
              'scope': 'post-outcome explanation of two frozen development endpoints'}
    try:
        config_raw = (HERE / 'PROTOCOL_FROZEN.json').read_bytes()
        need(len(sys.argv) == 2 and hashlib.sha256(config_raw).hexdigest() == sys.argv[1], 'protocol SHA')
        config = json.loads(config_raw)
        need(pin(Path(__file__).read_bytes()) == config['source'], 'frozen source')
        pin_raw = read(HERE / 'INPUT_PINS.json', config['input_pins'])
        inputs = json.loads(pin_raw)
        blobs = {k: read(ROOT / v['path'], v) for k, v in inputs.items()}
        prior = saved(blobs['posthoc_result'])
        need(prior['completed'] and prior['per_world']['sha256'] == inputs['ordered_cases']['sha256'], 'prior ordered-case binding')
        need(prior['policy_comparison']['reachability_not_computed'], 'new mechanism question was open')
        old_config, new_config = saved(blobs['old_configuration']), saved(blobs['new_configuration'])
        need(old_config['dataset'] == new_config['dataset'], 'same complete frozen development dataset')
        need(old_config['materials_manifest'] == new_config['materials_manifest'], 'same original law-source manifest')
        core_ast = ast.parse(blobs['value_core'])
        terminal = [ast.literal_eval(n.value) for n in core_ast.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == 'TERMINAL' for t in n.targets)]
        need(terminal == [(0, 4, 5)], 'original terminal action declaration')
        graph_ast = ast.parse(blobs['exact_graph'])
        complete = next(n for n in graph_ast.body if isinstance(n, ast.FunctionDef) and n.name == 'complete_pmf')
        terminal_branches = [n for n in ast.walk(complete) if isinstance(n, ast.If)
                             and ast.dump(n.test) == ast.dump(ast.parse('a in (0, 4, 5)', mode='eval').body)]
        need(len(terminal_branches) == 1 and terminal_branches[0].orelse, 'original PMF terminal/continuation split')
        old, new = blobs['old_actions'], blobs['new_actions']
        need(len(old) == len(new) == 76984, 'complete saved action tables')
        cases = saved(blobs['ordered_cases'])
        need(len(cases) == 177 and [r['name'] for r in cases] == ['development_%03d' % i for i in range(177)], 'original ordered case set')
        start = 0
        changed_worlds = []
        complete_differences = []
        target = None
        for r in cases:
            n = r['states']
            need(type(n) is int and 1 <= n <= 76984 - start, 'case extent')
            aa, bb = old[start:start+n], new[start:start+n]
            need(all(a < 6 and b < 6 for a, b in zip(aa, bb)), 'action alphabet')
            changes = [i for i, (a, b) in enumerate(zip(aa, bb)) if a != b]
            need(len(changes) == r['action_differences_vs_old_F64'], 'complete per-case difference count')
            need(aa[0] == r['old_root_action'] and bb[0] == r['new_root_action'], 'saved root actions')
            if changes:
                changed_worlds.append(r['name'])
                complete_differences.extend(start+i for i in changes)
            if r['name'] == 'development_041':
                target = (start, n, aa, bb, changes)
            start += n
        need(start == 76984 and changed_worlds == ['development_041'] and len(complete_differences) == 1, 'sole fixed difference')
        start, n, aa, bb, changes = target
        need(n == 627 and aa[0] == bb[0] == 5 and len(changes) == 1 and changes[0] > 0, 'terminal-root lemma premises')
        ow, nw = saved(blobs['old_world']), saved(blobs['new_world'])
        need(ow['name'] == nw['name'] == 'development_041' and ow['states'] == nw['states'] == n, 'fixed world summaries')
        need(pin(aa) == ow['action_pins']['target012_original_f64'] and pin(bb) == nw['candidate_actions'], 'independent per-world vector digests')
        laws = {}
        for law in ('learned', 'independent'):
            before = ow['laws'][law]['target012_original_f64']
            after = nw['laws'][law]['target012_quantization_guard_RN32']
            pp, qq = record(before), record(after)
            need(pp == qq and before['value'] == after['value'] and before['calls'] == after['calls'], 'exact retained endpoint distributions')
            laws[law] = {'root_action': 5, 'root_occupancy_exact': '1',
                         'all_626_nonroot_occupancies_exact': '0',
                         'changed_state_occupancy_old_exact': '0',
                         'changed_state_occupancy_new_exact': '0',
                         'first_divergence_probability_exact': '0',
                         'root_inclusive_calls_exact': '1',
                         'root_continuation_calls_exact': '0',
                         'retained_PMF_equal': True, 'retained_mean_exact': before['value'],
                         'retained_CVaR95_exact': before['cvar95']}
        # Independent re-read validates retained inputs unchanged through checks.
        for k, identity in inputs.items():
            need(read(ROOT / identity['path'], identity) == blobs[k], 'final exact original bytes')
        result.update(completed=True, protocol=pin(config_raw), input_pins=pin(pin_raw),
                      sources={'value_core': inputs['value_core'], 'exact_graph': inputs['exact_graph']},
                      action_table_rows_compared=76984, worlds_compared=177,
                      changed_global_state=complete_differences[0], changed_world='development_041',
                      world_offset=start, world_states=n, changed_local_state=changes[0],
                      old_action=int(aa[changes[0]]), new_action=int(bb[changes[0]]),
                      terminal_root_lemma_applies=True, same_root_path_law_all177=True,
                      same_frozen_dataset=old_config['dataset'],
                      all177_claim_condition='same pinned original world/law inputs and retained action tables; prior evaluations established their provenance',
                      nonroot_initial_distribution_equivalence_claimed=False,
                      mathematical_proof_is_reviewed_lemma_not_automated_general_program_proof=True,
                      laws=laws, input_files_unchanged=True,
                      source_or_target_code_imports=0, retained_endpoint_PMF_records_checked=4)
    except BaseException as error:
        result.update(completed=False, error_type=type(error).__name__, error=str(error))
    result.update(input_read_count=len(READS), bytes_read=sum(x['bytes'] for x in READS),
                  process_CPU_seconds=time.process_time()-CPU, wall_seconds=time.monotonic()-START,
                  peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    out = encoded(result)
    need(len(out) <= 1048576, 'result cap')
    with (OUT / 'RESULT.json').open('xb') as f:
        f.write(out)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({'completed': result['completed'], 'result': pin(out),
                      'CPU_seconds': time.process_time()-CPU, 'wall_seconds': time.monotonic()-START,
                      'changed_global_state': result.get('changed_global_state'),
                      'changed_local_state': result.get('changed_local_state'),
                      'error': result.get('error')}, sort_keys=True), flush=True)
    signal.alarm(0)
    return 0 if result['completed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
