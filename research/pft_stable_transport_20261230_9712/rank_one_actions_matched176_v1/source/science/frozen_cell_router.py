"""Fixed disjoint geometry with explicit parent-reference and frozen-new-patch roles."""
import hashlib
import struct
import time

BODY_SHA = "031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d"
PATCH_SHA = "65e92cc316ce7fc280913d4c924b98d0ccf939f6f017b5f7185d8d4a6640f10d"
PARENT_ROWS_SHA = "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"
RADII = (748308861141, 886419935919, 325714761185, 828238748242,
         546405637321, 530532589187, 754577015430, 886419935919,
         530532589187, 748308861141, 546405637321, 325714761185)
ROWS = (0, 2502, 4797)
DEN = 1 << 133
BOUND = 1 << 24


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class FrozenCellRouter:
    def __init__(self, body, setup, max_queries=88):
        require(type(setup) is dict and setup == {}, "EMPTY_SETUP_TRACE")
        self.setup = setup
        setup.update(anchor_words_inspected=0, anchor_quantizations_returned=0,
                     centers_completed=0, radii_read=0, patch_words_finite_checked=0,
                     weight_constructions=0, weight_roundings=0)
        require(type(body) is bytes and len(body) == 6528 and digest(body) == BODY_SHA,
                "FROZEN_FACTOR_BODY")
        require(type(max_queries) is int and 1 <= max_queries <= 88, "QUERY_BUDGET")
        centers, radii = [], []
        for cell in range(12):
            # Interleaved: 512 raw F32 bytes, 24 unused F64 coefficient
            # bytes, then one u64 radius. No codec/RNE weight build.
            offset = cell * 544
            center = []
            for word in struct.unpack("<128I", body[offset:offset+512]):
                setup["anchor_words_inspected"] += 1
                center.append(self.quantize(word))
                setup["anchor_quantizations_returned"] += 1
            centers.append(tuple(center))
            setup["centers_completed"] += 1
            radii.append(struct.unpack("<Q", body[offset+536:offset+544])[0])
            setup["radii_read"] += 1
        self.centers, self.radii = tuple(centers), tuple(radii)
        require(all(-BOUND <= a <= BOUND for c in self.centers for a in c), "CENTERS")
        require(len(set(self.centers)) == 12 and self.radii == RADII and
                all(0 < r <= (1 << 55) for r in self.radii), "FROZEN_DISJOINT_GEOMETRY")
        self.max_queries, self.records = max_queries, []

    @staticmethod
    def quantize(word):
        magnitude, sign = word & 0x7fffffff, word >> 31
        require(magnitude <= 0x43800000, "Q16_DOMAIN")
        exponent, fraction = magnitude >> 23, magnitude & 0x7fffff
        units = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent-1)
        q, remainder = divmod(units, DEN)
        twice = remainder + remainder
        q += int(twice > DEN or (twice == DEN and (q & 1)))
        return -q if sign else q

    def query(self, raw):
        require(type(raw) is bytes and len(raw) == 512, "HIDDEN_F32_LE")
        require(len(self.records) < self.max_queries, "QUERY_CAP")
        rec = dict(query=len(self.records)+1, hidden_sha256=digest(raw),
                   route=None, cell_index=None, valid_domain=False, reason=None, returned=False,
                   quantized=[], distances=[], hits=[], words_inspected=0,
                   distance_coordinates=0)
        self.records.append(rec)
        for index, word in enumerate(struct.unpack("<128I", raw)):
            rec["words_inspected"] += 1
            if word & 0x7fffffff > 0x43800000:
                rec.update(route=0, reason="invalid_domain_parent", returned=True,
                           first_invalid_coordinate=index, raw_hex=format(word, "08x"))
                return rec
            q = self.quantize(word)
            require(-BOUND <= q <= BOUND, "Q16_BOUND")
            rec["quantized"].append(q)
        rec["valid_domain"] = True
        for index, center in enumerate(self.centers):
            distance = 0
            for q, a in zip(rec["quantized"], center):
                difference = q-a
                distance += difference*difference
                rec["distance_coordinates"] += 1
            require(0 <= distance <= 1 << 57, "DISTANCE_BOUND")
            rec["distances"].append(distance)
            if distance <= self.radii[index]:
                rec["hits"].append(index)
        require(len(rec["hits"]) <= 1, "FROZEN_CELL_OVERLAP")
        cell = rec["hits"][0] if rec["hits"] else None
        rec.update(route=0 if cell is None else cell+1, cell_index=cell,
                   reason="frozen_disjoint_cell_query", returned=True)
        return rec


class ExclusiveCPUHeadGate:
    """Caller must exclusively own whole synchronous model calls and restore full head.

    This is not a concurrency lock. No prompt label, target or golden logits
    enter this class. Every valid call records all 12 distances.
    """
    def __init__(self, head, torch, np, body, patches, setup, patch_pin):
        require(tuple(head.weight.shape) == (50304, 128) and head.bias is None, "HEAD_SHAPE")
        require(head.weight.device.type == "cpu" and head.weight.dtype == torch.float32,
                "HEAD_CPU_F32")
        require(not head.training and not head.weight.requires_grad, "INFERENCE_HEAD")
        self.head, self.torch, self.np = head, torch, np
        self.router = FrozenCellRouter(body, setup)
        require(type(patches) is bytes and len(patches) == 18432 and
                type(patch_pin) is dict and patch_pin == {"bytes": 18432, "sha256": digest(patches)},
                "FROZEN_NEW_TWELVE_ABSOLUTE_PATCHES")
        self.patch_pin = dict(patch_pin)
        patch_array = np.frombuffer(patches, dtype="<f4").reshape(12,3,128).copy()
        require(np.isfinite(patch_array).all(), "FINITE_ABSOLUTE_PATCHES")
        setup["patch_words_finite_checked"] = 4608
        self.index = torch.tensor(ROWS, dtype=torch.long, device="cpu")
        parent = head.weight.detach().index_select(0, self.index).contiguous().clone()
        self.rows = (parent,) + tuple(torch.from_numpy(patch_array[i]) for i in range(12))
        self.raw_rows = tuple(t.detach().contiguous().numpy().tobytes(order="C") for t in self.rows)
        require(digest(self.raw_rows[0]) == PARENT_ROWS_SHA and
                b"".join(self.raw_rows[1:]) == patches, "NATIVE_PARENT_AND_PATCH_IDENTITIES")
        self.current_route, self.records, self.handle = 0, [], None
        self.installed = self.removed = False
        self.armed_role = None

    def arm(self, role):
        require(self.installed and not self.removed and self.armed_role is None and
                role in ("parent", "candidate"), "ONE_EXPLICIT_REFERENCE_OR_FIELD_ROLE")
        self.armed_role = role

    def _hook(self, module, args):
        start = time.monotonic_ns()
        role, self.armed_role = self.armed_role, None
        require(role in ("parent", "candidate") and len(self.records) < 164, "ARMED_NATIVE_HOOK_CAP")
        rec = dict(hook=len(self.records)+1, role=role, returned=False, copy_attempted=False,
                   copy_returned=False, router_wall_ns=None, copy_wall_ns=None)
        self.records.append(rec)
        try:
            require(module is self.head and len(args) == 1, "HOOK_TARGET")
            h = args[0]
            require(h.ndim == 3 and h.shape[0] == 1 and 1 <= h.shape[1] <= 64 and
                    h.shape[2] == 128 and h.dtype == self.torch.float32 and
                    h.device.type == "cpu", "HEAD_INPUT")
            rec.update(input_shape=list(h.shape), input_stride=list(h.stride()))
            raw = h[0,-1].detach().contiguous().numpy().tobytes(order="C")
            tick = time.monotonic_ns()
            query = (self.router.query(raw) if role == "candidate" else
                     {"query": None, "route": 0, "cell_index": None,
                      "hidden_sha256": digest(raw)})
            rec["router_wall_ns"] = time.monotonic_ns()-tick
            rec.update(query=query["query"], route=query["route"], cell_index=query["cell_index"],
                       selected_rows_sha256=digest(self.raw_rows[query["route"]]),
                       hidden_sha256=query["hidden_sha256"])
            previous = self.head.weight.detach().index_select(0,self.index).contiguous().numpy().tobytes(order="C")
            require(previous == self.raw_rows[self.current_route], "PREVIOUS_ROWS")
            tick = time.monotonic_ns()
            rec["copy_attempted"] = True
            with self.torch.no_grad():
                self.head.weight.index_copy_(0, self.index, self.rows[query["route"]])
            rec["copy_returned"] = True
            rec["copy_wall_ns"] = time.monotonic_ns()-tick
            current = self.head.weight.detach().index_select(0,self.index).contiguous().numpy().tobytes(order="C")
            require(current == self.raw_rows[query["route"]], "COPIED_ROWS")
            self.current_route = query["route"]
            rec.update(returned=True, logical_rows_written_bytes=1536)
            return None
        finally:
            rec["hook_wall_ns"] = time.monotonic_ns()-start

    def install(self):
        require(not self.installed and not self.removed, "ONE_INSTALL")
        self.handle = self.head.register_forward_pre_hook(self._hook)
        self.installed = True

    def remove(self):
        require(self.installed and not self.removed and self.handle is not None, "OWNED_REMOVE")
        self.armed_role = None
        self.handle.remove()
        self.removed = True
