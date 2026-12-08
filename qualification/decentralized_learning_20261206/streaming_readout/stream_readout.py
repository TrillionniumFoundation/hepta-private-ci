"""Fixed T readout with causal message updates; no fitting or simulator import.

This is an explicitly different floating-point reduction profile. It preserves
the original FP32 coordinate normalization, not the original FP32 dot order.
"""

import hashlib
import re

import numpy as np


def array(value, dtype, shape, label):
    if not isinstance(value, np.ndarray) or value.dtype != dtype or value.shape != shape:
        raise ValueError("wrong array contract: " + label)
    if not np.all(np.isfinite(value)):
        raise ValueError("nonfinite array: " + label)


def readonly(value):
    result = value.copy()
    result.flags.writeable = False
    return result


def table_digest(tables):
    result = hashlib.sha256(b"hepta.streaming-T.fp32-normalize.fp64-sum.v1\0")
    for name, value in sorted(tables.items()):
        result.update(name.encode() + b"\0" + value.dtype.str.encode() + b"\0")
        result.update(str(value.shape).encode() + b"\0" + value.tobytes())
    return result.hexdigest()


class CompiledReadout:
    """Immutable per-generation tables; initialization cost is reported."""

    def __init__(self, center, scale, weights, projection, phase, generation):
        if not isinstance(generation, str) or not re.fullmatch("[0-9a-f]{64}", generation):
            raise ValueError("generation must bind the sealed head artifact")
        if not isinstance(phase, np.ndarray) or phase.ndim != 1 or len(phase) not in (0, 64):
            raise ValueError("only affine and the frozen RFF64 profile are supported")
        width = len(phase)
        for value, dtype, shape, label in (
            (center, np.float32, (2, 320), "center"),
            (scale, np.float32, (2, 320), "scale"),
            (weights, np.float32, (2, 321 + width), "weights"),
            (projection, np.float64, (320, width), "projection"),
            (phase, np.float64, (width,), "phase"),
        ):
            array(value, dtype, shape, label)
        if np.any(scale < np.float32(1e-6)):
            raise ValueError("normalization scale is below the frozen floor")
        self.generation = generation
        self.profile = table_digest(dict(center=center, scale=scale, weights=weights,
                                         projection=projection, phase=phase))
        self.center, self.scale = readonly(center), readonly(scale)
        self.projection = readonly(projection)
        self.affine_weights = readonly(weights[:, :320].astype(np.float64))
        self.rff_weights = readonly(weights[:, 320:320 + width])
        self.rff_width = width
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            # Keep the two original FP32 operations before widening.
            zero32 = (np.zeros((2, 320), dtype=np.float32) - center) / scale
            self.zero64 = readonly(zero32.astype(np.float64))
            self.affine_initial = readonly(
                np.sum(self.zero64 * self.affine_weights, axis=1) + weights[:, -1].astype(np.float64))
            self.phase_initial = readonly(self.zero64 @ projection + phase)
        if not all(np.all(np.isfinite(x)) for x in (self.affine_initial, self.phase_initial)):
            raise ArithmeticError("nonfinite compiled constants")

    def table_bytes(self):
        return {name: value.nbytes for name, value in vars(self).items() if isinstance(value, np.ndarray)}

    def initialization_terms(self):
        return dict(fp32_normalized_coordinates=640, affine_product_terms=640,
                    phase_product_terms=640 * self.rff_width,
                    note="Scalar term counts only; table checks, copying, hashing, reductions and allocation are also included in measured compilation time.")

    def start(self, size, epoch):
        return StreamState(self, size, epoch)


class StreamState:
    """One bounded batch of independent episodes, no 320-coordinate state."""

    def __init__(self, model, size, epoch):
        if not isinstance(size, int) or isinstance(size, bool) or size < 1:
            raise ValueError("positive batch size required")
        if not isinstance(epoch, int) or isinstance(epoch, bool) or not 0 <= epoch < 2**64:
            raise ValueError("explicit u64 episode epoch required")
        self.model, self.size, self.epoch = model, size, epoch
        self.tick, self.closed, self.failed = 0, False, False
        self.query = np.zeros(size, dtype=np.int8)
        self.affine = np.broadcast_to(model.affine_initial, (size, 2)).copy()
        self.phase = np.broadcast_to(model.phase_initial, (size, 2, model.rff_width)).copy()
        self.received_packets, self.branch_packet_updates = 0, 0

    def step(self, tick, generation, profile, epoch, query, payload, received):
        # Validate the whole event before any state mutation. Invalid admission
        # does not advance the tick; a numerical failure fences this state.
        if self.closed or self.failed:
            raise ValueError("episode is closed or numerically fenced")
        if (not isinstance(tick, int) or isinstance(tick, bool) or tick != self.tick or tick >= 40
                or not isinstance(epoch, int) or isinstance(epoch, bool) or not 0 <= epoch < 2**64
                or generation != self.model.generation or profile != self.model.profile or epoch != self.epoch):
            raise ValueError("wrong tick, generation, profile or epoch")
        array(query, np.float32, (self.size,), "local query")
        array(payload, np.float32, (self.size, 2, 3), "payload")
        array(received, np.bool_, (self.size, 2), "receipt")
        if np.any(payload[~received].view(np.uint32) != 0):
            raise ValueError("unreceived payload must be positive zero")
        if tick < 30:
            if np.any(query != 0):
                raise ValueError("query arrived before its declared time")
        elif not np.all((query == -1) | (query == 1)) or (tick > 30 and np.any(query != self.query)):
            raise ValueError("query absent or changed after its declared time")
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                if tick == 30:
                    self.query[:] = query
                for port in (0, 1):
                    coordinates = np.array([6 * tick + 3 * port + c for c in range(3)]
                                           + [240 + 2 * tick + port])
                    for group, sign in enumerate((-1, 1)):
                        take = received[:, port] if tick < 30 else received[:, port] & (self.query == sign)
                        indices = np.flatnonzero(take)
                        if not len(indices):
                            continue
                        values = np.ones((len(indices), 4), dtype=np.float32)
                        values[:, :3] = payload[indices, port]
                        normalized = (values - self.model.center[group, coordinates]) / self.model.scale[group, coordinates]
                        delta = normalized.astype(np.float64) - self.model.zero64[group, coordinates]
                        self.affine[indices, group] += delta @ self.model.affine_weights[group, coordinates]
                        if self.model.rff_width:
                            self.phase[indices, group] += delta @ self.model.projection[coordinates]
                        self.branch_packet_updates += len(indices)
                if not np.all(np.isfinite(self.affine)) or not np.all(np.isfinite(self.phase)):
                    raise ArithmeticError("nonfinite streaming accumulators")
                self.received_packets += int(received.sum())
                self.tick += 1
        except BaseException:
            self.failed = True
            raise

    def finish(self):
        if self.closed or self.failed or self.tick != 40:
            raise ValueError("episode cannot finish before its exact cutoff")
        self.closed = True
        rows, groups = np.arange(self.size), (self.query == 1).astype(np.intp)
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                output = self.affine[rows, groups].copy()
                if self.model.rff_width:
                    feature32 = (np.sqrt(2. / 64) * np.cos(self.phase[rows, groups])).astype(np.float32)
                    output += np.sum(feature32.astype(np.float64) * self.model.rff_weights[groups].astype(np.float64), axis=1)
                result = output.astype(np.float32)
                if not np.all(np.isfinite(result)):
                    raise ArithmeticError("nonfinite stream output")
                return result
        except BaseException:
            self.failed = True
            raise

    def costs(self):
        updates = self.branch_packet_updates
        return dict(received_packets=self.received_packets, branch_packet_updates=updates,
                    normalized_coordinates=4 * updates, affine_product_terms=4 * updates,
                    phase_product_terms=4 * self.model.rff_width * updates,
                    final_cos_calls=self.size * self.model.rff_width,
                    final_rff_product_terms=self.size * self.model.rff_width,
                    dynamic_numeric_bytes=self.affine.nbytes + self.phase.nbytes,
                    query_state_bytes=self.query.nbytes,
                    note="Numeric arrays only; excludes Python/allocator overhead, temporary arrays, incoming message buffers and wire framing.")


def stream_record(record, model, epoch=1):
    if set(record) != {"payload32", "received", "local_query32"}:
        raise ValueError("record has undeclared fields")
    n = len(record["payload32"])
    if (record["payload32"].shape != (n, 40, 2, 3)
            or record["received"].shape != (n, 40, 2)
            or record["local_query32"].shape != (n, 40)):
        raise ValueError("wrong input horizon or axes")
    state = model.start(n, epoch)
    for tick in range(40):
        state.step(tick, model.generation, model.profile, epoch,
                   record["local_query32"][:, tick], record["payload32"][:, tick], record["received"][:, tick])
    return state.finish(), state.costs()


def dense_record(record, center, scale, weights, projection, phase, receiver, helper):
    """Use frozen original receiver and independently audited dense arithmetic."""
    value = receiver.transcript_features(record)
    query = record["local_query32"][:, -1]
    design = helper.make_design(value, query, center, scale, projection, phase)
    result = np.empty(len(value), dtype=np.float32)
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        result[take] = design[take] @ weights[group]
    if not np.all(np.isfinite(result)):
        raise ArithmeticError("nonfinite dense output")
    return result
