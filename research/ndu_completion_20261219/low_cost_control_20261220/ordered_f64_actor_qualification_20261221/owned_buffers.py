"""Live anonymous allocations, page protections and complete accessible canaries."""
import ctypes as C
import mmap

from retained_gate import require

PAGE = mmap.PAGESIZE
READ, WRITE = mmap.PROT_READ, mmap.PROT_WRITE


class Allocation:
    def __init__(self, name, data_bytes):
        self.name, self.closed = name, False
        self.pages = (data_bytes + PAGE - 1) // PAGE
        require(self.pages >= 1, "At least one owned accessible page")
        self.size = self.pages * PAGE
        self.libc = C.CDLL(None, use_errno=True)
        self.libc.mprotect.argtypes = (C.c_void_p, C.c_size_t, C.c_int)
        self.libc.mprotect.restype = C.c_int
        self.mapping = mmap.mmap(-1, self.size + 2 * PAGE,
            flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS, prot=READ | WRITE)
        try:
            anchor = C.c_ubyte.from_buffer(self.mapping)
            self.base = C.addressof(anchor)
            del anchor
            self.data = self.base + PAGE
            self._protect(self.base, PAGE, 0)
            self._protect(self.data + self.size, PAGE, 0)
            C.memset(self.data, 165, self.size)
            self.permissions = [READ | WRITE] * self.pages
        except BaseException:
            self.mapping.close()
            self.closed = True
            raise

    def _protect(self, address, length, permission):
        if self.libc.mprotect(address, length, permission) != 0:
            raise OSError(C.get_errno(), "mprotect on this worker's own mmap")

    def protect(self, first_page, count, permission):
        require(not self.closed and 0 <= first_page and first_page + count <= self.pages
                and count > 0 and permission in (READ, READ | WRITE), "Owned data-page permission")
        self._protect(self.data + first_page * PAGE, count * PAGE, permission)
        self.permissions[first_page:first_page + count] = [permission] * count

    def write(self, offset, raw):
        require(not self.closed and type(raw) is bytes and 0 <= offset
                and offset + len(raw) <= self.size, "Initialization remains in owned data pages")
        C.memmove(self.data + offset, raw, len(raw))

    def snapshot(self):
        require(not self.closed and all(p & READ for p in self.permissions), "Only readable owned pages")
        return C.string_at(self.data, self.size)

    def close(self):
        if not self.closed:
            self.mapping.close()
            self.closed = True


class OwnedBuffers:
    def __init__(self, case):
        self.allocations, self.roles, self.closed = [], {}, False
        self.lengths = tuple(case.get("lengths", (768, 2328, 32)))
        require(len(self.lengths) == 3 and all(type(n) is int and 0 <= n <= 4097 for n in self.lengths),
                "All declared ranges are small and explicitly covered by owned mappings")
        self.layout, self.null = case.get("layout", "separate"), case.get("null")
        require(self.null in (None, "x", "parameters", "out"), "Only declared null-pointer fixtures")
        x, parameters = case["x"], case["parameters"]
        require(type(x) is bytes and len(x) == 768 and type(parameters) is bytes
                and len(parameters) == 2328, "Full original raw input and parameter payloads")
        try:
            self._layout(x, parameters)
            for name, n in zip(("x", "parameters", "out"), self.lengths):
                allocation, offset = self.roles[name]
                require(0 <= offset and offset + max(n, {"x": 768, "parameters": 2328, "out": 32}[name])
                        <= allocation.size, "Every nominal and declared span is live")
            for allocation in self.allocations:
                require(all(p & READ for p in allocation.permissions), "Accessible pages remain readable")
            self.before = self.snapshot()
        except BaseException:
            self.close()
            raise

    def _new(self, name, size):
        allocation = Allocation(name, size)
        self.allocations.append(allocation)
        return allocation

    def _separate(self, name, raw, n, offset):
        allocation = self._new(name, offset + max(len(raw), n))
        allocation.write(offset, raw)
        self.roles[name] = allocation, offset
        return allocation

    def _layout(self, x, parameters):
        layout = self.layout
        nx, np, no = self.lengths
        require(layout in ("separate", "unaligned", "out_overlaps_x", "out_overlaps_parameters",
                          "readonly_overlap", "out_adjacent_after_x", "out_adjacent_before_x"),
                "Only the finite declared layout menu")
        if layout in ("out_adjacent_after_x", "out_adjacent_before_x"):
            require(self.lengths == (768, 2328, 32), "Boundary fixtures use nominal extents")
            joint = self._new("x_out", 2 * PAGE)
            if layout == "out_adjacent_after_x":
                xoff, ooff, read_page = PAGE - 768, PAGE, 0
            else:
                xoff, ooff, read_page = PAGE, PAGE - 32, 1
            joint.write(xoff, x)
            self.roles.update(x=(joint, xoff), out=(joint, ooff))
            joint.protect(read_page, 1, READ)
            p = self._separate("parameters", parameters, np, 64)
            p.protect(0, p.pages, READ)
            return
        if layout == "readonly_overlap":
            require(self.lengths == (768, 2328, 32) and parameters[:768] == x,
                    "One shared readonly allocation has consistent overlapping payloads")
            shared = self._separate("parameters", parameters, np, 64)
            self.roles["x"] = shared, 64
            shared.protect(0, shared.pages, READ)
            self._separate("out", bytes([165]) * 32, no, 64)
            return
        offset = 65 if layout == "unaligned" else 64
        a = self._separate("x", x, nx, offset)
        p = self._separate("parameters", parameters, np, offset)
        a.protect(0, a.pages, READ)
        p.protect(0, p.pages, READ)
        if layout == "out_overlaps_x":
            self.roles["out"] = a, offset + 32
        elif layout == "out_overlaps_parameters":
            self.roles["out"] = p, offset + 32
        else:
            self._separate("out", bytes([165]) * 32, no, offset)

    def arguments(self):
        require(not self.closed, "Live mappings throughout the native call")
        result = []
        for name, n in zip(("x", "parameters", "out"), self.lengths):
            allocation, offset = self.roles[name]
            address = 0 if name == self.null else allocation.data + offset
            require(0 <= address < 1 << 64 and address + n < 1 << 64, "Owned nonoverflowing address arithmetic")
            result.extend((address, n))
        return result

    def abi_status(self):
        """Independent range checks; no Core execution on an ABI refusal."""
        args = self.arguments()
        if any(n > 4096 for n in args[1::2]):
            return 1 << 32
        if any(address == 0 and n for address, n in zip(args[::2], args[1::2])):
            return 2 << 32
        op, on = args[4:6]
        for ip, size in ((args[0], args[1]), (args[2], args[3])):
            if on and size and op < ip + size and ip < op + on:
                return 4 << 32
        return 0

    def snapshot(self):
        return {a.name: a.snapshot() for a in self.allocations}

    def check(self, returned, expected_output):
        after, expected = self.snapshot(), dict(self.before)
        if returned == 0:
            require(type(expected_output) is bytes and len(expected_output) == 32, "Successful exact output")
            allocation, offset = self.roles["out"]
            require(all(p & WRITE for p in allocation.permissions[offset // PAGE:(offset + 31) // PAGE + 1]),
                    "Successful output lives in writable owned pages")
            expected[allocation.name] = (expected[allocation.name][:offset] + expected_output
                                         + expected[allocation.name][offset + 32:])
        else:
            require(expected_output is None, "Rejected call has no committed output")
        require(after == expected, "All input/parameter/canary bytes and output-write boundary")
        return after

    def description(self):
        return dict(page_bytes=PAGE, layout=self.layout, null_role=self.null, lengths=list(self.lengths),
            allocations=[dict(name=a.name, accessible_bytes=a.size, page_permissions=a.permissions,
                              guard_pages=2) for a in self.allocations],
            roles={name: dict(allocation=a.name, offset=off) for name, (a, off) in self.roles.items()},
            pointers=self.arguments()[::2])

    def close(self):
        errors = []
        for allocation in reversed(self.allocations):
            try:
                allocation.close()
            except BaseException as error:
                errors.append(repr(error))
        self.closed = all(a.closed for a in self.allocations)
        if errors:
            raise RuntimeError("Owned mmap cleanup failed: " + "; ".join(errors))

