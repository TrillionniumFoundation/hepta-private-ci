"""Owned-child cleanup; failed initial wait4 never authorizes a process-group signal."""
import errno
import os
import signal
import time

CLEANUP_SECONDS = 5.0
MAX_CLEANUP_POLLS = 1000


def observe_terminal(process, result, waited, stage):
    pid, status, usage = waited
    if pid == 0:
        return False
    if pid != process.pid or not (os.WIFEXITED(status) or os.WIFSIGNALED(status)):
        raise RuntimeError('wait4 did not return this owned child terminal')
    code = os.waitstatus_to_exitcode(status)
    process.returncode = code
    result.update(child_terminal_received=True, child_exit_code=code,
                  terminal_observed_stage=stage, terminal_unknown=False,
                  observed_wait4_usage={'cpu_user_seconds': usage.ru_utime,
                                        'cpu_system_seconds': usage.ru_stime,
                                        'peak_rss_kib': usage.ru_maxrss})
    return True


def cleanup_child(process, result):
    result.update(cleanup_attempted=process is not None, cleanup_completed=False,
                  cleanup_poll_attempted=0, cleanup_poll_completed=0,
                  cleanup_kill_attempted=0, cleanup_kill_sent=0,
                  cleanup_wait4_attempted=0, cleanup_wait4_returned=0,
                  cleanup_reap_completed=0,
                  cleanup_process_group_missing=False, cleanup_errors=[],
                  cleanup_timeout_seconds=CLEANUP_SECONDS,
                  cleanup_poll_cap=MAX_CLEANUP_POLLS)
    if process is None:
        result.update(child_handle_available=False, terminal_unknown=False)
        return
    result['child_handle_available'] = True
    if result.get('child_terminal_received'):
        result.update(cleanup_completed=True, terminal_unknown=False)
        return
    deadline = time.monotonic() + CLEANUP_SECONDS
    try:
        result['cleanup_poll_attempted'] += 1
        waited = os.wait4(process.pid, os.WNOHANG)
        result['cleanup_poll_completed'] += 1
        if observe_terminal(process, result, waited, 'cleanup_initial_poll'):
            result['cleanup_reap_completed'] = 1
    except BaseException as error:
        result['cleanup_errors'].append({'stage': 'initial_poll',
                                        'error_type': type(error).__name__, 'error': str(error)})
        no_child = isinstance(error, ChildProcessError) or getattr(error, 'errno', None) == errno.ECHILD
        result.update(cleanup_completed=False, terminal_unknown=True,
                      partial_child_work_may_be_unknown=True,
                      cleanup_signal_skipped=True,
                      cleanup_signal_skip_reason=('ECHILD_UNREAPED_OWNERSHIP_LOST' if no_child
                                                  else 'INITIAL_WAIT4_FAILED'),
                      hard_termination_confirmed=False)
        return
    if not result.get('child_terminal_received'):
        try:
            result['cleanup_kill_attempted'] += 1
            os.killpg(process.pid, signal.SIGKILL)
            result['cleanup_kill_sent'] += 1
        except ProcessLookupError:
            result['cleanup_process_group_missing'] = True
        except BaseException as error:
            result['cleanup_errors'].append({'stage': 'kill',
                                            'error_type': type(error).__name__, 'error': str(error)})
        while (not result.get('child_terminal_received') and time.monotonic() < deadline and
               result['cleanup_wait4_attempted'] < MAX_CLEANUP_POLLS):
            try:
                result['cleanup_wait4_attempted'] += 1
                waited = os.wait4(process.pid, os.WNOHANG)
                result['cleanup_wait4_returned'] += 1
                if observe_terminal(process, result, waited, 'cleanup_bounded_reap'):
                    result['cleanup_reap_completed'] = 1
            except BaseException as error:
                result['cleanup_errors'].append({'stage': 'reap',
                                                'error_type': type(error).__name__, 'error': str(error)})
            if not result.get('child_terminal_received'):
                time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
    known = bool(result.get('child_terminal_received'))
    result.update(cleanup_completed=known, terminal_unknown=not known,
                  hard_termination_confirmed=known and result.get('child_exit_code') == -signal.SIGKILL)
    if not known or result['cleanup_kill_attempted']:
        result['partial_child_work_may_be_unknown'] = True


def finalize_cost(process, result, before, after, wall_seconds):
    observed = {'cpu_user_seconds': after.ru_utime - before.ru_utime,
                'cpu_system_seconds': after.ru_stime - before.ru_stime,
                'cumulative_reaped_child_peak_rss_kib': after.ru_maxrss}
    result['observed_reaped_child_usage'] = observed
    result['whole_child_tree_wall_seconds'] = wall_seconds
    known = process is None or bool(result.get('child_terminal_received'))
    result['complete_child_cost_available'] = known
    if not known:
        result['whole_child_tree_cpu_seconds'] = None
        result['waited_process_peak_rss_kib'] = None
    elif process is None:
        result['whole_child_tree_cpu_seconds'] = observed['cpu_user_seconds'] + observed['cpu_system_seconds']
        result['waited_process_peak_rss_kib'] = after.ru_maxrss
    else:
        usage = result['observed_wait4_usage']
        result['whole_child_tree_cpu_seconds'] = usage['cpu_user_seconds'] + usage['cpu_system_seconds']
        result['waited_process_peak_rss_kib'] = usage['peak_rss_kib']
    result['child_cost_scope'] = (
        'wall includes bounded finally cleanup; known owned-child CPU/RSS use wait4; '
        'unknown CPU/RSS are null; reaped-child observations remain separate; no science completion inferred')
