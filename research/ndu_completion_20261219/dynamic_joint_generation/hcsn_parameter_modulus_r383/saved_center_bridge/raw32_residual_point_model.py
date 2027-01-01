"""SOURCE_ONLY original raw32 real-source point enclosures at saved words.

No Torch, PT, provider, H or risk import. This is NEW mathematical evaluation
of source equations. It must never be reported as an old observed FP forward.
"""
from fractions import Fraction as Q
import hashlib
import json
import math
import struct
import hcsn_parameter_modulus as original
from hcsn_influence_bounds import EPSILON, NEAR_THRESHOLD
from hcsn_trunk_tube import DT_MIN, DT_SPAN
from raw32_residual_intervals import Grid, need

ONE = Q(1)
COEFFICIENT_ROUNDING_RADIUS = Q(1, 1 << 53)
CALL_EXACT_PRECURSORS = (Q(469, 2474), Q(2944, 11133), Q(640, 3711))
CHANNEL_BIAS_PRECURSOR = Q(33, 40)
SERIES_SIXTH = Q(6004799503160661, 1 << 55)


def active(name):
    return any(token in name for token in (
        ".stem.blocks.0.drive.", ".stem.blocks.0.time.", ".stem.blocks.0.gate.",
        ".stem.blocks.0.out.", ".stem.blocks.1.drive.", ".stem.blocks.1.time.",
        ".decoder.0.", ".decoder.2."))


class OriginalPointModel:
    def __init__(self, binding_raw, words, journal, *, residual_scale_band=(Q(0), Q(1))):
        need(type(journal) is dict and not journal, "fresh point-source journal")
        journal.update(status="STARTED", parameters=[], words_decoded=0,
                       complete_tensor_identities=0, point_nodes=[], first_error=None,
                       mathematical_source_evaluations_started=0,
                       mathematical_source_evaluations_returned=0,
                       Torch_model_forward_calls=0, original_science_replayed=False)
        self.journal, self.values = journal, {}
        self.shapes = original._shapes()
        try:
            need(type(binding_raw) is bytes and len(binding_raw) == original.BINDING_BYTES and
                 hashlib.sha256(binding_raw).hexdigest() == original.BINDING_SHA256,
                 "complete original public48 binding")
            binding = json.loads(binding_raw)
            registry = binding["tensor_identities"]
            need(type(words) is dict and set(words) == set(registry) == set(self.shapes),
                 "all48 original word inputs")
            total = 0
            for name in sorted(self.shapes):
                shape, raw, identity = self.shapes[name], words[name], registry[name]
                row = dict(name=name, status="STARTED", decoded=0, active=active(name))
                journal["parameters"].append(row)
                need(type(raw) is bytes and len(raw) == 8*math.prod(shape) and
                     identity["shape"] == shape and identity["dtype"] == "torch.float64" and
                     identity["device"] == "cpu" and
                     hashlib.sha256(raw).hexdigest() == identity["sha256"],
                     "original parameter bytes/shape/dtype identity")
                total += len(raw)
                if active(name):
                    values = []
                    self.values[name] = values
                    for word, in struct.iter_unpack("<d", raw):
                        need(math.isfinite(word), "finite original center word")
                        values.append(Q.from_float(word))
                        row["decoded"] += 1
                        journal["words_decoded"] += 1
                    self.values[name] = tuple(values)
                row.update(status="COMPLETE", bytes=len(raw), sha256=identity["sha256"])
                journal["complete_tensor_identities"] += 1
            need(total == original.FULL_WORD_BYTES and len(self.values) == 32,
                 "complete48 bytes and32 terminal-affecting tensors")
            need(type(residual_scale_band) is tuple and len(residual_scale_band) == 2 and
                 all(type(x) is Q for x in residual_scale_band) and
                 0 <= residual_scale_band[0] <= residual_scale_band[1] <= 1,
                 "explicit source-scale enclosing interval within[0,1]")
            self.scale_band = residual_scale_band
            journal.update(status="READY", generation=binding["generation"],
                residual_scale_interval=residual_scale_band,
                residual_scale_scope=("COARSE_SOURCE_RANGE" if residual_scale_band == (Q(0), Q(1))
                                      else "EXTERNAL_QUALIFIED_SOURCE_COEFFICIENT_PREMISE"),
                source_scale_exact_word_not_inferred=True,
                private_tensor_values_must_remain_private=True)
        except BaseException as error:
            journal.update(status="FAILED_OR_REFUSED", first_error=dict(
                type=type(error).__name__, message=str(error)[:4096]))
            raise

    def raw(self, raw, count):
        need(type(raw) is bytes and len(raw) == count*8, "complete saved binary64 words")
        result = []
        for word, in struct.iter_unpack("<d", raw):
            need(math.isfinite(word), "finite saved data word")
            result.append(Q.from_float(word))
        return tuple(result)

    def dense(self, g, prefix, values, journal):
        need(type(journal) is dict and not journal, "fresh caller-owned affine vector journal")
        journal.update(prefix=prefix, status="STARTED", rows=[], current_row=None)
        shape = self.shapes[prefix+".weight"]
        rows, columns = shape
        need(type(values) is tuple and len(values) == columns, "source affine input shape")
        weight, bias = self.values[prefix+".weight"], self.values[prefix+".bias"]
        for index in range(rows):
            journal["current_row"] = index
            band = g.affine(weight[index*columns:(index+1)*columns], bias[index], values)
            journal["rows"].append(band)
        journal["status"] = "COMPLETE"
        return tuple(journal["rows"])

    def normalize(self, g, values):
        need(type(values) is tuple and len(values) == 32, "one raw32 vector")
        energy = Q(0)
        for x in values:
            energy = g.q(energy+x*x)
        energy = g.q(energy/32)
        inverse = g.inverse_sqrt(g.point(EPSILON+energy))
        return tuple(g.intersect(g.scale_by(inverse, x), Q(-6), Q(6))
                     for x in values), energy

    def source_constant(self, precursor):
        # Enclose the original binary64 float conversion; do not use precursor
        # as if it were the exact lifted source coefficient.
        return (precursor-COEFFICIENT_ROUNDING_RADIUS,
                precursor+COEFFICIENT_ROUNDING_RADIUS)

    def channels(self, g, drive):
        x = g.minus(self.source_constant(CHANNEL_BIAS_PRECURSOR), drive)
        y = (max(Q(0), x[0]), max(Q(0), x[1]))
        z = g.exp_minus(y)
        zz, gap = g.times(z, z), g.minus(g.point(ONE), z)
        a, u, w = (self.source_constant(v) for v in CALL_EXACT_PRECURSORS)
        first = g.times(a, g.plus(g.point(Q(2)), z))
        second = g.times(u, g.plus(g.plus(g.point(Q(3)), g.scale_by(z, Q(2))), zz))
        call = g.plus(g.times(g.times(gap, gap), g.plus(first, second)),
                      g.times(w, g.minus(g.times(y, g.times(zz, zz)), gap)))
        call = g.clamp(call, Q(0), ONE)
        put = g.clamp(g.times(g.plus(g.point(ONE), g.scale_by(y, Q(3))),
                             g.exp_minus(g.scale_by(y, Q(3)))), Q(0), ONE)
        branches = []
        if x[1] >= 0:
            positive = (max(Q(0), x[0]), x[1])
            branches.append(g.times(
                g.plus(g.point(Q(5, 8)), g.scale_by(positive, Q(1, 2))),
                g.exp_minus(g.scale_by(positive, Q(2)))))
        if x[0] < 0:
            negative = (x[0], min(Q(0), x[1]))
            branches.append(g.minus(g.point(ONE), g.scale_by(
                g.exp_minus(g.scale_by(g.neg(negative), Q(2))), Q(3, 8))))
        hit = g.clamp(g.hull(branches), Q(0), ONE)
        return call, put, hit

    def flow_coordinate(self, g, drive, time_pre, old_b, old_a):
        call, put, hit = self.channels(g, drive)
        duration = g.intersect(g.plus(g.point(DT_MIN), g.scale_by(
            g.sigmoid(time_pre), DT_SPAN)), DT_MIN, DT_MIN+DT_SPAN)
        lam = g.plus(g.point(Q(1, 2)), hit)
        equilibrium = g.over(g.point(Q(1, 2)), lam)
        steady = g.scale_by(g.plus(g.plus(
            g.scale_by(call, Q(3)), g.scale_by(put, Q(9))),
            g.scale_by(g.times(equilibrium, hit), Q(4))), Q(1, 16))
        db = g.exp_minus(g.scale_by(duration, Q(3, 4)))
        da = g.exp_minus(g.times(lam, duration))
        gap = g.intersect(g.times(g.minus(lam, g.point(Q(3, 4))), duration),
                          Q(-1, 4), Q(3, 4))
        integrands, modes = [], []
        if gap[0] < NEAR_THRESHOLD and gap[1] > -NEAR_THRESHOLD:
            near = (max(-NEAR_THRESHOLD, gap[0]), min(NEAR_THRESHOLD, gap[1]))
            polynomial = g.plus(g.point(ONE), g.times(near,
                g.plus(g.point(Q(-1, 2)), g.times(near,
                    g.minus(g.point(SERIES_SIXTH), g.scale_by(near, Q(1, 24)))))))
            integrands.append(polynomial)
            modes.append("NEAR_CLOSURE")
        if gap[0] <= -NEAR_THRESHOLD:
            integrands.append(g.phi((gap[0], min(-NEAR_THRESHOLD, gap[1]))))
            modes.append("FAR_NEGATIVE")
        if gap[1] >= NEAR_THRESHOLD:
            integrands.append(g.phi((max(NEAR_THRESHOLD, gap[0]), gap[1])))
            modes.append("FAR_POSITIVE")
        selected = g.hull(integrands)
        coefficient = g.scale_by(g.times(g.times(g.times(hit, duration), db), selected), Q(3, 16))
        new_b = g.plus(g.plus(g.scale_by(db, old_b),
                         g.times(g.minus(g.point(ONE), db), steady)),
                         g.times(coefficient, g.minus(g.point(old_a), equilibrium)))
        new_a = g.plus(g.scale_by(da, old_a),
                         g.times(g.minus(g.point(ONE), da), equilibrium))
        return dict(boundary=new_b, ready=new_a, call=call, put=put, hit=hit,
                    duration=duration, gap=gap, source_branches=tuple(modes),
                    drive_pre=drive, time_pre=time_pre)

    def state_at_anchor(self, g, kind, layer, input_raw, previous_raw, journal):
        need(type(journal) is dict and not journal, "fresh state-point journal")
        journal.update(status="STARTED", kind=kind, layer=layer, coordinates=[])
        journal["node_index"] = len(self.journal["point_nodes"])
        self.journal["point_nodes"].append(dict(node_index=journal["node_index"],
            evidence_location="caller-owned node journal"))
        self.journal["mathematical_source_evaluations_started"] += 1
        try:
            need(kind in ("image", "speech") and type(layer) is int and layer in (0, 1),
                 "frozen modality and layer")
            need(type(previous_raw) is tuple and len(previous_raw) == 2,
                 "saved boundary/ready pair")
            values = self.raw(input_raw, 32)
            old_b, old_a = (self.raw(raw, 32) for raw in previous_raw)
            journal["input_sha256"] = hashlib.sha256(input_raw).hexdigest()
            normalized, energy = self.normalize(g, values)
            prefix = "%s.stem.blocks.%d." % (kind, layer)
            journal.update(input_squared_rms=energy, normalized=normalized,
                previous_state_sha256=tuple(hashlib.sha256(raw).hexdigest() for raw in previous_raw),
                drive_affine={}, time_affine={})
            drives = self.dense(g, prefix+"drive", normalized, journal["drive_affine"])
            times = self.dense(g, prefix+"time", normalized, journal["time_affine"])
            for i in range(32):
                row = dict(index=i, status="STARTED")
                journal["coordinates"].append(row)
                fields = self.flow_coordinate(g, drives[i], times[i], old_b[i], old_a[i])
                row.update(fields, status="COMPLETE")
            state = tuple(tuple(row[key] for row in journal["coordinates"])
                          for key in ("boundary", "ready"))
            result = dict(input_values=values, normalized=normalized,
                          state_intervals=state,
                          hit_intervals=tuple(row["hit"] for row in journal["coordinates"]),
                          duration_intervals=tuple(row["duration"] for row in journal["coordinates"]),
                          input_squared_rms=energy)
            journal.update(status="COMPLETE", result_components_in_coordinate_rows=True)
            self.journal["mathematical_source_evaluations_returned"] += 1
            return result
        except BaseException as error:
            journal.update(status="FAILED_OR_REFUSED", first_error=dict(
                type=type(error).__name__, message=str(error)[:4096]))
            raise

    def layer0_output_at_saved_after(self, g, kind, point0, saved_boundary_raw, journal):
        need(type(journal) is dict and not journal, "fresh layer0-output journal")
        journal.update(status="STARTED")
        journal["node_index"] = len(self.journal["point_nodes"])
        self.journal["point_nodes"].append(dict(node_index=journal["node_index"],
            evidence_location="caller-owned node journal"))
        self.journal["mathematical_source_evaluations_started"] += 1
        try:
            need(kind in ("image", "speech") and type(point0) is dict, "frozen output point")
            boundary = self.raw(saved_boundary_raw, 32)
            normalized, inputs = point0["normalized"], point0["input_values"]
            journal.update(gate_affine={}, out_affine={}, gate_prefix=[])
            pre = self.dense(g, kind+".stem.blocks.0.gate", normalized, journal["gate_affine"])
            for value in pre:
                journal["gate_prefix"].append(g.sigmoid(value))
            gates = tuple(journal["gate_prefix"])
            mix = tuple(g.scale_by(gate, 6*(b-Q(3, 8))) for b, gate in zip(boundary, gates))
            journal["mix_intervals"] = mix
            out = self.dense(g, kind+".stem.blocks.0.out", mix, journal["out_affine"])
            result = tuple(g.plus(g.point(x), g.times(self.scale_band, y))
                           for x, y in zip(inputs, out))
            journal.update(status="COMPLETE",
                           saved_boundary_sha256=hashlib.sha256(saved_boundary_raw).hexdigest(),
                           gate_intervals=gates, mix_intervals=mix,
                           affine_intervals=out, residual_scale_interval=self.scale_band,
                           result=result)
            self.journal["mathematical_source_evaluations_returned"] += 1
            return result
        except BaseException as error:
            journal.update(status="FAILED_OR_REFUSED", first_error=dict(
                type=type(error).__name__, message=str(error)[:4096]))
            raise

    def decoder_at_saved_pre_hook(self, g, kind, saved_input_raw, journal):
        need(type(journal) is dict and not journal, "fresh decoder-point journal")
        journal.update(status="STARTED", output_intervals=[])
        journal["node_index"] = len(self.journal["point_nodes"])
        self.journal["point_nodes"].append(dict(node_index=journal["node_index"],
            evidence_location="caller-owned node journal"))
        self.journal["mathematical_source_evaluations_started"] += 1
        try:
            need(kind in ("image", "speech"), "frozen decoder modality")
            # Sequential's pre-hook observes the already transformed2*state-1.
            values = self.raw(saved_input_raw, 128)
            journal.update(first_affine={}, second_affine={}, hidden_prefix=[])
            first = self.dense(g, kind+".decoder.0", tuple(g.point(x) for x in values),
                               journal["first_affine"])
            for value in first:
                journal["hidden_prefix"].append(g.tanh(value))
            hidden = tuple(journal["hidden_prefix"])
            second = self.dense(g, kind+".decoder.2", hidden, journal["second_affine"])
            journal.update(input_sha256=hashlib.sha256(saved_input_raw).hexdigest(),
                           input_was_already_transformed=True,
                           hidden_intervals=hidden, final_pre_intervals=second)
            for value in second:
                journal["output_intervals"].append(
                    g.sigmoid(value) if kind == "image" else g.tanh(value))
            result = tuple(journal["output_intervals"])
            journal["status"] = "COMPLETE"
            self.journal["mathematical_source_evaluations_returned"] += 1
            return result
        except BaseException as error:
            journal.update(status="FAILED_OR_REFUSED", first_error=dict(
                type=type(error).__name__, message=str(error)[:4096]))
            raise
