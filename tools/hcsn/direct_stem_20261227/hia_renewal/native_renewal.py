"""Native Q24 event-stem affine core and independent CPU qualification.

Only the affine two-state transition is native. Matrix projections, channels,
exponentials and coefficient preparation remain external. No fallback exists.
"""
import argparse
import base64
import contextlib
import ctypes
import hashlib
import json
import math
import operator
from pathlib import Path
import platform
import sys
import tempfile
import traceback

Q = 1 << 24
ROW_MAX = Q*122//125
NAMES = ("db", "g", "rb", "da", "ra")
NATIVE_SHA = "2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028"
PROFILE_SHA = "a086dc550d29ad61c09636cffe908c67ebe57f82336c3513ca7f022b5d39f14b"
MODEL_SHA = "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26"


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


class NativeRenewal:
    def __init__(self, directory):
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

    def step(self, state, coefficients):
        if len(state) != 2 or len(coefficients) != 5:
            raise ValueError("require two state and five coefficient words")
        b, a = map(word, state)
        db, g, rb, da, ra = map(word, coefficients)
        if db+g+rb > Q or da+ra > Q or db+g > ROW_MAX or da > ROW_MAX:
            raise ValueError("native invariant/contraction guard would trap")
        result = int(self.boundary(b, a, db, g, rb)), int(self.ready(a, da, ra))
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


def qualify(directory, output, source_root=None):
    require_unoptimized()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    with (output/"stdout.log").open("x") as stdout, (output/"stderr.log").open("x") as stderr:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                return _qualify(directory, output, source_root)
            except BaseException as error:
                failure = dict(schema="hepta.hcsn.native-affine-renewal.failure.v2", passed=False,
                               python_optimize=sys.flags.optimize, error_type=type(error).__name__,
                               error_message=str(error), traceback=traceback.format_exc(),
                               runtime_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
                with (output/"FAILURE.json").open("x") as handle:
                    handle.write(json.dumps(failure, indent=2)+"\n")
                print(failure["traceback"], file=stderr)
                raise


def _qualify(directory, output, source_root=None):
    require_unoptimized()
    directory = Path(directory)
    native = NativeRenewal(directory)
    errors, ode_error, largest_row = [0., 0.], 0., 0.
    traces = []
    bound = 3.5/Q/(1-122/125)
    for profile in ("constant", "sweep", "switching", "oscillating"):
        for initial in ((0., 0.), (.5, .5), (1., 1.)):
            real, ode = initial, initial
            words = tuple(math.floor(x*Q+.5) for x in initial)
            integer = words
            trace = dict(profile=profile, initial=initial, steps=[])
            for drive, time_pre in controls(profile, 512):
                coeff = prepare(drive, time_pre)
                qc = quantize(coeff)
                words = native.step(words, qc)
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
        state = native.step(state, (db, g, rb, da, ra))
        require(state == (bc["expected"]["values"][0], ac["expected"]["values"][0]),
                "frozen service/native sequence mismatch")
    rejected = 0
    before = native.calls
    for case in workload["cases"]:
        if case["expected"]["status"] != "trapped":
            continue
        if case["function"] == "renewal_b_q24":
            b, a, db, g, rb = case["arguments"]
            state, qc = (b, a), (db, g, rb, 0, 0)
        else:
            a, da, ra = case["arguments"]
            state, qc = (0, a), (0, 0, 0, da, ra)
        try:
            native.step(state, qc)
        except ValueError:
            rejected += 1
        else:
            raise QualificationError("invalid native input admitted")
    require(rejected == 12 and native.calls == before, "invalid-input rejection or no-call gate failed")
    report = dict(schema="hepta.hcsn.native-affine-renewal.qualification.v2", passed=True,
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
        report["upstream_consumer_comparison"] = compare_upstream(native, source_root)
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
    with (output/"QUALIFICATION.json").open("x") as handle:
        handle.write(json.dumps(report, indent=2, allow_nan=False)+"\n")
    return report


def compare_upstream(native, source_root):
    require_unoptimized()
    root = Path(source_root)
    model_path = root/"tools/hcsn/direct_stem_20261227/upstream/model.py"
    require(hashlib.sha256(model_path.read_bytes()).hexdigest() == MODEL_SHA,
            "pinned upstream model source identity changed")
    sys.path.insert(0, str(root))
    import torch
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients, renewal_scan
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
            words = native.step(words, quantize(prepared, preparation=mode))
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
    return dict(source_sha256=MODEL_SHA, torch_version=torch.__version__, device="cpu",
                cpu_rng_unchanged=True, results=result,
                scope="pinned coefficient preparation and sequential scan; no dense-network native claim")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--output", required=True,
                        help="new output directory; an existing path is rejected")
    parser.add_argument("--source-root")
    args = parser.parse_args()
    print(json.dumps(qualify(args.directory, args.output, args.source_root), indent=2))
