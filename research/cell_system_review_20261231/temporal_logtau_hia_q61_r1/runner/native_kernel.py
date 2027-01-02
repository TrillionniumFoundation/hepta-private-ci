"""Guarded calls to the Q61 cascaded log-tau image and an independent integer oracle."""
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


def packet(old, response, drive, prediction, tau, dt, previous):
    return struct.pack("<10Q", 4, int(previous), tau, dt, old & U64,
                       (old >> 64) & U64, drive & U64, prediction & U64,
                       response & U64, (response >> 64) & U64)


def expected(raw):
    version, previous, tau, dt, low, high, drive, prediction, gl, gh = struct.unpack("<10Q", raw)
    old = int.from_bytes(struct.pack("<2Q", low, high), "little", signed=True)
    response = int.from_bytes(struct.pack("<2Q", gl, gh), "little", signed=True)
    drive = drive if drive < (1 << 63) else drive - (1 << 64)
    prediction = prediction if prediction < (1 << 63) else prediction - (1 << 64)
    # Direct unbounded weighted numerators are independent of the machine's
    # signed-difference product, limb division and whole-value correction.
    state = drive * F if not previous else truncate(tau * old + dt * drive * F, tau + dt)
    cascaded = state if not previous else truncate(tau * (old + response) + dt * state, tau + dt)
    response = cascaded - state
    activation, readout = truncate(state, F), truncate(response, F)
    return raw + state.to_bytes(16, "little", signed=True) + response.to_bytes(16, "little", signed=True) + struct.pack(
        "<5Q", activation & U64, readout & U64, abs(activation - prediction), int(activation > 0),
        204 if previous else 0)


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

    def call(self, raw, capacity=175, wanted=152):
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
        if wanted == 152:
            require(output[:152] == expected(raw), "Native transition differs from direct integer oracle")
            require(output[152:] == initial[152:], "Unused output suffix changed")
            self.checks["complete_native_reply_matches_integer_oracle"] += 1
            self.division_rounds += struct.unpack_from("<Q", output, 144)[0]
        else:
            require(output == initial, "Rejected request changed output")
            self.checks["transactional_native_rejection"] += 1
        return output[:152]

