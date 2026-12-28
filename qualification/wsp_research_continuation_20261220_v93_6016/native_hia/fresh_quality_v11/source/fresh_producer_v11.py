# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Owner-internal one child, original PID wait4, exact fresh PMF receipt.

Not a hostile same-UID Python sandbox. The controller and pinned sources are
trusted. No API accepts a caller-selected result path, digest or quality bit.
An unconfirmed child retains the transaction; it cannot authorize an inverse.
"""
from collections import defaultdict
from fractions import Fraction as F
import gzip
import io
import os
from pathlib import Path
import resource
import secrets
import signal
import stat
import subprocess
import sys
import threading
import time
import quality_contract_v11 as q
from target012_binding_v1 import decoded


def file_identity(st):
    return tuple(getattr(st, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns',
                 'st_ctime_ns', 'st_mode', 'st_uid', 'st_gid', 'st_nlink'))


def read_regular(path, limit=4194304):
    path = Path(path)
    before = path.lstat()
    q.need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
           and before.st_size <= limit, 'bounded unique regular file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        q.need(file_identity(os.fstat(stream.fileno())) == file_identity(before), 'opened original file')
        raw = stream.read(limit + 1)
    q.need(len(raw) <= limit and file_identity(path.lstat()) == file_identity(before), 'unchanged complete file')
    return raw


def save_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def proc_identity(pid):
    raw = Path('/proc/' + str(pid) + '/stat').read_text()
    tail = raw[raw.rfind(')') + 2:].split()
    return {'pid': pid, 'start_ticks': int(tail[19]), 'process_group': int(tail[2])}


def child_limits():
    # Main-thread carrier; no NumPy is imported into it before fork.
    signal.setitimer(signal.ITIMER_REAL, 0)
    signal.setitimer(signal.ITIMER_PROF, 0)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.signal(signal.SIGPROF, signal.SIG_DFL)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, 15)


def reap_original(process, expected_identity, start):
    """Wait4 on one PID; TERM/KILL only while the original identity lives."""
    term_at = kill_at = None
    timed_out = interrupted = False
    original_error = None
    status = usage = None
    while status is None:
        try:
            pid, value, used = os.wait4(process.pid, os.WNOHANG)
            if pid == process.pid:
                status, usage = value, used
                break
            if time.monotonic() - start >= 122:
                raise RuntimeError('original child receipt exceeds the whole bounded wait')
            if time.monotonic() - start >= 120:
                timed_out = True
            if (timed_out or interrupted) and term_at is None:
                q.need(expected_identity is not None and proc_identity(process.pid) == expected_identity,
                       'original process identity required for termination')
                os.killpg(process.pid, signal.SIGTERM)
                term_at = time.monotonic()
            if term_at is not None and time.monotonic() - term_at >= 1 and kill_at is None:
                q.need(proc_identity(process.pid) == expected_identity, 'same original process for KILL')
                os.killpg(process.pid, signal.SIGKILL)
                kill_at = time.monotonic()
            if term_at is not None and time.monotonic() - term_at >= 2:
                raise RuntimeError('original termination unconfirmed within reserved grace')
            time.sleep(0.01)
        except ChildProcessError as error:
            raise RuntimeError('original child wait authority lost') from error
        except (ProcessLookupError, FileNotFoundError):
            # Absence alone is not a receipt; only wait4 may confirm termination.
            if term_at is not None and time.monotonic() - term_at >= 2:
                raise RuntimeError('no bounded original child receipt')
            time.sleep(0.01)
        except BaseException as error:
            if original_error is None:
                original_error, interrupted = type(error).__name__, True
            elif isinstance(error, RuntimeError):
                raise
    process.returncode = os.waitstatus_to_exitcode(status)
    timed_out = timed_out or time.monotonic() - start >= 120
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        group_quiescent = True
    else:
        group_quiescent = False
    q.need(group_quiescent, 'original process group has no retained descendant')
    return {'termination_confirmed': True, 'child_launched': True,
        'pid': process.pid, 'process_identity': expected_identity, 'wait_status': status,
        'exit_code': process.returncode, 'timed_out': timed_out, 'interrupted': interrupted,
        'interrupt_type': original_error, 'process_group_quiescent': True,
        'elapsed_wall_ns': int((time.monotonic() - start) * 1000000000),
        'child_user_seconds': usage.ru_utime, 'child_system_seconds': usage.ru_stime,
        'child_cpu_ns_observed': int((usage.ru_utime + usage.ru_stime) * 1000000000),
        'peak_rss_kib': usage.ru_maxrss}


def pmf_exact(value):
    q.need(type(value) is dict and set(value) == {'value', 'calls', 'cvar95', 'pmf'}, 'full fresh PMF fields')
    q.need(type(value['pmf']) is list and 1 <= len(value['pmf']) <= 10000, 'bounded complete PMF atoms')
    atoms = {}
    for atom in value['pmf']:
        q.need(type(atom) is dict and set(atom) == {'payoff', 'mass'}, 'exact atom schema')
        reward, mass = q.exact(atom['payoff']), q.exact(atom['mass'])
        q.need(-3 <= reward <= 1 and 0 <= mass <= 1 and reward not in atoms, 'unique payoff/mass domain')
        atoms[reward] = mass
    mean, calls, risk = (q.exact(value[x]) for x in ('value', 'calls', 'cvar95'))
    q.need(sum(atoms.values(), F()) == 1 and mean == sum((v * p for v, p in atoms.items()), F())
           and 1 <= calls <= 7 and risk == q.tail95(atoms), 'independent exact PMF validation')
    return atoms, mean, calls


class FixedFreshProducer:
    def __init__(self, configuration, configuration_sha256, source_root, execution_root):
        self.cfg = decoded(q.wire(configuration))
        q.need(q.pin(q.wire(self.cfg))['sha256'] == configuration_sha256, 'fixed whole producer configuration')
        q.need(self.cfg['schema'] == q.SCHEMA and q.wire(self.cfg['limits']) == q.wire(q.CHILD_LIMITS)
               and {k: self.cfg['dataset'][k] for k in q.DATASET} == q.DATASET
               and self.cfg['materials_manifest'] == q.MATERIALS, 'fixed scientific extent and roots')
        self.configuration_sha256 = configuration_sha256
        self.endpoint = q.endpoint(self.cfg['endpoint'])
        sys.set_int_max_str_digits(32768)
        self.source_root, self.root = Path(source_root), Path(execution_root)
        q.need(self.source_root.is_absolute() and self.root.is_absolute()
               and self.root.parent.is_dir() and not self.root.parent.is_symlink()
               and not self.root.exists(), 'new isolated child namespace')
        self.python = Path(self.cfg['python_path'])
        q.need(q.pin(read_regular(self.python, 16777216)) == self.cfg['python_executable'], 'frozen Python executable')
        self.sources_unchanged()
        self.identity = {'schema': q.SCHEMA, 'configuration_sha256': configuration_sha256,
            'sources_sha256': q.pin(q.wire(self.cfg['source_files']))['sha256'],
            'entry': self.cfg['source_files']['fresh_actor_pmf_v11.py'],
            'python_executable': self.cfg['python_executable']}
        self.context = None
        self._ran = False

    def sources_unchanged(self):
        q.need('fresh_actor_pmf_v11.py' in self.cfg['source_files'], 'fixed entry included')
        for name, identity in self.cfg['source_files'].items():
            q.need(Path(name).name == name and q.pin(read_regular(self.source_root / name)) == identity,
                   'fixed whole child source bytes: ' + name)

    def prepare(self, transaction, parent, candidate):
        q.need(self.context is None and q.pin(parent) == q.PARENT and q.pin(candidate) == self.endpoint['candidate'],
               'one internal materialization of actual native artifacts')
        self.root.mkdir(mode=0o700)
        (self.root / 'output').mkdir(mode=0o700)
        save_new(self.root / 'parent.json.gz', parent)
        save_new(self.root / 'candidate.json.gz', candidate)
        self.context = {'schema': q.SCHEMA, 'transaction': decoded(q.wire(transaction)),
            'nonce': secrets.token_hex(32), 'owner_process': proc_identity(os.getpid()),
            'configuration': self.cfg, 'configuration_sha256': self.configuration_sha256,
            'parent': q.PARENT, 'candidate': self.endpoint['candidate'], 'candidate_Q147': self.endpoint['candidate_Q147'],
            'parent_file': str(self.root / 'parent.json.gz'), 'candidate_file': str(self.root / 'candidate.json.gz'),
            'output_directory': str(self.root / 'output')}
        save_new(self.root / 'CONTEXT.json', q.wire(self.context))
        return decoded(q.wire(self.context))

    def run(self):
        q.need(self.context is not None and not self._ran, 'one owner-internal scientific child')
        self._ran = True
        receipt = {'termination_confirmed': True, 'child_launched': False,
                   'exit_code': None, 'classification': 'PRE_DISPATCH_REJECTED'}
        launched = False
        dispatch_entered = False
        try:
            self.sources_unchanged()
            q.need(threading.active_count() == 1 and len(list(Path('/proc/self/task').iterdir())) == 1,
                   'single-thread parent required for bounded preexec limits')
            q.need(q.pin(read_regular(self.python, 16777216)) == self.cfg['python_executable'], 'unchanged Python')
            q.need(read_regular(self.root / 'CONTEXT.json') == q.wire(self.context)
                   and q.pin(read_regular(self.root / 'parent.json.gz')) == q.PARENT
                   and q.pin(read_regular(self.root / 'candidate.json.gz')) == self.endpoint['candidate'],
                   'materialized owner artifacts unchanged')
            env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
                   'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
                   'PYTHONPYCACHEPREFIX': str(self.root / 'uncreated-pycache'),
                   **{k: '1' for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                                      'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')}}
            q.need(not Path(env['PYTHONPYCACHEPREFIX']).exists(), 'no stale task bytecode')
            log_paths = [self.root / 'stdout.log', self.root / 'stderr.log']
            logs = [os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb') for path in log_paths]
            try:
                dispatch_entered = True
                dispatch_started = time.monotonic()
                process = subprocess.Popen([str(self.python), '-B', str(self.source_root / 'fresh_actor_pmf_v11.py'),
                    str(self.root / 'CONTEXT.json'), q.pin(q.wire(self.context))['sha256']],
                    stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1], cwd=self.root,
                    env=env, start_new_session=True, close_fds=True, preexec_fn=child_limits)
                launched = True
                try:
                    identity = proc_identity(process.pid)
                except FileNotFoundError:
                    identity = None
                receipt = reap_original(process, identity, dispatch_started)
            finally:
                for stream in logs:
                    stream.flush()
                    os.fsync(stream.fileno())
                    stream.close()
            receipt['logs'] = {path.name: q.pin(read_regular(path)) for path in log_paths}
            self.sources_unchanged()
            q.need(not Path(env['PYTHONPYCACHEPREFIX']).exists(), 'no task bytecode produced')
            if (receipt['exit_code'] == 0 and not receipt['timed_out'] and not receipt['interrupted']
                    and receipt['process_identity'] is not None):
                evidence = self.validate_fresh_outputs(receipt)
                receipt.update(classification='FRESH_COMPLETE', evidence=evidence, qualified=evidence['qualified'])
            else:
                receipt.update(classification='TERMINATED_WITHOUT_QUALIFIED_RESULT', qualified=False)
        except BaseException as error:
            if dispatch_entered and not launched:
                raise RuntimeError('Popen entered but original launch/termination is unconfirmed') from error
            if launched and receipt.get('child_launched') is not True:
                raise RuntimeError('original launched child outcome remains unknown') from error
            if launched and receipt.get('termination_confirmed') is not True:
                raise RuntimeError('original launched child termination remains unknown') from error
            receipt.update(classification='TERMINATED_INVALID_OR_MISSING_EVIDENCE' if launched else 'PRE_DISPATCH_REJECTED',
                           qualified=False, error_type=type(error).__name__, error_message=str(error))
        q.need(receipt['termination_confirmed'] is True, 'only confirmed termination returns to owner')
        receipt['context_sha256'] = q.pin(q.wire(self.context))['sha256']
        save_new(self.root / 'PROCESS_RECEIPT.json', q.wire(receipt))
        return receipt

    def validate_fresh_outputs(self, receipt):
        validation_cpu = time.process_time()
        def validation_budget():
            q.need(time.process_time() - validation_cpu < 5,
                   'bounded quality validation preserves inverse host CPU')
        output = self.root / 'output'
        result_raw = read_regular(output / 'RESULT.json')
        final_raw = read_regular(output / 'FINALIZATION.json')
        result, final = decoded(result_raw), decoded(final_raw)
        context_sha = q.pin(q.wire(self.context))['sha256']
        q.need(result['schema'] == final['schema'] == q.SCHEMA
               and result['owner_context_sha256'] == final['owner_context_sha256'] == context_sha
               and q.wire(result['owner_context']) == q.wire(self.context['transaction'])
               and result['nonce'] == self.context['nonce']
               and q.wire(result['process_identity']) == q.wire(receipt['process_identity'])
               and result['parent'] == q.PARENT and result['candidate'] == self.endpoint['candidate']
               and result['candidate_Q147'] == self.endpoint['candidate_Q147'], 'actual same owner/PID/bytes/nonce')
        q.need(result['completed'] is True and final['completed'] is True
               and final['qualified'] is result['qualified'] and final['science_after_RESULT'] is False
               and {k: final['result'][k] for k in ('bytes', 'sha256')} == q.pin(result_raw)
               and final['whole_process_CPU_seconds'] <= 90 and final['wall_seconds'] < 120
               and receipt['child_cpu_ns_observed'] <= 91000000000
               and result['all_observed_inputs_unchanged'] is True, 'complete within-budget finalization')
        q.need(result['historical_quality_summary_used'] is False and result['production_applied'] is False
               and result['independent_confirmation'] is False and result['new_worlds'] == 0
               and result['neural_gradient_steps'] == result['solver_calls'] == 0, 'no extra science or adoption')
        manifest = result['artifacts_before_result']
        q.need(type(manifest) is dict and len(manifest) + 2 <= 192, 'bounded complete evidence manifest')
        retained, raw_total = {}, len(result_raw) + len(final_raw)
        for name, identity in manifest.items():
            validation_budget()
            rel = Path(name)
            q.need(not rel.is_absolute() and '..' not in rel.parts, 'owner-relative artifact')
            raw = read_regular(output / rel)
            q.need(q.pin(raw) == identity, 'actual scientific artifact bytes')
            raw_total += len(raw)
            q.need(raw_total <= 16777216, 'whole scientific artifact cap')
            retained[name] = raw
        actual_files = {str(path.relative_to(output)) for path in output.rglob('*') if path.is_file()}
        q.need(actual_files == set(manifest) | {'RESULT.json', 'FINALIZATION.json'}, 'no unlisted output')
        q.need(result['counts']['actual_Actor_predict_calls'] == 153968, 'all actual predictions')
        for role in q.ROLES:
            q.need(len(retained[role + '_ACTIONS.u8']) == 76984
                   and len(retained[role + '_SCORES.f64le']) == 76984 * 6 * 8, 'full actual outputs')
        q.need(result['counts']['complete_PMF_calls'] == 708
               and result['counts']['original_law_parses'] == 354
               and result['fresh_parent_PMFs'] == result['fresh_candidate_PMFs'] == 354,
               'both fresh endpoints and laws')
        dataset_raw = read_regular(Path(self.cfg['dataset_root']) / self.cfg['dataset']['file'])
        q.need(q.pin(dataset_raw) == q.DATASET, 'same source-bound world order')
        dataset = decoded(dataset_raw)
        q.need(result['world_order'] == [c['name'] for c in dataset['cases']], 'full original177 ordering')
        pools = {law: {role: defaultdict(F) for role in q.ROLES} for law in q.LAWS}
        totals = {law: {role: {'mean': F(), 'calls': F()} for role in q.ROLES} for law in q.LAWS}
        decreases = 0
        for case in dataset['cases']:
            validation_budget()
            raw = retained['worlds/' + case['name'] + '.json.gz']
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                plain = stream.read(8388609)
            q.need(len(plain) <= 8388608, 'bounded original PMF row')
            row = decoded(plain)
            q.need(row['name'] == case['name'] and row['states'] == case['states'] and row['start'] == case['start']
                   and set(row['laws']) == set(q.LAWS), 'fixed world/source span')
            for law in q.LAWS:
                q.need(set(row['laws'][law]) == set(q.ROLES), 'both freshly generated PMFs')
                means = {}
                for role in q.ROLES:
                    atoms, mean, calls = pmf_exact(row['laws'][law][role])
                    means[role] = mean
                    totals[law][role]['mean'] += mean / 177
                    totals[law][role]['calls'] += calls / 177
                    for reward, mass in atoms.items():
                        pools[law][role][reward] += mass / 177
                if means['candidate'] < means['e6']:
                    decreases += 1
        statistics = {law: {role: {**{k: str(v) for k, v in totals[law][role].items()},
            'pooled_CVaR95_loss': str(q.tail95(pools[law][role]))} for role in q.ROLES} for law in q.LAWS}
        gates = q.compare_exact(statistics)
        qualified = bool(result['actual_gate']['passed'] is True and decreases == 0 and all(item['passed'] for item in gates.values()))
        q.need(result['per_world_mean_decreases'] == decreases, 'fresh per-world gate independently counted')
        q.need(q.wire(result['statistics']) == q.wire(statistics)
               and q.wire(result['quality_by_law']) == q.wire(gates)
               and result['qualified'] is qualified, 'owner recomputes exact quality from full fresh PMFs')
        validation_budget()
        return {'qualified': qualified, 'reason': 'FRESH_DEVELOPMENT_QUALITY_PASSED' if qualified else 'FRESH_DEVELOPMENT_QUALITY_REJECTED',
                'result': q.pin(result_raw), 'finalization': q.pin(final_raw), 'artifacts': manifest,
                'statistics': statistics, 'quality_by_law': gates, 'actual_Actor_calls': 153968,
                'fresh_full_PMFs': 708, 'production_applied': False, 'independent_confirmation': False}
