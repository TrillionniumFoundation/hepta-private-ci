"""Frozen gate V1. No model loading, tokenization, solving or implicit execution."""
import hashlib
import struct
import time

BODY_SHA = "61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744"
PATCH_SHA = "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"
ROWS = (0, 2502, 4797)
DEN = 1 << 133
BOUND = 1 << 24


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class FrozenCellRouter:
    def __init__(self, body, max_queries=88):
        require(type(body) is bytes and len(body) == 7776 and digest(body) == BODY_SHA,
                "FROZEN_BODY")
        require(type(max_queries) is int and 1 <= max_queries <= 88, "QUERY_BUDGET")
        flat = struct.unpack("<1536i", body[:6144])
        self.centers = tuple(tuple(flat[i*128:(i+1)*128]) for i in range(12))
        self.radii = struct.unpack("<12Q", body[6144:6240])
        self.patch = body[6240:]
        require(len(self.patch) == 1536 and digest(self.patch) == PATCH_SHA, "PATCH")
        require(all(-BOUND <= a <= BOUND for c in self.centers for a in c), "CENTERS")
        require(all(r <= (1 << 55) for r in self.radii), "RADII")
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
                   route=None, valid_domain=False, reason=None, returned=False,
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
        rec.update(route=int(bool(rec["hits"])), reason="frozen_ball_query", returned=True)
        return rec


class ExclusiveCPUHeadGate:
    """Caller must exclusively own whole synchronous model calls and restore full head.

    This is not a concurrency lock. No prompt label, target or golden logits
    enter this class. Every valid call records all 12 distances.
    """
    def __init__(self, head, torch, np, body):
        require(tuple(head.weight.shape) == (50304, 128) and head.bias is None, "HEAD_SHAPE")
        require(head.weight.device.type == "cpu" and head.weight.dtype == torch.float32,
                "HEAD_CPU_F32")
        require(not head.training and not head.weight.requires_grad, "INFERENCE_HEAD")
        self.head, self.torch, self.np = head, torch, np
        self.router = FrozenCellRouter(body)
        self.index = torch.tensor(ROWS, dtype=torch.long, device="cpu")
        parent = head.weight.detach().index_select(0, self.index).contiguous().clone()
        candidate = torch.from_numpy(np.frombuffer(self.router.patch, dtype="<f4").reshape(3,128).copy())
        self.rows = (parent, candidate)
        self.raw_rows = tuple(t.detach().contiguous().numpy().tobytes(order="C") for t in self.rows)
        require(digest(self.raw_rows[1]) == PATCH_SHA, "NATIVE_PATCH_IDENTITY")
        self.current_route, self.records, self.handle = 0, [], None
        self.installed = self.removed = False

    def _hook(self, module, args):
        start = time.monotonic_ns()
        rec = dict(hook=len(self.records)+1, returned=False, copy_attempted=False,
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
            query = self.router.query(raw)
            rec["router_wall_ns"] = time.monotonic_ns()-tick
            rec.update(query=query["query"], route=query["route"], hidden_sha256=query["hidden_sha256"])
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
        self.handle.remove()
        self.removed = True
