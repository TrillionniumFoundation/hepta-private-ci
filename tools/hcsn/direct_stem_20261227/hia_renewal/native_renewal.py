"""Native Q24 event-stem affine core and independent CPU qualification.

Only the affine two-state transition is native. Matrix projections, channels,
exponentials and coefficient preparation remain external. No fallback exists.
"""
import argparse
import base64
import contextlib
import ctypes
import hashlib
import importlib
import json
import math
import operator
import os
from pathlib import Path
import platform
import sys
import tempfile
import traceback
import types

Q = 1 << 24
ROW_MAX = Q*122//125
NAMES = ("db", "g", "rb", "da", "ra")
NATIVE_SHA = "2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028"
PROFILE_SHA = "a086dc550d29ad61c09636cffe908c67ebe57f82336c3513ca7f022b5d39f14b"
# Retain the historical constant; it is not the default current comparison.
MODEL_SHA = "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26"
CURRENT_SOURCE_PROFILE = "direct-renewal-stable-gap-3e9df1af-v2"
MODEL_SOURCE_PROFILES = {
    "direct-renewal-normalized-143a05e-v1": MODEL_SHA,
    CURRENT_SOURCE_PROFILE: "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
}
CONFIG_SHA = "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e"


class QualificationError(RuntimeError):
    """An explicit qualification gate failed; never disabled by Python -O."""


def require(condition, message):
    if not condition:
        raise QualificationError(message)


def require_unoptimized():
    require(sys.flags.optimize == 0, "qualification requires Python optimization disabled (no -O/-OO)")


def word(raw):
    if isinstance(raw, bool) or type(raw).__name__ == "bool_":
        raise TypeError("integer Q24 word required, not bool")
    value = operator.index(raw)
    if not 0 <= value <= Q:
        raise ValueError("Q24 word outside [0,2**24]")
    return value


def quantize(coeff, *, preparation="exact"):
    if preparation not in ("exact", "float32"):
        raise ValueError("explicit exact or float32 preparation required")
    budget = 0. if preparation == "exact" else 2.**-23
    raw = tuple(float(coeff[name]) for name in NAMES)
    if any(not math.isfinite(x) or not 0 <= x <= 1 for x in raw):
        raise ValueError("finite normalized coefficients required")
    db, g, rb, da, ra = raw
    if db+g+rb > 1+budget or da+ra > 1+budget or db+g > 122/125+budget or da > 122/125+budget:
        raise ValueError("coefficient invariance/contraction domain")
    values = tuple(math.floor(x*Q) for x in raw)
    db, g, rb, da, ra = values
    if db+g+rb > Q or da+ra > Q or db+g > ROW_MAX or da > ROW_MAX:
        raise ValueError("floored coefficients fail exact native guards")
    return values


class RetentionError(RuntimeError):
    """The next native call is forbidden after any retention failure."""


def exception_record(error):
    return dict(module=type(error).__module__, type=type(error).__qualname__,
                message=str(error), representation=repr(error),
                traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)))


def sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def durable_json(path, value):
    """Create-only control; no truncation, overwrite or success on failed sync."""
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    if len(data) > 1024*1024:
        raise RetentionError("control exceeds one MiB; original failure remains non-success")
    with Path(path).open("xb") as handle:
        if handle.write(data) != len(data):
            raise RetentionError("short control write")
        handle.flush()
        os.fsync(handle.fileno())
    sync_directory(Path(path).parent)
    if Path(path).read_bytes() != data:
        raise RetentionError("control readback differs")


class NativeReturnPrefix:
    """One bounded journal; each request and outcome fsynced before continuing.

    Request durability precedes invocation. Outcome durability precedes the next
    scalar invocation, int conversion, or scientific assertion. A process abort
    can leave a request without an outcome; it never becomes a returned call.
    """
    MAX_RECORD_BYTES = 256*1024
    MAX_BYTES = 64*1024*1024
    MAX_RECORDS = 26000  # 2*12852 native calls + header/terminal, with bounded reserve.

    def __init__(self, output):
        self.path = Path(output)/"NATIVE_RETURNS.jsonl"
        self.fd = None
        self.poisoned = False
        self.closed = False
        self.durable_records = self.durable_bytes = 0
        self.last_sha256 = "0"*64
        self.stream_hash = hashlib.sha256()
        self.requests = self.invoked = self.returned = self.raised = 0
        self.durable_outcomes = 0
        self.pending = None
        self.last_observed = None
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            sync_directory(Path(output))
            self._append("header", dict(schema="hepta.hcsn.native-return-prefix.v1",
                runtime_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                native_sha256=NATIVE_SHA, profile_sha256=PROFILE_SHA,
                runtime_job_id=os.environ.get("HEPTA_RUNTIME_JOB_ID"),
                normal_terminal_status="external; not inferred from this journal"))
        except BaseException:
            self.poisoned = True
            self.release()
            raise

    def _sync(self):
        os.fsync(self.fd)

    def _append(self, kind, data):
        if self.poisoned or self.closed or self.fd is None:
            raise RetentionError("native return journal is closed or failed")
        record = dict(sequence=self.durable_records, previous_sha256=self.last_sha256,
                      kind=kind, data=data)
        try:
            line = (json.dumps(record, sort_keys=True, separators=(",", ":"),
                               allow_nan=False)+"\n").encode()
            if (len(line) > self.MAX_RECORD_BYTES or self.durable_records >= self.MAX_RECORDS
                    or self.durable_bytes+len(line) > self.MAX_BYTES):
                raise RetentionError("bounded native journal capacity exceeded")
            view = memoryview(line)
            while view:
                n = os.write(self.fd, view)
                if n <= 0:
                    raise RetentionError("native journal write made no progress")
                view = view[n:]
            self._sync()
        except BaseException:
            self.poisoned = True
            raise
        # These are ACKs of successful fsync, not merely successful write().
        self.durable_records += 1
        self.durable_bytes += len(line)
        self.last_sha256 = hashlib.sha256(line).hexdigest()
        self.stream_hash.update(line)

    def call(self, function, invoke, arguments, location):
        request = dict(call_sequence=self.requests+1, function=function,
                       arguments=list(arguments), location=location)
        self._append("request", request)
        self.requests += 1
        self.pending = request
        self.invoked += 1
        try:
            value = invoke(*arguments)
        except BaseException as original:
            observed = dict(call_sequence=self.requests, exception=exception_record(original))
            self.last_observed = dict(kind="raised", **observed)
            self.raised += 1
            try:
                self._append("raised", observed)
            except BaseException as storage_error:
                failure = RetentionError("native exception occurred and its journal retention failed")
                failure.original_native_exception = observed["exception"]
                failure.retention_exception = exception_record(storage_error)
                raise failure from original
            self.durable_outcomes += 1
            self.pending = None
            raise
        self.returned += 1
        observed = dict(call_sequence=self.requests, raw_return=value,
                        raw_type=type(value).__qualname__)
        self.last_observed = dict(kind="returned", **observed)
        self._append("returned", observed)
        self.durable_outcomes += 1
        self.pending = None
        return value

    def snapshot(self):
        return dict(path=self.path.name, durable_records=self.durable_records,
                    durable_bytes=self.durable_bytes,
                    durable_prefix_sha256=self.stream_hash.hexdigest(),
                    last_durable_record_sha256=self.last_sha256,
                    requests=self.requests, invocations_observed=self.invoked,
                    returns_observed=self.returned, exceptions_observed=self.raised,
                    durable_outcomes=self.durable_outcomes, pending_request=self.pending,
                    last_observed=self.last_observed, poisoned=self.poisoned,
                    closed=self.closed, normal_terminal_status="external; not inferred")

    def _verify(self):
        previous = "0"*64
        digest = hashlib.sha256()
        records = size = 0
        pending = None
        calls = outcomes = 0
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as handle:
            before = os.fstat(handle.fileno())
            written = os.fstat(self.fd)
            if (before.st_dev, before.st_ino, before.st_nlink, before.st_size) != (
                    written.st_dev, written.st_ino, 1, self.durable_bytes):
                raise RetentionError("journal readback identity differs")
            while True:
                line = handle.readline(self.MAX_RECORD_BYTES+1)
                if not line:
                    break
                if len(line) > self.MAX_RECORD_BYTES or not line.endswith(b"\n"):
                    raise RetentionError("incomplete or oversized native journal record")
                record = json.loads(line)
                if (record["sequence"] != records or record["previous_sha256"] != previous
                        or (json.dumps(record, sort_keys=True, separators=(",", ":"),
                                       allow_nan=False)+"\n").encode() != line):
                    raise RetentionError("native journal sequence or canonical bytes differ")
                kind, data = record["kind"], record["data"]
                if kind == "request":
                    if pending is not None or data["call_sequence"] != calls+1:
                        raise RetentionError("native request sequence differs")
                    calls += 1
                    pending = calls
                elif kind in ("returned", "raised"):
                    if pending is None or data["call_sequence"] != pending:
                        raise RetentionError("native outcome has no matching request")
                    outcomes += 1
                    pending = None
                elif kind == "header":
                    if records != 0:
                        raise RetentionError("native header is not first")
                elif kind == "terminal":
                    if records != self.durable_records-1 or pending is not None:
                        raise RetentionError("native terminal does not close its requests")
                else:
                    raise RetentionError("unknown native record kind")
                digest.update(line)
                previous = hashlib.sha256(line).hexdigest()
                records += 1
                size += len(line)
            after = os.fstat(handle.fileno())
            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                    after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
                raise RetentionError("native journal changed during readback")
        if (records != self.durable_records or size != self.durable_bytes
                or digest.hexdigest() != self.stream_hash.hexdigest()
                or previous != self.last_sha256 or calls != self.requests
                or outcomes != self.durable_outcomes or pending is not None):
            raise RetentionError("complete native journal readback differs")

    def finish(self, outcome):
        if outcome not in ("scientific_checks_completed", "failed"):
            raise RetentionError("unknown qualification outcome")
        try:
            self._append("terminal", dict(outcome=outcome, state=self.snapshot()))
            self._verify()
            self.release()
        except BaseException:
            self.poisoned = True
            raise
        self.closed = True
        return self.snapshot()

    def release(self):
        # Close once. An unsuccessful close is never silently retried or success.
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)


class NativeRenewal:
    def __init__(self, directory, retention):
        if not isinstance(retention, NativeReturnPrefix):
            raise TypeError("explicit native return retention required")
        self.retention = retention
        directory = Path(directory)
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise OSError("retained ELF requires Linux x86-64")
        if hashlib.sha256((directory/"profile.json").read_bytes()).hexdigest() != PROFILE_SHA:
            raise ValueError("native profile changed")
        data = base64.b64decode((directory/"renewal.so.base64").read_text().strip(), validate=True)
        if hashlib.sha256(data).hexdigest() != NATIVE_SHA:
            raise ValueError("native artifact changed")
        self.temporary = tempfile.TemporaryDirectory(prefix="hcsn-affine-native-")
        binary = Path(self.temporary.name)/"renewal.so"
        binary.write_bytes(data)
        self.library = ctypes.CDLL(str(binary))
        self.boundary = self.library.renewal_b_q24
        self.ready = self.library.renewal_a_q24
        self.boundary.argtypes, self.ready.argtypes = [ctypes.c_uint64]*5, [ctypes.c_uint64]*3
        self.boundary.restype = self.ready.restype = ctypes.c_uint64
        self.calls = 0

    def step(self, state, coefficients, *, location):
        if len(state) != 2 or len(coefficients) != 5:
            raise ValueError("require two state and five coefficient words")
        b, a = map(word, state)
        db, g, rb, da, ra = map(word, coefficients)
        if db+g+rb > Q or da+ra > Q or db+g > ROW_MAX or da > ROW_MAX:
            raise ValueError("native invariant/contraction guard would trap")
        result = (int(self.retention.call("renewal_b_q24", self.boundary,
                                          (b, a, db, g, rb), location)),
                  int(self.retention.call("renewal_a_q24", self.ready,
                                          (a, da, ra), location)))
        self.calls += 2
        if not all(0 <= x <= Q for x in result):
            raise ArithmeticError("native invariant failed")
        return result


def prepare(drive, time_pre):
    """Separate scalar Float64 preparation of the pinned physical coefficients."""
    if not math.isfinite(drive) or not math.isfinite(time_pre):
        raise ValueError("finite preactivations required")
    distance = .825-drive
    y = max(0., distance)
    z, gap = math.exp(-y), -math.expm1(-y)
    call = gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*math.exp(-4*y)-gap)
    put = (1+3*y)*math.exp(-3*y)
    hit = (.625+.5*y)*math.exp(-2*y) if distance >= 0 else 1-.375*math.exp(2*distance)
    call, put, hit = (min(1., max(0., x)) for x in (call, put, hit))
    sigmoid = 1/(1+math.exp(-time_pre)) if time_pre >= 0 else math.exp(time_pre)/(1+math.exp(time_pre))
    duration = .05+.95*sigmoid
    lam = .5+hit
    equilibrium = .5/lam
    db, da = math.exp(-.75*duration), math.exp(-lam*duration)
    delta = lam-.75
    integral = duration*db if abs(delta) < 1e-12 else db*(-math.expm1(-delta*duration))/delta
    g = .75*.25*hit*integral
    rb = -math.expm1(-.75*duration)*(3*call+9*put+4*equilibrium*hit)/16-g*equilibrium
    ra = -math.expm1(-lam*duration)*equilibrium
    return dict(db=db, g=g, rb=rb, da=da, ra=ra, call=call, put=put, hit=hit, duration=duration)


def controls(name, count):
    for t in range(count):
        if name == "constant":
            yield 0., -3.
        elif name == "sweep":
            yield -4.+8.*(t % 97)/96, -12.+24.*(t % 83)/82
        elif name == "switching":
            yield (5. if (t//11) % 2 else -5.), (-20. if t % 5 else 20.)
        elif name == "oscillating":
            yield 3.*math.sin(.137*t), 6.*math.cos(.071*t)
        else:
            raise ValueError("unknown profile")


def exact_integer_step(state, coeff):
    b, a = state
    db, g, rb, da, ra = coeff
    return (db*b+g*a+rb*Q+Q//2)//Q, (da*a+ra*Q+Q//2)//Q


def rk4(state, coeff):
    b, a = state
    dt = coeff["duration"]/128
    c, p, h = coeff["call"], coeff["put"], coeff["hit"]
    def slope(x, y):
        return .75*((3*c+9*p+4*y*h)/16-x), .5*(1-y)-h*y
    for _ in range(128):
        k1 = slope(b, a)
        k2 = slope(b+dt*k1[0]/2, a+dt*k1[1]/2)
        k3 = slope(b+dt*k2[0]/2, a+dt*k2[1]/2)
        k4 = slope(b+dt*k3[0], a+dt*k3[1])
        b += dt*(k1[0]+2*k2[0]+2*k3[0]+k4[0])/6
        a += dt*(k1[1]+2*k2[1]+2*k3[1]+k4[1])/6
    return b, a


def qualify(directory, output, source_root=None, *, source_profile=CURRENT_SOURCE_PROFILE):
    require_unoptimized()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    prefix = None
    try:
        with (output/"stdout.log").open("x") as stdout, (output/"stderr.log").open("x") as stderr:
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                prefix = NativeReturnPrefix(output)
                report = _qualify(directory, output, source_root, prefix, source_profile)
                retained = prefix.finish("scientific_checks_completed")
                for stream in (stdout, stderr):
                    stream.flush()
                    os.fsync(stream.fileno())
        # The scientific fields are unchanged. Success publication follows full
        # journal readback/close and log synchronization, never a pending return.
        report["native_return_retention"] = retained
        durable_json(output/"QUALIFICATION.json", report)
        return report
    except BaseException as error:
        failure = dict(schema="hepta.hcsn.native-affine-renewal.failure.v3", passed=False,
                       python_optimize=sys.flags.optimize, error_type=type(error).__name__,
                       requested_upstream_profile=source_profile if source_root is not None else None,
                       error_message=str(error), traceback=traceback.format_exc(),
                       runtime_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       normal_terminal_status="external; original normal is never rewritten",
                       retention_errors=[])
        if hasattr(error, "original_native_exception"):
            failure["original_native_exception"] = error.original_native_exception
            failure["original_retention_exception"] = error.retention_exception
        if prefix is not None:
            if not prefix.closed and not prefix.poisoned:
                try:
                    prefix.finish("failed")
                except BaseException as closing_error:
                    failure["retention_errors"].append(exception_record(closing_error))
            try:
                prefix.release()
            except BaseException as closing_error:
                failure["retention_errors"].append(exception_record(closing_error))
            failure["native_return_retention"] = prefix.snapshot()
        try:
            durable_json(output/"FAILURE.json", failure)
        except BaseException as saving_error:
            # A dead/full filesystem cannot be promised durable. Keep the
            # original exception and all secondary errors on actual stderr.
            print("Failure control could not be retained: "+repr(saving_error), file=sys.stderr)
            print(json.dumps(failure, sort_keys=True, allow_nan=False), file=sys.stderr)
        try:
            with (output/"stderr.log").open("a") as stderr:
                print(failure["traceback"], file=stderr)
                stderr.flush()
                os.fsync(stderr.fileno())
        except BaseException as saving_error:
            print("Failure stderr file could not be retained: "+repr(saving_error), file=sys.stderr)
        print(failure["traceback"], file=sys.stderr)
        raise


def _qualify(directory, output, source_root, retention, source_profile):
    require_unoptimized()
    require(type(source_profile) is str and source_profile in MODEL_SOURCE_PROFILES,
            "unknown upstream source profile")
    if source_root is not None:
        admit_upstream_import(source_root, source_profile)
    directory = Path(directory)
    native = NativeRenewal(directory, retention)
    errors, ode_error, largest_row = [0., 0.], 0., 0.
    traces = []
    bound = 3.5/Q/(1-122/125)
    for profile in ("constant", "sweep", "switching", "oscillating"):
        for initial in ((0., 0.), (.5, .5), (1., 1.)):
            real, ode = initial, initial
            words = tuple(math.floor(x*Q+.5) for x in initial)
            integer = words
            trace = dict(profile=profile, initial=initial, steps=[])
            for step_index, (drive, time_pre) in enumerate(controls(profile, 512)):
                coeff = prepare(drive, time_pre)
                qc = quantize(coeff)
                words = native.step(words, qc, location=("trajectory", profile, initial, step_index))
                integer = exact_integer_step(integer, qc)
                require(words == integer, "native/integer recurrence mismatch")
                b, a = real
                real = coeff["db"]*b+coeff["g"]*a+coeff["rb"], coeff["da"]*a+coeff["ra"]
                ode = rk4(ode, coeff)
                largest_row = max(largest_row, coeff["db"]+coeff["g"], coeff["da"])
                for j in range(2):
                    errors[j] = max(errors[j], abs(words[j]/Q-real[j]))
                    ode_error = max(ode_error, abs(ode[j]-real[j]))
                    require(0 <= words[j] <= Q, "state invariant failed")
                trace["steps"].append([drive, time_pre, *words, *real, *ode])
            traces.append(trace)
    require(max(errors) < bound, "native/Float64 recurrence error budget failed")
    require(ode_error < 2e-9, "independent RK4 error budget failed")
    require(largest_row < 122/125, "observed contraction bound failed")
    workload = json.loads((directory/"workload.json").read_text())
    valid = [c for c in workload["cases"] if c["expected"]["status"] == "returned"]
    require(len(valid) == 256, "frozen workload valid-case count changed")
    state = None
    for index in range(0, len(valid), 2):
        bc, ac = valid[index:index+2]
        b, a, db, g, rb = bc["arguments"]
        aa, da, ra = ac["arguments"]
        require(a == aa, "frozen scalar cases disagree on old ready state")
        if index % 64 == 0:
            state = b, a
        require(state == (b, a), "frozen sequence is not linked to preceding native result")
        state = native.step(state, (db, g, rb, da, ra), location=("frozen_service", index//2))
        require(state == (bc["expected"]["values"][0], ac["expected"]["values"][0]),
                "frozen service/native sequence mismatch")
    rejected = 0
    before = native.calls
    for case_index, case in enumerate(workload["cases"]):
        if case["expected"]["status"] != "trapped":
            continue
        if case["function"] == "renewal_b_q24":
            b, a, db, g, rb = case["arguments"]
            state, qc = (b, a), (db, g, rb, 0, 0)
        else:
            a, da, ra = case["arguments"]
            state, qc = (0, a), (0, 0, 0, da, ra)
        try:
            native.step(state, qc, location=("expected_rejection", case_index))
        except ValueError:
            rejected += 1
        else:
            raise QualificationError("invalid native input admitted")
    require(rejected == 12 and native.calls == before, "invalid-input rejection or no-call gate failed")
    report = dict(schema="hepta.hcsn.native-affine-renewal.qualification.v3", passed=True,
                  complete_trajectories=12, steps_per_trajectory=512, state_steps=6144,
                  native_calls=native.calls, native_integer_max_word_error=0,
                  maximum_state_errors=errors, independent_rk4_affine_max_error=ode_error,
                  maximum_observed_linear_row_sum=largest_row,
                  uniform_analytic_state_error_bound=bound,
                  frozen_service_sequence_steps_replayed=128,
                  invalid_inputs_rejected_before_ffi=rejected, native_sha256=NATIVE_SHA,
                  profile_sha256=PROFILE_SHA, native_scope="affine transition only",
                  runtime_slot_changed=False, independent_native_refinement_proved=False)
    if source_root is not None:
        report["upstream_consumer_comparison"] = compare_upstream(
            native, source_root, source_profile=source_profile)
    report["native_calls"] = native.calls
    report["python_version"] = sys.version
    report["python_optimize"] = sys.flags.optimize
    report["qualification_gates"] = "explicit require; optimization-disabled guard"
    report["runtime_source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["artifact_directory"] = str(directory.resolve())
    report["output_directory"] = str(output.resolve())
    report["execution_platform"] = platform.platform()
    trace_bytes = (json.dumps(traces, separators=(",", ":"), allow_nan=False)+"\n").encode()
    with (output/"TRAJECTORIES.json").open("xb") as handle:
        handle.write(trace_bytes)
    report["trajectory_sha256"] = hashlib.sha256(trace_bytes).hexdigest()
    report["trajectory_bytes"] = len(trace_bytes)
    return report


def check_comparison_source(source_root, source_profile):
    """Hash the exact declared files before either Torch or native work."""
    root = Path(source_root)
    require(type(source_profile) is str and source_profile in MODEL_SOURCE_PROFILES,
            "unknown upstream source profile")
    model_sha = MODEL_SOURCE_PROFILES[source_profile]
    source_directory = root/"tools/hcsn/direct_stem_20261227/upstream"
    source_hashes = {}
    for name, expected in (("config.py", CONFIG_SHA), ("model.py", model_sha)):
        observed = hashlib.sha256((source_directory/name).read_bytes()).hexdigest()
        require(observed == expected, "pinned upstream source profile mismatch: "+name)
        source_hashes[name] = observed
    check_import_origins(root)
    return model_sha, source_hashes


def same_function_code(actual, expected):
    fields = ("co_argcount", "co_posonlyargcount", "co_kwonlyargcount", "co_nlocals",
              "co_stacksize", "co_flags", "co_code", "co_names", "co_varnames",
              "co_freevars", "co_cellvars", "co_firstlineno", "co_linetable", "co_exceptiontable")
    if any(getattr(actual, key, None) != getattr(expected, key, None) for key in fields):
        return False
    if len(actual.co_consts) != len(expected.co_consts):
        return False
    for left, right in zip(actual.co_consts, expected.co_consts):
        if isinstance(left, types.CodeType) or isinstance(right, types.CodeType):
            if not (isinstance(left, types.CodeType) and isinstance(right, types.CodeType) and
                    same_function_code(left, right)):
                return False
        elif type(left) is not type(right) or repr(left) != repr(right):
            return False
    return True


def check_import_origins(source_root, *, require_model=False):
    """Reject a different cached package; never clear or relabel sys.modules."""
    root = Path(source_root).resolve()
    packages = (
        ("tools", "tools"), ("tools.hcsn", "tools/hcsn"),
        ("tools.hcsn.direct_stem_20261227", "tools/hcsn/direct_stem_20261227"),
        ("tools.hcsn.direct_stem_20261227.upstream", "tools/hcsn/direct_stem_20261227/upstream"),
    )
    for name, relative in packages:
        module = sys.modules.get(name)
        if module is None:
            continue
        expected = root/relative
        paths = getattr(module, "__path__", None)
        require(paths is not None and {Path(p).resolve() for p in paths} == {expected},
                "cached parent package does not belong to source root: "+name)
        filename = getattr(module, "__file__", None)
        if filename is not None:
            require(Path(filename).resolve() == expected/"__init__.py",
                    "cached parent package file mismatch: "+name)
    for short in ("config", "model"):
        name = "tools.hcsn.direct_stem_20261227.upstream."+short
        module = sys.modules.get(name)
        if module is None:
            require(not (require_model and short == "model"), "upstream model was not imported")
            continue
        expected = root/"tools/hcsn/direct_stem_20261227/upstream"/(short+".py")
        filename = getattr(module, "__file__", None)
        origin = getattr(getattr(module, "__spec__", None), "origin", None)
        require(isinstance(filename, str) and isinstance(origin, str) and
                Path(filename).resolve() == expected and Path(origin).resolve() == expected,
                "actual imported upstream origin mismatch: "+name)
        if short == "model":
            compiled = compile(expected.read_bytes(), str(expected), "exec", dont_inherit=True, optimize=0)
            expected_codes = {item.co_name: item for item in compiled.co_consts
                              if isinstance(item, types.CodeType)}
            for function_name in ("affine_coefficients", "renewal_scan"):
                function = getattr(module, function_name, None)
                code = getattr(function, "__code__", None)
                require(code is not None and getattr(function, "__module__", None) == name and
                        Path(code.co_filename).resolve() == expected,
                        "actual imported upstream function origin mismatch: "+function_name)
                require(function_name in expected_codes and
                        same_function_code(code, expected_codes[function_name]),
                        "actual imported upstream function body mismatch: "+function_name)


def admit_upstream_import(source_root, source_profile):
    """Complete actual module/path admission before a requested comparison's FFI."""
    root = Path(source_root).resolve()
    model_sha, before = check_comparison_source(root, source_profile)
    sys.path.insert(0, str(root))
    module = importlib.import_module("tools.hcsn.direct_stem_20261227.upstream.model")
    check_import_origins(root, require_model=True)
    after_sha, after = check_comparison_source(root, source_profile)
    require(model_sha == after_sha and before == after, "upstream source changed during import")
    return module, model_sha, after


def compare_upstream(native, source_root, *, source_profile=CURRENT_SOURCE_PROFILE):
    require_unoptimized()
    root = Path(source_root)
    module, model_sha, source_hashes = admit_upstream_import(root, source_profile)
    import torch
    affine_coefficients, renewal_scan = module.affine_coefficients, module.renewal_scan
    torch.set_num_threads(2)
    rng = torch.random.get_rng_state().clone()
    pairs = [(drive, time) for drive in (-10., -3., 0., .5, .82499, .825, .82501, 1., 2., 5., 10.)
             for time in (-100., -12., -3., 0., 3., 12., 100.)]
    result = {}
    for dtype, tolerance in ((torch.float64, 2e-14), (torch.float32, 5e-7)):
        drive = torch.tensor([x[0] for x in pairs], dtype=dtype).reshape(1, -1, 1)
        time = torch.tensor([x[1] for x in pairs], dtype=dtype).reshape(1, -1, 1)
        with torch.inference_mode():
            coeff = affine_coefficients(drive, time, .05, 1.)
            initial = torch.tensor([[.375]], dtype=dtype), torch.tensor([[.625]], dtype=dtype)
            real = renewal_scan(coeff, initial, "sequential")
        arrays = {name: coeff[name].reshape(-1).tolist() for name in NAMES}
        actual = [x.reshape(-1).tolist() for x in real]
        words = (3*Q//8, 5*Q//8)
        coefficient_error, state_error, raw_overshoot, overbox_rows = 0., 0., 0., 0
        for t, (d, tm) in enumerate(pairs):
            scalar = prepare(d, tm)
            prepared = {name: arrays[name][t] for name in NAMES}
            overshoot = max(0., prepared["db"]+prepared["g"]+prepared["rb"]-1,
                            prepared["da"]+prepared["ra"]-1)
            raw_overshoot = max(raw_overshoot, overshoot)
            overbox_rows += int(overshoot > 0.)
            coefficient_error = max(coefficient_error,
                                    max(abs(scalar[name]-prepared[name]) for name in NAMES))
            mode = "float32" if dtype == torch.float32 else "exact"
            words = native.step(words, quantize(prepared, preparation=mode),
                                location=("torch_comparison", str(dtype), t))
            state_error = max(state_error, *(abs(words[j]/Q-actual[j][t]) for j in range(2)))
        require(coefficient_error < tolerance, "pinned Torch coefficient error budget failed")
        require(state_error < 2e-5, "pinned Torch sequential-state error budget failed")
        result[str(dtype)] = dict(points=len(pairs), coefficient_max_error=coefficient_error,
                                  native_upstream_sequential_state_max_error=state_error,
                                  raw_coefficient_budget_overshoot=raw_overshoot,
                                  raw_coefficient_overbox_rows=overbox_rows,
                                  explicit_preparation_roundoff_budget=2.**-23 if dtype == torch.float32 else 0.,
                                  coefficient_adjustment="floor only; no clamp or projection; exact native guards retained")
    require(torch.equal(rng, torch.random.get_rng_state()), "CPU Torch RNG changed")
    return dict(source_profile=source_profile, source_sha256=model_sha,
                upstream_source_sha256=source_hashes,
                actual_imported_model_path=str(Path(module.__file__).resolve()),
                cached_parent_origins_checked=True,
                verified_function_bodies=("affine_coefficients", "renewal_scan"),
                torch_version=torch.__version__, device="cpu",
                cpu_rng_unchanged=True, results=result,
                scope="pinned coefficient preparation and sequential scan; no dense-network native claim")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--output", required=True,
                        help="new output directory; an existing path is rejected")
    parser.add_argument("--source-root")
    parser.add_argument("--source-profile", choices=tuple(MODEL_SOURCE_PROFILES),
                        default=CURRENT_SOURCE_PROFILE)
    args = parser.parse_args()
    print(json.dumps(qualify(args.directory, args.output, args.source_root,
                             source_profile=args.source_profile), indent=2))
