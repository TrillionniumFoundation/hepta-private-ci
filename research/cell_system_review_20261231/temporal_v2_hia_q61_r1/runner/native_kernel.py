"""Guarded calls to the pinned HIA Q61 machine image and an independent oracle."""
import ctypes
import hashlib
import mmap
import struct
import time

U64 = (1 << 64) - 1
F = 1 << 37
H = 1 << 27
LIMIT = 1 << 64
MAX_TAU = 86_400_000_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, lower, upper):
    require(type(value) is int and lower <= value <= upper, "Exact bounded integer required")


def truncate(numerator, denominator):
    magnitude = abs(numerator) // denominator
    return -magnitude if numerator < 0 else magnitude


def packet(old, drive, prediction, tau, dt, previous):
    return struct.pack("<8Q", 2, int(previous), tau, dt, old & U64,
                       (old >> 64) & U64, drive & U64, prediction & U64)


def expected(raw):
    version, previous, tau, dt, low, high, drive, prediction = struct.unpack("<8Q", raw)
    old = int.from_bytes(struct.pack("<2Q", low, high), "little", signed=True)
    drive = drive if drive < (1 << 63) else drive - (1 << 64)
    prediction = prediction if prediction < (1 << 63) else prediction - (1 << 64)
    # Direct unbounded numerator, independent of the native difference/product,
    # limb division and whole-value correction. No Fraction or shadow derivative.
    state = drive * F if not previous else truncate(tau * old + dt * drive * F, tau + dt)
    activation = truncate(state, F)
    return raw + state.to_bytes(16, "little", signed=True) + struct.pack(
        "<4Q", activation & U64, abs(activation - prediction), int(activation > 0),
        102 if previous else 0)


class NativeKernel:
    """Reuse one RX image, with fresh guarded buffers for every physical call."""

    def __init__(self, image, ledger, checks):
        self.mapping = mmap.mmap(-1, len(image), prot=mmap.PROT_READ | mmap.PROT_WRITE)
        self.mapping.write(image)
        address = ctypes.addressof(ctypes.c_char.from_buffer(self.mapping))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
        libc.mprotect.restype = ctypes.c_int
        if libc.mprotect(address, len(image), mmap.PROT_READ | mmap.PROT_EXEC):
            raise OSError(ctypes.get_errno(), "mprotect")
        self.entry = ctypes.CFUNCTYPE(ctypes.c_uint64, *([ctypes.c_void_p, ctypes.c_uint64] * 3))(address)
        self.ledger, self.checks = ledger, checks
        self.calls = self.elapsed_ns = self.cpu_ns = self.division_rounds = 0

    def call(self, raw, capacity=135, wanted=112):
        guard = bytes([0x71]) * 16
        initial, workspace = bytes([0xA5]) * capacity, bytes([0x3C]) * 17
        source_buffer = ctypes.create_string_buffer(guard + raw + guard, len(raw) + 32)
        output_buffer = ctypes.create_string_buffer(guard + initial + guard, capacity + 32)
        work_buffer = ctypes.create_string_buffer(guard + workspace + guard, len(workspace) + 32)
        cpu_start, start = time.process_time_ns(), time.perf_counter_ns()
        returned = self.entry(ctypes.addressof(source_buffer) + 16, len(raw),
                              ctypes.addressof(output_buffer) + 16, capacity,
                              ctypes.addressof(work_buffer) + 16, len(workspace))
        elapsed, cpu = time.perf_counter_ns() - start, time.process_time_ns() - cpu_start
        output = output_buffer.raw[16:16 + capacity]
        self.calls += 1
        self.elapsed_ns += elapsed
        self.cpu_ns += cpu
        self.ledger.write(struct.pack("<IIQQQ", len(raw), len(output), returned, elapsed, cpu) + raw + output)
        require(source_buffer.raw == guard + raw + guard, "Input/guard changed")
        require(work_buffer.raw == guard + workspace + guard, "Workspace/guard changed")
        require(output_buffer.raw[:16] == guard and output_buffer.raw[-16:] == guard, "Output guard changed")
        require(returned == wanted, "Unexpected native status: " + str(returned))
        self.checks["native_source_workspace_and_guards"] += 1
        if wanted == 112:
            require(output[:112] == expected(raw), "Native transition differs from direct integer oracle")
            require(output[112:] == initial[112:], "Unused output suffix changed")
            self.checks["complete_native_reply_matches_integer_oracle"] += 1
            self.division_rounds += struct.unpack_from("<Q", output, 104)[0]
        else:
            require(output == initial, "Rejected request changed output")
            self.checks["transactional_native_rejection"] += 1
        return output[:112]


def validate_history(history, tau):
    integer(tau, 1, MAX_TAU)
    width = history["config"]["width"]
    integer(width, 1, 256)
    ticks = history["ticks"]
    require(type(ticks) is list and 1 <= len(ticks) <= 1024, "Bounded complete prefix required")
    last = 0
    for sequence, tick in enumerate(ticks, 1):
        integer(tick["sequence"], 1, U64)
        require(tick["sequence"] == sequence, "Replay must start at sequence one with no gaps")
        integer(tick["monotonic_micros"], 1, U64)
        require(tick["monotonic_micros"] > last, "Strictly increasing original clock required")
        last = tick["monotonic_micros"]
        for name in ("drive_q24", "prediction_q24"):
            values = tick[name]
            require(type(values) is list and len(values) == width, "Original vector width required")
            for value in values:
                integer(value, -H, H)
    return width


def replay(kernel, history, tau):
    width = validate_history(history, tau)
    start = time.perf_counter_ns()
    before = kernel.calls, kernel.elapsed_ns, kernel.cpu_ns, kernel.division_rounds
    states, outputs, errors = [], [], []
    old, clock = [0] * width, 0
    for tick in history["ticks"]:
        dt = 0 if not clock else tick["monotonic_micros"] - clock
        new, activation, error = [], [], 0
        for previous, drive, prediction in zip(old, tick["drive_q24"], tick["prediction_q24"]):
            reply = kernel.call(packet(previous, drive, prediction, tau, dt, clock != 0))
            new.append(int.from_bytes(reply[64:80], "little", signed=True))
            activation.append(int.from_bytes(reply[80:88], "little", signed=True))
            error += struct.unpack_from("<Q", reply, 88)[0]
        old, clock = new, tick["monotonic_micros"]
        states.append(new)
        outputs.append(activation)
        errors.append(error // width)
    calls = kernel.calls - before[0]
    return {"tau": tau, "trace_q61": states, "activation_q24": outputs,
            "prediction_error_q24": errors, "complete_prefix_from_sequence_one": True,
            "cost": {"scalar_native_calls": calls, "source_bytes_passed": calls * 64,
                     "reply_bytes_written": calls * 112,
                     "division_rounds": kernel.division_rounds - before[3],
                     "ffi_call_wall_ns": kernel.elapsed_ns - before[1],
                     "ffi_call_process_cpu_ns": kernel.cpu_ns - before[2],
                     "replay_host_wall_ns": time.perf_counter_ns() - start,
                     "original_owner_charged_ndu": None, "original_cell_cost_receipt": None}}
