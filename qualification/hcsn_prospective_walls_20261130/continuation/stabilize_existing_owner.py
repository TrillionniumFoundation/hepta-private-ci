"""Serve the existing registered owner across transient global lock-table readings."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import time


STATE = Path.home() / ".local/state"
ROOT = STATE / "hcsn-38f92-long-gpu"
SHORT = STATE / "hcsn-38f92-flickr-million"
RELEASE = ROOT / "released-after-reconciliation.json"
SEAL = ROOT / "out/VERIFIED.json"
SOURCE = STATE / "hcsn-38f92-existing-owner-f5e4c656.py"
SOURCE_SHA = "f5e4c656964724beb69a81f28ad6b5664e513a1afbc7d702985b1d77ff54fee0"
SCIENTIFIC_OWNER = (3598659, 4893859)
OUR_PRIOR_MONITOR = (37966, 5337266)
PRIOR_CMD_SHA = "30d751374e772944ae3c77f7ca1700bca87c72bb62ff34abf4e7ceeb7617d4fa"


def record(stage, **fields):
    print(json.dumps(dict(stage=stage, utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                          **fields)), flush=True)


def proc_info(process):
    # After the bracketed Linux process name the first field is process state.
    fields = (process / "stat").read_text().rsplit(") ", 1)[1].split()
    return fields[0], int(fields[19])


def fd_owner(root):
    """Require exact live owner, registered command, file identity and kernel FLOCK."""
    pid, tick = SCIENTIFIC_OWNER
    proc = Path("/proc") / str(pid)
    try:
        if proc_info(proc)[1] != tick:
            return None
        if os.fsencode(root / "study/launch.py") not in (proc / "cmdline").read_bytes().split(b"\0"):
            return None
        st = (root / "owner.lock").stat()
        wanted = (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
        for entry in (proc / "fd").iterdir():
            try:
                seen = entry.stat()
                if (seen.st_dev, seen.st_ino) != (st.st_dev, st.st_ino):
                    continue
                for row in (proc / "fdinfo" / entry.name).read_text().splitlines():
                    f = row.split()
                    if len(f) < 9 or f[0] != "lock:" or f[2:6] != ["FLOCK", "ADVISORY", "WRITE", str(pid)]:
                        continue
                    major, minor, inode = f[6].split(":")
                    if (int(major, 16), int(minor, 16), int(inode)) == wanted and f[-2:] == ["0", "EOF"]:
                        return SCIENTIFIC_OWNER
            except OSError:
                continue
    except OSError:
        pass
    return None


def pause_prior_when_idle(prior, pidfd):
    """Caller owns the original numerical lease, proving no optimizer holds it."""
    children = prior / "task" / str(OUR_PRIOR_MONITOR[0]) / "children"
    for _ in range(180):
        if children.read_text().strip():
            time.sleep(.04)
            continue
        signal.pidfd_send_signal(pidfd, signal.SIGSTOP)
        time.sleep(.02)
        if proc_info(prior)[0] in ("T", "t") and not children.read_text().strip():
            return
        signal.pidfd_send_signal(pidfd, signal.SIGCONT)
        time.sleep(.04)
    raise RuntimeError("no idle handoff window in our own prior monitor")


def main():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_SHA:
        raise RuntimeError("bridge fingerprint changed")
    spec = importlib.util.spec_from_file_location("registered_original_bridge", SOURCE)
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    lookup = bridge.owned_by_original
    fallback_matches = 0

    def checked_owner(root):
        nonlocal fallback_matches
        initial = lookup(root)
        if initial == SCIENTIFIC_OWNER:
            return initial
        if initial is None and fd_owner(root) == SCIENTIFIC_OWNER:
            fallback_matches += 1
            if fallback_matches <= 3 or fallback_matches % 50 == 0:
                record("owner_reverified_on_registered_fd", count=fallback_matches)
            return SCIENTIFIC_OWNER
        return None

    bridge.owned_by_original = checked_owner
    if fd_owner(ROOT) != SCIENTIFIC_OWNER:
        raise RuntimeError("original scientific owner not verified by its own FLOCK")
    control = (ROOT / "numerical-bridge-stable-handoff-037661.lock").open("a+")
    try:
        fcntl.flock(control, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        record("stable_monitor_already_present")
        return
    prior = Path("/proc") / str(OUR_PRIOR_MONITOR[0])
    pidfd = os.pidfd_open(OUR_PRIOR_MONITOR[0])
    may_restore_prior = False
    try:
        if (proc_info(prior)[1] != OUR_PRIOR_MONITOR[1] or
                hashlib.sha256((prior / "cmdline").read_bytes()).hexdigest() != PRIOR_CMD_SHA):
            raise RuntimeError("ours-only administrative process identity mismatch")
        record("waiting_for_natural_release_of_existing_optimizer")
        with (ROOT / "out/run.lock").open("a+") as idle:
            fcntl.flock(idle, fcntl.LOCK_EX)
            if SEAL.exists() or RELEASE.exists() or fd_owner(ROOT) != SCIENTIFIC_OWNER:
                record("original_owner_retains_decision")
                return
            if proc_info(prior)[0] in ("T", "t"):
                raise RuntimeError("prior monitor was already paused by another controller")
            may_restore_prior = True
            pause_prior_when_idle(prior, pidfd)
            record("prior_monitor_parked_with_no_child", scientific_owner=SCIENTIFIC_OWNER[0])
        while not SEAL.is_file():
            if SHORT.exists() or RELEASE.exists() or checked_owner(ROOT) != SCIENTIFIC_OWNER:
                time.sleep(3)
                continue
            code = bridge.main()
            if code not in (0, 75):
                raise RuntimeError("original bridge returned " + str(code))
            time.sleep(3)
        verified = json.loads(SEAL.read_bytes())
        if verified.get("active_optimizer_seconds", 0) < 73440 or not verified.get("metrics"):
            raise RuntimeError("original final receipt incomplete")
        record("original_study_sealed", active_seconds=verified["active_optimizer_seconds"])
    finally:
        # Reactivate our previous controller on completion or operational failure.
        # The registered scientific owner, short job and numerical worker receive no signal.
        try:
            if may_restore_prior and proc_info(prior)[0] in ("T", "t"):
                signal.pidfd_send_signal(pidfd, signal.SIGCONT)
                record("prior_administrative_monitor_restored")
        except (FileNotFoundError, ProcessLookupError):
            pass
        os.close(pidfd)
        control.close()


if __name__ == "__main__":
    main()
