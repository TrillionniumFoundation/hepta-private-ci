"""One finite postprocessing child; preserves original logs and fails closed on live groups."""
import os
import signal
import subprocess
import time


def process_group_alive(pid, pending, stage):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except BaseException as error:
        pending.append((error, stage))
        return None


def settle_child(p, state, pending):
    """At most one kill and one cleanup wait, sharing one ten-second budget."""
    try:
        leader = p.poll()
    except BaseException as error:
        pending.append((error, 'child-initial-poll'))
        leader = None
    group = process_group_alive(p.pid, pending, 'child-initial-group-probe')
    state['group_alive_before_cleanup'] = group
    if leader is None or group is not False:
        state['cleanup_attempted'] = True
        cleanup_started = time.monotonic_ns()
        deadline = cleanup_started + 10_000_000_000
        state['termination_attempts'] = 1
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except BaseException as error:
            pending.append((error, 'single-child-group-kill'))
        state['cleanup_wait_attempted'] = True
        try:
            p.wait(timeout=max(0.0, (deadline-time.monotonic_ns())/1e9))
        except subprocess.TimeoutExpired as error:
            state['cleanup_wait_timed_out'] = True
            pending.append((error, 'single-cleanup-wait-timeout'))
        except BaseException as error:
            pending.append((error, 'single-cleanup-wait-error'))
        group = process_group_alive(p.pid, pending, 'child-post-cleanup-group-probe')
        while group is True and time.monotonic_ns() < deadline:
            try:
                time.sleep(min(0.02, max(0.0, (deadline-time.monotonic_ns())/1e9)))
            except BaseException as error:
                pending.append((error, 'cleanup-group-probe-delay'))
                break
            group = process_group_alive(p.pid, pending, 'child-cleanup-group-probe')
        state['cleanup_elapsed_nanoseconds'] = time.monotonic_ns()-cleanup_started
    try:
        leader = p.poll()
    except BaseException as error:
        pending.append((error, 'child-final-poll'))
        leader = None
    state['actual_exit_code'] = leader
    state['group_alive_after_cleanup'] = group
    state['leader_and_group_absent'] = leader is not None and group is False


def run_child(command, output, io, state, report, role):
    io.need(role in ('driver','gate'), 'Exactly the fixed driver or independent gate process')
    pending = []
    p = None
    section_started = time.monotonic_ns()
    launched = None
    state.update(schema='a16-actual-postprocess-original-child-process-v1', argv=command,
        pid=None, launched=False, launch_attempted=False, actual_exit_code=None,
        timed_out=False, cleanup_attempted=False, cleanup_wait_attempted=False,
        cleanup_wait_timed_out=False, termination_attempts=0,
        cleanup_elapsed_nanoseconds=0, group_alive_after_cleanup=None,
        leader_and_group_absent=True, automatic_retry=False,
        full_stdio_files=dict(stdout='CHILD_STDOUT.original.bin',stderr='CHILD_STDERR.original.bin'),
        role=role, original_ML_or_bank_execution_requested=False,
        existing_frozen_actual_tree_metadata_requested=True, new_fixed_model_optimizer_requested=(role=='driver'))
    io.put(output, 'LAUNCH_INTENT.original.json', io.canonical(dict(
        schema='a16-actual-postprocess-child-launch-intent-v1', argv=command, role=role,
        candidate_manifest_sha256=io.NEW_SHA, child_timeout_seconds=300,
        cleanup_total_budget_seconds=10, child_launches_max=1, automatic_retry=False)))
    try:
        with (output/'CHILD_STDOUT.original.bin').open('xb') as stdout, \
                (output/'CHILD_STDERR.original.bin').open('xb') as stderr:
            try:
                state['launch_attempted'] = True
                state['leader_and_group_absent'] = False
                launched = time.monotonic_ns()
                p = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                    cwd=output,start_new_session=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
                state.update(pid=p.pid, launched=True, initial_wait_attempted=True)
                try:
                    p.wait(timeout=max(0.0,300-(time.monotonic_ns()-launched)/1e9))
                except subprocess.TimeoutExpired as error:
                    state['timed_out'] = True
                    pending.append((error, 'child-initial-timeout'))
                except BaseException as error:
                    pending.append((error, 'child-initial-wait-error'))
            except BaseException as error:
                pending.append((error, 'child-launch-error'))
            finally:
                if p is not None:
                    try:
                        settle_child(p, state, pending)
                    except BaseException as error:
                        state['leader_and_group_absent'] = False
                        pending.append((error, 'child-settlement-unconfirmed'))
                for stream, name in ((stdout,'stdout'),(stderr,'stderr')):
                    try:
                        stream.flush()
                        os.fsync(stream.fileno())
                    except BaseException as error:
                        pending.append((error, 'child-original-'+name+'-fsync'))
    except BaseException as error:
        pending.append((error, 'child-stdio-open-or-close-error'))
    state['elapsed_nanoseconds'] = time.monotonic_ns()-section_started
    state['child_budget_started_before_Popen'] = launched is not None
    state['launch_to_settlement_nanoseconds'] = None if launched is None else time.monotonic_ns()-launched
    for error, stage in pending:
        report(error, stage)
    io.put(output,'CHILD_PROCESS_RECEIPT.json',io.canonical(state))
    io.need(state['leader_and_group_absent'], 'HOLD: child leader/group absence not established')
    io.need(state['actual_exit_code']==0 and not state['timed_out']
            and not state['cleanup_wait_timed_out'] and not pending,
            'Exactly one real completed postprocessor; no process-control exception')
