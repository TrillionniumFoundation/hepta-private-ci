"""Fresh, fully owned buffers; callers supply cases, never native addresses."""
import ctypes as C
from time import perf_counter_ns

from common import require


class OwnedBuffers:
    def __init__(self, case):
        self.source_length, self.output_length = case.get("source_len", 8), case.get("output_len", 8)
        require(all(type(n) is int and 0 <= n <= 9 for n in (self.source_length, self.output_length)),
                "Only declared extents through nine bytes are allowed")
        self.source_null, self.output_null = case.get("source_null", False), case.get("output_null", False)
        require(type(self.source_null) is bool and type(self.output_null) is bool, "Null flags must be booleans")
        self.layout = case.get("layout", "separate")
        positions = {"separate": (0, 16, 1, 16), "adjacent_forward": (0, 16, 0, 24),
                     "adjacent_reverse": (0, 24, 0, 16), "same": (0, 16, 0, 16),
                     "overlap_forward": (0, 16, 0, 17), "overlap_reverse": (0, 17, 0, 16)}
        require(self.layout in positions, "Unknown owned-buffer layout")
        self.source_index, self.source_offset, self.output_index, self.output_offset = positions[self.layout]
        self.allocations = [(C.c_ubyte * 64)(*([165] * 64)) for _ in range(2 if self.layout == "separate" else 1)]
        require(type(case["bits"]) is int and 0 <= case["bits"] < (1 << 64), "Exact u64 raw input required")
        self.allocations[self.source_index][self.source_offset:self.source_offset + 8] = case["bits"].to_bytes(8, "little")
        self.before = [bytes(allocation) for allocation in self.allocations]
        self.source_pointer = None if self.source_null else C.cast(C.byref(
            self.allocations[self.source_index], self.source_offset), C.c_void_p)
        self.output_pointer = None if self.output_null else C.cast(C.byref(
            self.allocations[self.output_index], self.output_offset), C.c_void_p)

    def description(self):
        return dict(layout=self.layout, source_length=self.source_length, output_length=self.output_length,
            source_null=self.source_null, output_null=self.output_null, source_index=self.source_index,
            source_offset=self.source_offset, output_index=self.output_index, output_offset=self.output_offset,
            before_hex=[value.hex() for value in self.before])

    def call(self, function):
        started = perf_counter_ns()
        returned = int(function(self.source_pointer, self.source_length, self.output_pointer, self.output_length))
        elapsed = perf_counter_ns() - started
        after = [bytes(allocation) for allocation in self.allocations]
        return dict(returned_u64=returned, abi_status=returned >> 32, core_status=returned & 0xffffffff,
            after_hex=[value.hex() for value in after],
            output_hex=after[self.output_index][self.output_offset:self.output_offset + 8].hex(),
            native_call_ns=elapsed, clock_scope="ctypes_call_and_return_conversion")

    def verify(self, observation, expected_status, expected_output):
        require(observation["returned_u64"] == expected_status, "Unexpected full ABI/Core status")
        expected = list(self.before)
        if expected_status == 0:
            require(type(expected_output) is bytes and len(expected_output) == 8, "Successful reference requires eight bytes")
            original = expected[self.output_index]
            expected[self.output_index] = (original[:self.output_offset] + expected_output
                                           + original[self.output_offset + 8:])
        else:
            require(expected_output is None, "Rejected call has no output value")
        require(observation["after_hex"] == [value.hex() for value in expected],
                "Owned bytes changed outside successful output, or any bytes changed on rejection")
