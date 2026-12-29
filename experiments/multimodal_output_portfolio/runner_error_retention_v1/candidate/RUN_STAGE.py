import hashlib, json, os, resource, signal, subprocess, sys, time, traceback
from pathlib import Path

class ErrorState:
    """Process-local first exception identity plus independently retained later faults."""
    def __init__(self):
        self.first = None
        self.traceback = None
        self.first_error = None
        self.late_errors = []
        self.writes = []
        self._seen = []

    def capture(self, phase, exc, *, propagated=False):
        if propagated and any(exc is seen for seen in self._seen):
            return
        self._seen.append(exc)
        row = {"phase": phase, "type": type(exc).__name__, "object_id": id(exc)}
        if self.first is None:
            self.first = exc
            self.traceback = exc.__traceback__
            self.first_error = row
        else:
            self.late_errors.append(row)
        try:
            row["message"] = str(exc)
            row["traceback"] = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        except BaseException as formatting_error:
            row["message_available"] = False
            self.late_errors.append({"phase": phase + ":format-error", "type": type(formatting_error).__name__, "object_id": id(formatting_error)})

    def attempt(self, phase, operation):
        try:
            return True, operation()
        except BaseException as exc:
            self.capture(phase, exc, propagated=True)
            return False, None

    def snapshot(self):
        return {"first_error": self.first_error, "late_errors": list(self.late_errors), "write_attempts": list(self.writes)}

    def raise_first(self):
        if self.first is not None:
            raise self.first.with_traceback(self.traceback)


def write_bytes(path, data, errors, *, exclusive=True):
    """Retain short-write progress; one close attempt, including after a primary fault."""
    row = {"path": str(path), "requested_bytes": len(data), "written_bytes": 0, "opened": False, "fsynced": False, "closed": False, "complete": False}
    errors.writes.append(row)
    fd = None
    first = None
    saved_tb = None
    try:
        flags = os.O_WRONLY | os.O_CREAT | (os.O_EXCL if exclusive else os.O_TRUNC)
        fd = os.open(str(path), flags, 0o600)
        row["opened"] = True
        view = memoryview(data)
        while row["written_bytes"] < len(data):
            remaining = view[row["written_bytes"]:]
            count = os.write(fd, remaining)
            if type(count) is not int or not 0 < count <= len(remaining):
                raise OSError("os.write returned an invalid progress count")
            row["written_bytes"] += count
        os.fsync(fd)
        row["fsynced"] = True
    except BaseException as exc:
        first, saved_tb = exc, exc.__traceback__
        errors.capture("write:" + str(path), exc)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["closed"] = True
            except BaseException as exc:
                errors.capture("close:" + str(path), exc)
                if first is None:
                    first, saved_tb = exc, exc.__traceback__
    row["complete"] = row["written_bytes"] == len(data) and row["fsynced"] and row["closed"]
    if first is not None:
        raise first.with_traceback(saved_tb)
    return row


def read_file_bytes(path, errors, *, missing_ok=False, identity=False):
    handle = None
    faults = []
    chunks = []
    digest = hashlib.sha256() if identity else None
    try:
        handle = path.open("rb")
        for block in iter(lambda: handle.read(1048576), b""):
            if identity:
                digest.update(block)
            else:
                chunks.append(block)
    except BaseException as exc:
        faults.append(("read:" + str(path), exc, exc.__traceback__))
    finally:
        if handle is not None:
            try:
                handle.close()
            except BaseException as exc:
                faults.append(("read-close:" + str(path), exc, exc.__traceback__))
    if faults:
        # A disappearing /proc entry is expected only without any cleanup fault.
        expected_missing = missing_ok and len(faults) == 1 and isinstance(faults[0][1], (FileNotFoundError, ProcessLookupError))
        if not expected_missing:
            for phase, exc, saved_tb in faults:
                errors.capture(phase, exc)
        phase, exc, saved_tb = faults[0]
        raise exc.with_traceback(saved_tb)
    if identity:
        return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}
    return b"".join(chunks)


def file_identity(path, errors):
    return read_file_bytes(path, errors, identity=True)


def json_data(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def close_stream(handle, label, errors):
    state = {"flush": False, "fsync": False, "close": False}
    state["flush"], _ = errors.attempt(label + ":flush", handle.flush)
    state["fsync"], _ = errors.attempt(label + ":fsync", lambda: os.fsync(handle.fileno()))
    state["close"], _ = errors.attempt(label + ":close", handle.close)
    state["complete"] = all(state.values())
    return state


def live_owned_group(pgid, errors):
    relative = next(row.split(':', 2)[2] for row in read_file_bytes(Path('/proc/self/cgroup'), errors).decode().splitlines() if row.startswith('0::'))
    live = []
    for token in read_file_bytes(Path('/sys/fs/cgroup') / relative.lstrip('/') / 'cgroup.procs', errors).decode().split():
        try:
            raw = read_file_bytes(Path('/proc') / token / 'stat', errors, missing_ok=True).decode()
        except (FileNotFoundError, ProcessLookupError):
            continue
        fields = raw[raw.rfind(')') + 2:].split()
        if int(fields[2]) == pgid:
            assert int(fields[3]) == pgid
            if fields[0] != 'Z':
                live.append(int(token))
    return sorted(live)


def cleanup_owned(process, errors):
    state = {"pgid": process.pid, "complete": False, "performed_before_artifact_reads": False, "live_descendants_after": None}
    def signal_group():
        try:
            os.killpg(process.pid, signal.SIGKILL)
            state["signal_sent"] = True
        except ProcessLookupError:
            state["signal_sent"] = False
    signaled, _ = errors.attempt("cleanup:signal", signal_group)
    reaped, code = errors.attempt("cleanup:leader-wait", lambda: process.wait(timeout=5))
    if reaped:
        state["leader_exit_code"] = code
    def confirm_group():
        deadline = time.monotonic() + 5
        live = live_owned_group(process.pid, errors)
        while live and time.monotonic() < deadline:
            time.sleep(.02)
            live = live_owned_group(process.pid, errors)
        state["live_descendants_after"] = live
        assert not live, 'owned process group has live descendants after SIGKILL'
    confirmed, _ = errors.attempt("cleanup:descendants", confirm_group)
    state["complete"] = signaled and reaped and confirmed
    state["performed_before_artifact_reads"] = state["complete"]
    return state


def run_owned(argv, cwd, env, timeout, so, se, child_limits, errors):
    process = None
    opened = []
    state = {"launch_attempted": False, "process_started": False, "exit_code": None, "timed_out": False, "stream_cleanup": {}, "owned_group_cleanup": {"complete": False, "performed_before_artifact_reads": False}}
    try:
        a = so.open('xb'); opened.append(("stdout", a))
        b = se.open('xb'); opened.append(("stderr", b))
        state["launch_attempted"] = True
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=a, stderr=b, start_new_session=True, preexec_fn=child_limits)
        state["process_started"] = True
        try:
            state["exit_code"] = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            state["timed_out"] = True
            state["exit_code"] = 124
            raise
    except BaseException as exc:
        errors.capture("child-execution", exc, propagated=True)
    finally:
        if process is not None:
            state["owned_group_cleanup"] = cleanup_owned(process, errors)
        elif not state["launch_attempted"]:
            state["owned_group_cleanup"] = {"complete": True, "performed_before_artifact_reads": True, "process_not_started": True}
        # A failed Popen attempt without an owned identity remains unknown here.
        for label, handle in opened:
            state["stream_cleanup"][label] = close_stream(handle, label, errors)
    return state


def main(spec):
    errors = ErrorState()
    result = {"schema": "hepta.stochastic-finite-stage-retention.v2", "complete": False, "exit_code": None, "timed_out": False, "process_started": False, "launch_attempted": False, "owned_group_cleanup": {"complete": False, "performed_before_artifact_reads": False}, "sources_after": None, "prior_inputs_after": None, "stdout": None, "stderr": None}
    out = None
    name = None
    start = time.monotonic()
    try:
        root = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
        base = Path(spec['base']); repo = base / 'repo'; out = base / spec.get('gate_directory', 'gates_v1')
        assert base.resolve().is_relative_to((root / 'continuation-20261229').resolve())
        name = spec['name']; assert name.replace('-', '').isalnum()
        def ident(path):
            return file_identity(path, errors)
        fpath = repo / spec['freeze']
        assert ident(fpath)['sha256'] == spec['freeze_sha256']
        freeze = json.loads(read_file_bytes(fpath, errors)); expected = {}
        for group in ('stage_files', 'inherited_scientific_sources', 'build_dependencies'):
            for relative, value in freeze[group].items():
                assert not Path(relative).is_absolute() and '..' not in Path(relative).parts
                item = {k: value[k] for k in ('bytes', 'sha256')}
                assert relative not in expected or expected[relative] == item
                expected[relative] = item
        before = {relative: ident(repo / relative) for relative in expected}
        assert len(expected) == 148 and before == expected
        prior = freeze.get(spec.get('prior_artifact_key', 'prior_stationary_artifacts'), {})
        prior_expected = {relative: {k: item[k] for k in ('bytes', 'sha256')} for relative, item in prior.items()}
        prior_before = {relative: ident(Path(item['path'])) for relative, item in prior.items()}
        assert prior_before == prior_expected
        result.update({"sources_before": before, "prior_inputs_before": prior_before})
        env = dict(os.environ)
        env.update(PATH='/home/qian-qi/.cargo/bin:' + env.get('PATH', ''), CARGO_TARGET_DIR=str(Path(spec.get('cargo_target', str(root / 'target')))), CARGO_BUILD_JOBS='3', TMPDIR=str(root / 'tmp'), PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
        so = out / (name + '.stdout.log'); se = out / (name + '.stderr.log')
        assert not so.exists() and not se.exists()
        def child_limits():
            child_errors = ErrorState()
            try:
                science = bool(spec.get('science')); available = sorted(os.sched_getaffinity(0))
                os.sched_setaffinity(0, set(available[:1 if science else min(3, len(available))]))
                bound = 536870912 if science else 17179869184
                resource.setrlimit(resource.RLIMIT_AS, (bound, bound))
                limits = {'cpu_affinity': sorted(os.sched_getaffinity(0)), 'address_space_limit_bytes': list(resource.getrlimit(resource.RLIMIT_AS)), 'blas_threads': 1, 'cargo_build_jobs': 3, 'scientific_stage': science}
                names = [name + '.resources.json']
                if science:
                    names.append('SCIENTIFIC_RESOURCE_LIMITS.json')
                for filename in names:
                    write_bytes(out / filename, json_data(limits), child_errors)
            except BaseException as exc:
                child_errors.capture("preexec", exc, propagated=True)
                # Best effort only: Popen does not transport the child exception object.
                child_errors.attempt("preexec-error-file", lambda: write_bytes(out / (name + '.preexec-error.json'), json_data(child_errors.snapshot()), child_errors))
                child_errors.raise_first()
        result.update(run_owned(spec['argv'], repo / 'codex-rs', env, spec['timeout'], so, se, child_limits, errors))
        if result['owned_group_cleanup']['complete']:
            ok, after = errors.attempt("sources-after", lambda: {relative: ident(repo / relative) for relative in expected})
            if ok:
                result['sources_after'] = after; result['source_changed'] = before != after
            ok, after = errors.attempt("prior-after", lambda: {relative: ident(Path(item['path'])) for relative, item in prior.items()})
            if ok:
                result['prior_inputs_after'] = after; result['prior_input_changed'] = prior_before != after
            for field, path in [('stdout', so), ('stderr', se)]:
                ok, value = errors.attempt(field + ':identity', lambda path=path: ident(path))
                if ok:
                    result[field] = value
        result.update({'name': name, 'argv': spec['argv'], 'scientific_stage': bool(spec.get('science')), 'child_peak_rss_kib': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss})
    except BaseException as exc:
        errors.capture("stage", exc, propagated=True)
    result.update(errors.snapshot()); result['elapsed_seconds'] = time.monotonic() - start
    result['complete'] = errors.first is None and result.get('exit_code') == 0 and result.get('source_changed') is False and result.get('prior_input_changed') is False
    if out is not None and name is not None:
        errors.attempt("stage-receipt", lambda: write_bytes(out / (name + '.receipt.json'), json_data(result), errors))
    result.update(errors.snapshot())
    if errors.first is not None:
        result['complete'] = False
    errors.attempt("stage-summary", lambda: print(json.dumps(result, allow_nan=False)))
    errors.raise_first()
    code = result.get('exit_code')
    if code:
        raise SystemExit(code)
    raise SystemExit(0 if result['complete'] else 90)


if __name__ == '__main__':
    main(json.load(sys.stdin))
