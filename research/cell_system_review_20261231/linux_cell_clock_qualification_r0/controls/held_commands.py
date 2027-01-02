"""Eight exact failure49 held-leader functions plus explicit ACT budget adapters."""
import hashlib
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import time
import traceback
import custody as C
import source_guard as Q
import clock_common as K

WORK=Path(os.environ["CLOCK_SOURCE"]).resolve(strict=True)
ROOT=Path(os.environ["CLOCK_EVIDENCE"]).resolve(strict=True)/"stages"
RESOURCE=Path(os.environ["CLOCK_RESOURCE"]).resolve(strict=True)
TARGET=Path(os.environ["CARGO_TARGET_DIR"]).resolve(strict=True)
HOME_CACHE=Path(os.environ["CARGO_HOME"]).resolve(strict=True)
PRODUCTS=Path(os.environ["CLOCK_PRODUCTS"]).resolve(strict=True)
BAZEL_CACHE=RESOURCE/"bazel-cache"
MIB=1<<20
GIB=1<<30
START=time.monotonic()
DEADLINE=START+7185
CHILD=HELD=None
REAPED=False
OBSERVATIONS=[]
SCAN_COUNT=SCAN_BYTES=0
CALLS=[]
LAST_MONITOR=0.0
ENV=os.environ.copy()

def require(condition,message):
    C.need(condition,message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path,cap):
    return C.read(path,cap)

def save(name,value):
    return C.save(ROOT/name,value,16*MIB)

def monitor(force=False):
    global LAST_MONITOR
    now=time.monotonic()
    require(now<DEADLINE-240,"whole worker deadline with original240s custody reserve")
    if not force and now-LAST_MONITOR<5:return
    require(shutil.disk_usage(RESOURCE).free>=8*GIB,"remaining disk floor")
    for path,cap in ((HOME_CACHE,6*GIB),(TARGET,48*GIB),(PRODUCTS,2*GIB),
                     (BAZEL_CACHE,4*GIB),(RESOURCE,8*GIB),(ROOT.parent,3*GIB+16*MIB)):
        Q.tree_size(path,cap)
    K.log_bounds(ROOT.parent)
    LAST_MONITOR=now
def observer_alarm(number,frame):
    raise TimeoutError("bounded procfs observation exceeded 0.5s")

def process_stat(pid):
    raw=(Path("/proc")/str(pid)/"stat").read_bytes()
    require(len(raw)<=4096,"proc stat bound")
    tail=raw[raw.rfind(b")")+2:].split()
    require(len(tail)>=20,"complete proc stat")
    return {"pid":pid,"state":tail[0].decode("ascii"),"ppid":int(tail[1]),
            "pgid":int(tail[2]),"sid":int(tail[3]),"start_ticks":int(tail[19]),
            "stat_bytes":len(raw)}

def group_snapshot():
    global SCAN_COUNT,SCAN_BYTES
    require(CHILD is not None and not REAPED and HELD is not None,"original leader held")
    before=time.monotonic()
    require(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),"no inherited observer alarm")
    old_handler=signal.signal(signal.SIGALRM,observer_alarm)
    signal.setitimer(signal.ITIMER_REAL,0.5)
    members=[];scanned=0;byte_count=0
    try:
        leader=process_stat(CHILD.pid)
        require(leader["start_ticks"]==HELD["start_ticks"]
                and leader["pgid"]==leader["sid"]==CHILD.pid,"held leader identity")
        entries=os.listdir("/proc")
        require(len(entries)<=65536,"procfs entry bound")
        for name in entries:
            if not name.isdecimal():continue
            try: row=process_stat(int(name))
            except FileNotFoundError:continue
            scanned+=1;byte_count+=row["stat_bytes"]
            require(byte_count<=8*MIB and time.monotonic()-before<0.5,"procfs complete scan bound")
            if row["pgid"]==CHILD.pid:
                require(row["sid"]==CHILD.pid,"original group/session identity")
                members.append(row)
        require(any(r["pid"]==CHILD.pid for r in members),"held leader remains visible")
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old_handler)
    SCAN_COUNT+=1;SCAN_BYTES+=byte_count
    row={"at_seconds":time.monotonic()-START,"elapsed_seconds":time.monotonic()-before,
         "scanned_processes":scanned,"stat_bytes":byte_count,"members":members}
    OBSERVATIONS.append(row)
    require(len(OBSERVATIONS)<=4096,"group observation count")
    return members

def exited_without_reap():
    require(CHILD is not None and not REAPED,"live original child handle")
    event=os.waitid(os.P_PID,CHILD.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    if event is not None:
        require(event.si_pid==CHILD.pid,"waitid exact original child")
    return event

def signal_original_group(number):
    require(CHILD is not None and HELD is not None and not REAPED,"pre-reap signal only")
    leader=process_stat(CHILD.pid)
    require(leader["start_ticks"]==HELD["start_ticks"] and leader["pgid"]==CHILD.pid
            and leader["sid"]==CHILD.pid,"pre-signal original identity")
    os.killpg(CHILD.pid,number)

def reap_only_after_observed_empty():
    global REAPED
    require(exited_without_reap() is not None,"original leader has exited")
    for _ in range(2):
        members=group_snapshot()
        require(not [r for r in members if r["pid"]!=CHILD.pid],"no other observed original-group members")
    # No use of numeric PGID after this wait; the unreaped leader held it before.
    code=CHILD.wait(timeout=1)
    REAPED=True
    return code

def cleanup_original():
    result = {'leader_reaped': REAPED, 'original_group_observed_empty': False, 'unknown': False}
    if CHILD is None or REAPED:
        return result
    try:
        if HELD is None:
            os.kill(CHILD.pid, signal.SIGKILL)
            result.update(owned_pid_kill_attempted=True, unknown=True,
                          error='original group identity never captured; no numeric group signal')
            return result
        end = time.monotonic() + 8
        signal_original_group(signal.SIGTERM)
        term_at = time.monotonic()
        sent_kill = False
        while time.monotonic() < end:
            event = exited_without_reap()
            members = group_snapshot()
            others = [r for r in members if r['pid'] != CHILD.pid]
            if event is not None and not others:
                result.update(returncode=reap_only_after_observed_empty(),
                              leader_reaped=True, original_group_observed_empty=True)
                return result
            if not sent_kill and time.monotonic() - term_at >= 0.5:
                signal_original_group(signal.SIGKILL)
                sent_kill = True
            time.sleep(0.05)
        raise TimeoutError('original group cleanup did not close within eight seconds')
    except BaseException as error:
        result.update(unknown=True, error=type(error).__name__ + ': ' + str(error))
        return result

def run(label, argv, seconds, cwd=WORK / 'codex-rs'):
    global CHILD, HELD, REAPED, OBSERVATIONS, SCAN_COUNT, SCAN_BYTES
    monitor(force=True)
    require(CHILD is None or REAPED, 'one unreaped original child at a time')
    require(signal.getsignal(signal.SIGCHLD) in (signal.SIG_DFL, None), 'default wait ownership')
    CHILD = HELD = None
    REAPED = False
    OBSERVATIONS = []
    SCAN_COUNT = SCAN_BYTES = 0
    started = time.monotonic()
    absolute = min(DEADLINE - 15, started + seconds)
    require(absolute > started, 'command window already closed')
    intent = {'label': label, 'argv': [str(x) for x in argv], 'cwd': str(cwd),
              'absolute_deadline_relative_to_start': absolute - START,
              'timeout_seconds': seconds, 'start_new_session': True,
              'held_original_leader': True, 'automatic_retries': 0}
    save(label + '.intent.private.json', intent)
    failure = cleanup = None
    code = None
    with (ROOT / (label + '.stdout')).open('xb') as out, (ROOT / (label + '.stderr')).open('xb') as err:
        try:
            CHILD = subprocess.Popen([str(x) for x in argv], cwd=cwd, env=ENV,
                                     stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                     close_fds=True, start_new_session=True)
            HELD = process_stat(CHILD.pid)
            require(HELD['pgid'] == HELD['sid'] == CHILD.pid and HELD['ppid'] == os.getpid(),
                    'original direct child group identity')
            save(label + '.child.private.json', HELD)
            last_scan = 0.0
            while True:
                monitor()
                require(time.monotonic() < absolute, 'original command deadline')
                event = exited_without_reap()
                if event is not None:
                    members = group_snapshot()
                    require(not [r for r in members if r['pid'] != CHILD.pid],
                            'leader exited leaving original group members')
                    code = reap_only_after_observed_empty()
                    break
                if time.monotonic() - last_scan >= 5:
                    group_snapshot()
                    last_scan = time.monotonic()
                time.sleep(0.2)
        except BaseException as error:
            failure = {'type': type(error).__name__, 'error': str(error), 'traceback': traceback.format_exc()}
        finally:
            if CHILD is not None and not REAPED:
                cleanup = cleanup_original()
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    receipt = dict(intent, returncode=code, child=HELD, reaped=REAPED,
                   elapsed_seconds=time.monotonic() - started,
                   failure=failure, cleanup=cleanup, group_observations=OBSERVATIONS,
                   scans=SCAN_COUNT, stat_bytes=SCAN_BYTES,
                   descendant_escape_isolation_qualified=False,
                   complete_original_group_closed=bool(REAPED and failure is None))
    for suffix in ('stdout', 'stderr'):
        path = ROOT / (label + '.' + suffix)
        receipt[suffix] = {'bytes': path.stat().st_size, 'sha256': sha(read(path, 32 * MIB))}
    save(label + '.receipt.private.json', receipt)
    CALLS.append(receipt)
    if failure is not None:
        raise RuntimeError(label + ' supervisor failed: ' + failure['error'])
    return code

def summary_matches(line, count, ignored):
    suffix = rf', {ignored} skipped' if ignored else r'(?:, 0 skipped)?'
    match = re.search(rf'^\s*Summary\s+\[[^\]\r\n]+\]\s+{count} tests? run:\s*{count} passed'
                      rf'(?: \((?P<slow>[0-9]+) slow\))?{suffix}\s*$', line)
    return match is not None and (match.group('slow') is None or int(match.group('slow')) <= count)
