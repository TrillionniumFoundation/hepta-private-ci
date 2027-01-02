"""Linux held-leader supervision. No claim about escaping descendants.

No Popen.poll/communicate or numeric-PGID signal after reap. File-backed logs
cannot be held open as a pipe by an exited leader's descendants.
"""
import os
from pathlib import Path
import signal
import subprocess
import time
from frozen_io_r1 import MIB, need, write_json


def proc_stat(pid):
    raw = (Path('/proc') / str(pid) / 'stat').read_bytes()
    need(len(raw) <= 4096, 'proc stat extent')
    fields = raw[raw.rfind(b')')+2:].split()
    need(len(fields) >= 20, 'complete proc stat')
    return {'pid': pid, 'state': fields[0].decode('ascii'), 'ppid': int(fields[1]),
            'pgid': int(fields[2]), 'sid': int(fields[3]),
            'start_ticks': int(fields[19]), 'stat_bytes': len(raw)}


class HeldChild:
    def __init__(self, directory, maximum_logs=2*MIB, maximum_observations=4096):
        self.directory = Path(directory)
        self.maximum_logs = maximum_logs
        self.maximum_observations = maximum_observations
        self.process = self.held = self.started = self.returncode = None
        self.reaped = self.closed_group = False
        self.observations = []

    def exited(self):
        need(self.process is not None and not self.reaped, 'original child held')
        event = os.waitid(os.P_PID, self.process.pid, os.WEXITED|os.WNOHANG|os.WNOWAIT)
        need(event is None or event.si_pid == self.process.pid, 'exact child waitid')
        return event

    def same_leader(self):
        need(self.held is not None and not self.reaped, 'held original group')
        row = proc_stat(self.process.pid)
        need(row['start_ticks'] == self.held['start_ticks']
             and row['pgid'] == row['sid'] == self.process.pid, 'held leader identity')
        return row

    def group(self):
        need(not self.reaped, 'observation precedes reap')
        start = time.monotonic()
        remaining, interval = signal.getitimer(signal.ITIMER_REAL)
        need(interval == 0, 'no periodic inherited timer')
        inherited_deadline = start+remaining if remaining else None
        old = signal.getsignal(signal.SIGALRM)
        def expired(number, frame):
            raise TimeoutError('procfs observer deadline')
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, min(0.5, remaining) if remaining else 0.5)
        members, scanned, byte_count = [], 0, 0
        try:
            self.same_leader()
            entries = os.listdir('/proc')
            need(len(entries) <= 65536, 'bounded procfs namespace')
            for name in entries:
                if not name.isdecimal():
                    continue
                try:
                    row = proc_stat(int(name))
                except FileNotFoundError:
                    continue
                scanned += 1
                byte_count += row['stat_bytes']
                need(byte_count <= 8*MIB and time.monotonic()-start < 0.5, 'bounded complete scan')
                if row['pgid'] == self.process.pid:
                    need(row['sid'] == self.process.pid, 'original session')
                    members.append(row)
            need(any(r['pid'] == self.process.pid for r in members), 'held leader visible')
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)
            if inherited_deadline is not None:
                signal.setitimer(signal.ITIMER_REAL, max(1e-9, inherited_deadline-time.monotonic()))
        self.observations.append({'elapsed_seconds': time.monotonic()-start,
            'at_seconds': time.monotonic()-self.started, 'scanned_processes': scanned,
            'stat_bytes': byte_count, 'members': members})
        need(len(self.observations) <= self.maximum_observations, 'observer count')
        return members

    def signal_group(self, number):
        self.same_leader()
        os.killpg(self.process.pid, number)

    def reap_empty(self):
        need(self.exited() is not None, 'original leader exited')
        for _ in range(2):
            need(not [r for r in self.group() if r['pid'] != self.process.pid], 'group has no other members')
        self.returncode = self.process.wait(timeout=1)
        self.reaped = self.closed_group = True
        return self.returncode

    def cleanup(self, budget):
        result = {'unknown': False, 'leader_reaped': self.reaped, 'group_observed_empty': self.closed_group}
        if self.process is None or self.reaped:
            return result
        try:
            if self.held is None:
                os.kill(self.process.pid, signal.SIGKILL)
                self.returncode = self.process.wait(timeout=1)
                self.reaped = True
                return {'unknown': True, 'leader_reaped': True, 'group_observed_empty': False,
                        'reason': 'owned PID stopped; group identity unavailable'}
            until = time.monotonic()+budget
            self.signal_group(signal.SIGTERM)
            kill_at = time.monotonic()+0.25
            sent_kill = False
            while time.monotonic() < until:
                event = self.exited()
                others = [r for r in self.group() if r['pid'] != self.process.pid]
                if event is not None and not others:
                    self.reap_empty()
                    return {'unknown': False, 'leader_reaped': True, 'group_observed_empty': True,
                            'returncode': self.returncode}
                if not sent_kill and time.monotonic() >= kill_at:
                    self.signal_group(signal.SIGKILL)
                    sent_kill = True
                time.sleep(0.01)
            raise TimeoutError('original group cleanup budget')
        except BaseException as exc:
            result.update(unknown=True, error=type(exc).__name__+': '+str(exc))
            return result

    def run(self, argv, cwd, env, seconds, check_global, cleanup_seconds=3):
        need(self.process is None and signal.getsignal(signal.SIGCHLD) in (signal.SIG_DFL, None),
             'one dispatch; default child wait ownership')
        self.started = time.monotonic()
        write_json(self.directory/'PROCESS_INTENT.private.json', {
            'argv': argv, 'cwd': str(cwd), 'env': env, 'wall_seconds': seconds,
            'cleanup_seconds': cleanup_seconds, 'start_new_session': True,
            'automatic_retries': 0, 'held_until_complete_group_observation': True,
            'escaping_descendant_isolation_qualified': False})
        failure = cleanup = None
        with (self.directory/'stdout.bin').open('xb') as out, (self.directory/'stderr.bin').open('xb') as err:
            try:
                self.process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=err, close_fds=True, start_new_session=True)
                self.held = proc_stat(self.process.pid)
                self.same_leader()
                write_json(self.directory/'PROCESS_IDENTITY.private.json', self.held)
                deadline = self.started+seconds
                while True:
                    check_global()
                    need(time.monotonic() < deadline, 'original child wall deadline')
                    need(sum(p.stat().st_size for p in (self.directory/'stdout.bin', self.directory/'stderr.bin'))
                         <= self.maximum_logs, 'combined log cap')
                    if self.exited() is not None:
                        self.reap_empty()
                        break
                    time.sleep(0.01)
            except BaseException as exc:
                failure = {'type': type(exc).__name__, 'error': str(exc)}
                cleanup = self.cleanup(cleanup_seconds)
            finally:
                out.flush(); err.flush()
                os.fsync(out.fileno()); os.fsync(err.fileno())
        result = {'returncode': self.returncode, 'failure': failure, 'cleanup': cleanup,
            'leader_reaped': self.reaped, 'group_observed_empty': self.closed_group,
            'elapsed_seconds': time.monotonic()-self.started,
            'observations': self.observations, 'automatic_retries': 0}
        write_json(self.directory/'PROCESS_TERMINAL.private.json', result)
        need(failure is None and self.reaped and self.closed_group, 'child supervision failed')
        return result
