#!/usr/bin/env python3
"""One reviewed release-only invocation; no CLI input/capture options exist.

Execute on the original configured HOST only after source review.  This file
does not run on import.  The frozen C25 files and session history are unchanged.
"""
from pathlib import Path
import contextlib
import hashlib
import io
import json
import os
import stat
import sys
import types

HERE = Path(__file__).resolve().parent


def need(ok, message):
    if not ok:
        raise ValueError(message)


def regular(path, maximum=1024*1024):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, 'canonical original HOST path required')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid()
         and before.st_size <= maximum, 'original regular HOST source required')
    def identity(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid,
                value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        opened = os.fstat(fd)
        need(identity(before) == identity(opened), 'HOST source changed while opening')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(maximum+1)
        after = os.fstat(fd)
        need(len(raw) == before.st_size and identity(before) == identity(after)
             and identity(path.lstat()) == identity(after),
             'HOST source changed while reading')
        return raw
    finally:
        os.close(fd)


# Explicit source loading also works under Python -I -B.  This static pin is
# independent of the invocation manifest and never modifies global sys.path.
_compat_path = HERE/'release_only_compat.py'
_compat_raw = regular(_compat_path, 65536)
need(len(_compat_raw) == 23877 and hashlib.sha256(_compat_raw).hexdigest() ==
     '95eaf9f53acdc1414791159cdfaa0b488f9ea923a56504180c144f06f69a8daf',
     'fixed release-only consumer source differs')
_compat = types.ModuleType('hepta_c25_release_only_compatibility_pinned')
_compat.__file__ = str(_compat_path)
exec(compile(_compat_raw, str(_compat_path), 'exec'), _compat.__dict__)
ReleaseOnlyConsumer = _compat.ReleaseOnlyConsumer
DOMAIN, WINDOW_SECONDS, pin = _compat.DOMAIN, _compat.WINDOW_SECONDS, _compat.pin


def validate_cli(argv):
    need(argv == [], 'release-only entry accepts no capture, input, retry, session or clock options')


def read_manifest():
    raw = regular(HERE/'BINDING.private.json', 65536)
    manifest = json.loads(raw)
    need(manifest['schema'] == DOMAIN+'.invocation-binding', 'exact release-only binding required')
    for name, ref in manifest['candidate_sources'].items():
        pin(regular(HERE/name), ref, 'reviewed compatibility source '+name)
    manifest['_manifest_sha256'] = hashlib.sha256(raw).hexdigest()
    manifest['_manifest_bytes'] = len(raw)
    return manifest


def install(driver, original, manifest):
    """Only in-memory adapters of this distinct invocation; no old file writes."""
    consumer = ReleaseOnlyConsumer(original, manifest)
    driver._start_refusal_module = consumer
    original_regular = driver.regular
    session_state = Path(manifest['session'])/'STATE.json'

    def bound_regular(path, *args, **kwargs):
        raw = original_regular(path, *args, **kwargs)
        if Path(path) == session_state:
            pin(raw, manifest['initial_state'], 'exact current original session STATE')
        return raw
    driver.regular = bound_regular
    original_lock_identity = driver.operation_lock_identity

    def lock_identity(fd, expected):
        original_lock_identity(fd, expected)
        actual = os.fstat(fd)
        lock = manifest['lock']
        need((actual.st_dev, actual.st_ino, actual.st_uid, actual.st_gid,
              stat.S_IMODE(actual.st_mode), actual.st_nlink) ==
             (lock['dev'], lock['inode'], lock['uid'], lock['gid'], lock['mode'], lock['nlink']),
             'original session mutex identity differs')
    driver.operation_lock_identity = lock_identity
    original_phone = driver.Phone
    terminal_raw = regular(Path(manifest['terminal']['path']), 65536)
    pin(terminal_raw, manifest['terminal'], 'root original terminal read artifact')
    terminal_value = json.loads(terminal_raw)
    need(terminal_value.get('generation') == manifest['subject']['generation']
         and terminal_value.get('display_id') == manifest['subject']['display_id']
         and terminal_value.get('status') == 'release_requested'
         and terminal_value.get('release_verified') is False
         and terminal_value.get('requires_independent_owned_display_and_task_absence') is True,
         'original terminal protocol differs')

    class ReleasePhone(original_phone):
        def __init__(self, out, fd, state):
            super().__init__(out, fd, state)
            lock_identity(fd, os.fstat(fd))
            driver.put(out/'RELEASE-COMPAT-INVOCATION.json', driver.encoded({
                'schema': DOMAIN+'.provenance', 'original_sources_unchanged': True,
                'historical_input_authority_extended': False, 'input_options_available': False,
                'input_authorized': False, 'cleanup_authorized': False,
                'terminal_already_present_required': True, 'new_stop_requests_allowed': False,
                'original_driver': manifest['driver'], 'original_consumer': manifest['consumer'],
                'compatibility_sources': manifest['candidate_sources'],
                'manifest_sha256': manifest['_manifest_sha256'],
                'original_failed_release': manifest['original_failed_release'],
                'root_terminal_read_artifact': manifest['terminal'],
            }))

        def lock_check(self):
            super().lock_check()
            lock_identity(self.fd, os.fstat(self.fd))

        def allow(self, cmd):
            need(type(cmd) is list and cmd and cmd[0] not in ('input', 'am', 'touch', 'mkdir'),
                 'release-only extension forbids all input, launches and new helper markers')
            return super().allow(cmd)

        def command(self, cmd, label, timeout=20, allowed=(0,), *, deadline=None):
            window = getattr(self, '_release_read_window', None)
            if window is not None:
                began, end = window
                now = driver.time.monotonic()
                need(began <= now < end, 'fresh release observation deadline expired')
                timeout = min(timeout, end-now)
            result = super().command(cmd, label, timeout, allowed, deadline=deadline)
            if window is not None:
                need(now <= driver.time.monotonic() < end, 'release read exceeded current 15-second window')
            if cmd == ['cat', self.state['remote']+'/terminal.json']:
                rc, raw = result
                need(rc == 0 and json.loads(raw) == terminal_value,
                     'current original terminal differs from root observed terminal')
            return result
    driver.Phone = ReleasePhone
    original_observation = driver.app_observation

    def bounded_observation(phone, out, label):
        need(label in ('release-admission', 'owned-release-guard'), 'only original release observation allowed')
        need(not hasattr(phone, '_release_read_window'), 'overlapping release observation prohibited')
        began = driver.time.monotonic()
        phone._release_read_window = (began, began+WINDOW_SECONDS)
        try:
            value = original_observation(phone, out, label)
            need(began <= driver.time.monotonic() < began+WINDOW_SECONDS,
                 'complete current App/resource observation is stale')
            return value
        finally:
            del phone._release_read_window
    driver.app_observation = bounded_observation
    return consumer


def main(argv=None):
    validate_cli(sys.argv[1:] if argv is None else argv)
    manifest = read_manifest()
    path = Path(manifest['driver']['path'])
    raw = regular(path); pin(raw, manifest['driver'], 'frozen C25 driver')
    driver = types.ModuleType('hepta_c25_original_in_distinct_release_only_invocation')
    driver.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), driver.__dict__)
    original = driver.start_refusal_api()
    pin(regular(Path(manifest['consumer']['path'])), manifest['consumer'], 'frozen C25 consumer')
    install(driver, original, manifest)
    old_argv, output = sys.argv, io.StringIO()
    try:
        sys.argv = [str(path), 'release', '--session', manifest['session']]
        with contextlib.redirect_stdout(output):
            rc = driver.main()
    finally:
        sys.argv = old_argv
    original_result = json.loads(output.getvalue())
    out = Path(original_result['evidence_dir'])
    result = {
        'schema': DOMAIN+'.result', 'passed': original_result.get('passed') is True,
        'returncode': rc, 'evidence_dir': str(out),
        'original_driver_result_from_compatibility_invocation': driver.reference(out/'RESULT.json'),
        'original_failed_release_preserved': manifest['original_failed_release'],
        'compatibility_provenance': driver.reference(out/'RELEASE-COMPAT-INVOCATION.json')
            if (out/'RELEASE-COMPAT-INVOCATION.json').exists() else None,
        'input_authorized': False, 'cleanup_authorized': False,
        'input_authority_extended': False, 'new_phone_inputs': 0,
        'new_stop_requests': 0, 'old_history_reconstructed': False,
        'owned_release_verified': original_result.get('owned_release_verified') is True,
        'app_cleanup_claimed': False, 'original_driver_result': original_result,
    }
    driver.put(out/'RELEASE-COMPAT-RESULT.json', driver.encoded(result))
    print(json.dumps(result, ensure_ascii=False))
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
