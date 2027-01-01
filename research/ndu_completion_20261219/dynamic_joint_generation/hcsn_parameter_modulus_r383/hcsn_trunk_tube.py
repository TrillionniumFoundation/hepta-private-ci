"""SOURCE_ONLY: stable two-layer raw32 parameter bounds on original48 norms.

No Torch, model, risk, H, transcendental evaluation, PT or filesystem access.
Default mode uses global mathematical bounds, not saved FP states as ideals.
Optional local data remain explicit external tube/branch premises.
"""
from fractions import Fraction as Q
import hashlib
import json
import math
import struct
import hcsn_parameter_modulus as original
from hcsn_influence_bounds import EPSILON, J, near_branch_pair_bound

DT_MIN = Q(3602879701896397, 1 << 56)
DT_SPAN = Q(4278419646001971, 1 << 52)
TIME_LIPSCHITZ = DT_SPAN / 4
K_DRIVE = Q(171, 128)
KAPPA = Q(40, 41) + J
ZETA = Q(83, 3) * J
STATE_DIAMETER = 1 + 2 * ZETA
BOUNDARY_ABS = Q(15, 4) + 6 * ZETA
MIX_DIAMETER = 6 + 12 * ZETA
RADII = (Q(0), Q(1, 1 << 24), Q(1, 1 << 32), Q(1, 1 << 40))
EXPECTED_MODULUS_SHA256 = "f5bc884b9b2be10c32286c76e6e16eb903f47d252fa79e218afb3f220ae31e40"


class TubeRefusal(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise TubeRefusal(message)


class Upper:
    """Every reported nonnegative bound is rounded upward to one fixed grid."""
    def __init__(self, bits):
        need(type(bits) is int and 80 <= bits <= 192, "bound precision in[80,192]")
        self.bits, self.scale = bits, 1 << bits
        self.operations = self.maximum_integer_bits = self.roundings = 0

    def q(self, value):
        need(type(value) is Q and value >= 0, "nonnegative exact Fraction bound")
        self.operations += 1
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        self.maximum_integer_bits = max(self.maximum_integer_bits, size)
        need(self.operations <= 200000, "bound arithmetic operation limit")
        need(size <= 16384, "bound arithmetic integer limit")
        return value

    def add(self, *values):
        value = Q(0)
        for item in values:
            value = self.q(value + self.q(item))
        return value

    def mul(self, a, b):
        return self.q(self.q(a) * self.q(b))

    def up(self, value):
        value = self.q(value)
        numerator = value.numerator * self.scale
        self.maximum_integer_bits = max(self.maximum_integer_bits, numerator.bit_length())
        need(numerator.bit_length() <= 16384, "outward-bound integer limit")
        self.roundings += 1
        return self.q(Q((numerator + value.denominator - 1) // value.denominator, self.scale))

    def metadata(self):
        return dict(bits=self.bits, operations=self.operations,
                    roundings=self.roundings, maximum_monitored_integer_bits=self.maximum_integer_bits,
                    operation_limit=200000, integer_limit=16384,
                    accounting_scope="this bound algebra, not caller norm extraction or all Python work")


def _validated_norms(binding_raw, norms, journal, g):
    need(type(binding_raw) is bytes and len(binding_raw) == original.BINDING_BYTES and
         hashlib.sha256(binding_raw).hexdigest() == original.BINDING_SHA256,
         "complete original public48binding")
    binding = json.loads(binding_raw)
    shapes, registry = original._shapes(), binding["tensor_identities"]
    need(type(norms) is dict and norms.get("schema") == "hepta.hcsn.parameter-norm-contract.v1"
         and norms.get("binding_sha256") == original.BINDING_SHA256
         and norms.get("generation") == binding["generation"]
         and norms.get("scope") == "MATHEMATICAL_REAL_LIFT_ONLY"
         and set(norms["tensors"]) == set(shapes) == set(registry),
         "complete original exact norm interface")
    journal["norm_rows"] = []
    radius = None
    for name in sorted(shapes):
        row = dict(name=name, status="STARTED")
        journal["norm_rows"].append(row)
        n, identity = norms["tensors"][name], registry[name]
        shape = shapes[name]
        need(n["shape"] == identity["shape"] == shape and
             n["word_sha256"] == identity["sha256"] and
             identity["dtype"] == "torch.float64" and identity["device"] == "cpu",
             "all48norms join original shape and word identity")
        center, delta, upper = (g.q(n[key]) for key in ("center_norm", "radius_norm", "upper_norm"))
        need(upper == center + delta, "original norm upper is center plus radius")
        columns = shape[1] if len(shape) == 2 else 1
        this_radius = delta / columns
        need(this_radius in RADII, "only the original four uniform radii")
        radius = this_radius if radius is None else radius
        need(this_radius == radius, "one unchanged uniform radius across all48tensors")
        row.update(status="COMPLETE", center_norm=center, radius_norm=delta, upper_norm=upper)
    return binding, radius


def _linear(norms, prefix, input_error, reference_bound, g):
    w, b = (norms["tensors"][prefix + suffix] for suffix in (".weight", ".bias"))
    return g.up(g.add(g.mul(w["upper_norm"], input_error),
                      g.mul(w["radius_norm"], reference_bound), b["radius_norm"]))


def _proof_reference(text):
    need(type(text) is str and len(text) == 64 and
         all(c in "0123456789abcdef" for c in text),
         "explicit external proof receipt SHA256, not an inferred PASS")
    return text


def _local_normalization(error, local, row, g):
    """The baseline_error is an external theorem premise, not a measured zero."""
    if local is None:
        row.update(mode="GLOBAL", lipschitz=Q(4096),
                   baseline_FP_bridge_assumed=False)
        return g.up(min(Q(12), g.mul(Q(4096), error)))
    need(type(local) is dict, "local tube dictionary")
    ref = _proof_reference(local["external_bridge_receipt_sha256"])
    raw = local["anchor_words"]
    need(type(raw) is bytes and len(raw) == 256, "complete32word layer1input anchor")
    row.update(mode="CONDITIONAL_LOCAL", anchor_sha256=hashlib.sha256(raw).hexdigest(),
               external_bridge_receipt_sha256=ref, baseline_FP_bridge_assumed=True,
               external_bridge_validated_by_this_module=False, words_completed=0)
    energy = Q(0)
    for value, in struct.iter_unpack("<d", raw):
        need(math.isfinite(value), "finite saved anchor word")
        x = Q.from_float(value)
        energy = g.add(energy, g.q(x*x))
        row["words_completed"] += 1
    energy /= 32
    lower = g.q(local["anchor_rms_lower"])
    baseline_error = g.q(local["baseline_real_to_saved_input_error"])
    inverse_sigma = g.q(local["inverse_sigma_upper"])
    need(inverse_sigma > 0 and lower * lower <= energy,
         "exact anchor RMS lower certificate")
    radius = g.add(baseline_error, error)
    floor = max(Q(0), lower - radius)
    denominator_lower = g.add(EPSILON, g.mul(floor, floor))
    need(g.mul(g.mul(inverse_sigma, inverse_sigma), denominator_lower) >= 1,
         "local inverse-sigma squared certificate")
    L = min(Q(4096), 4 * inverse_sigma)
    row.update(anchor_squared_rms=energy, radius=radius, minimum_rms=floor,
               denominator_squared_lower=denominator_lower, lipschitz=L)
    return g.up(min(Q(12), g.mul(L, error)))


def _branch_force(drive, time_pre, envelope, row, g):
    if drive == 0 and time_pre == 0:
        row.update(mode="IDENTICAL_RATES", bound=Q(0))
        return Q(0)
    if envelope is None:
        row.update(mode="UNRESOLVED_THRESHOLD", bound=2*J)
        return 2*J
    need(type(envelope) is dict, "external common rate-envelope dictionary")
    ref = _proof_reference(envelope["external_rate_enclosure_receipt_sha256"])
    sub = {}
    row.update(mode="CONDITIONAL_RATE_BOX", external_rate_enclosure_receipt_sha256=ref,
               external_rate_box_validated_by_this_module=False, pair_journal=sub)
    result = near_branch_pair_bound(
        envelope["hit_interval"], envelope["duration_interval"], Q(0),
        min(Q(1), g.mul(Q(3, 4), drive)),
        min(Q(1), g.mul(TIME_LIPSCHITZ, time_pre)), sub)
    row["bound"] = result["correction_difference_bound"]
    return result["correction_difference_bound"]


def _state_after(previous, drive, time_pre, envelope, row, g):
    branch = {}
    row["branch_parameter_difference"] = branch
    nu = _branch_force(drive, time_pre, envelope, branch, g)
    forcing = min(STATE_DIAMETER, g.add(g.mul(K_DRIVE, drive),
                                       g.mul(TIME_LIPSCHITZ, time_pre)))
    after = g.up(min(STATE_DIAMETER,
                     g.add(g.mul(KAPPA, previous), forcing, nu)))
    row.update(previous=previous, drive_pre_error=drive, time_pre_error=time_pre,
               ideal_parameter_forcing=forcing, literal_branch_forcing=nu, after=after)
    return after


def terminal_trunk_bound(binding_raw, norms, kind, valid_length, read_budget,
                         journal, *, output_bits=128, local_tubes=None,
                         rate_envelopes=None):
    """Uniform original-radius literal-real bound; no model or center replay.

    local_tubes: optional tuple of one conditional layer1input box per tick.
    rate_envelopes: optional tuple of (layer0,layer1) conditional rate boxes.
    Their proof-receipt strings are provenance, not mathematical verification.
    Missing optional data uses proved global bounds, never a zero FP bridge.
    """
    need(type(journal) is dict and not journal, "fresh caller-owned tube journal")
    journal.update(status="STARTED", norm_rows=[], steps=[], first_error=None,
                   model_calls=0, H_calls=0, risk_calls=0, sqrt_calls=0,
                   private_parameter_word_reads=0, old_modulus_calls=0)
    g = None
    try:
        g = Upper(output_bits)
        binding, radius = _validated_norms(binding_raw, norms, journal, g)
        need(type(kind) is str and kind in ("image", "speech"), "original modality")
        need(type(valid_length) is int and
             ((kind == "image" and valid_length == 784) or
              (kind == "speech" and 1 <= valid_length <= 4096)),
             "original valid-coordinate length")
        reads = (valid_length + 31) // 32
        need(type(read_budget) is int and reads <= read_budget <= 128,
             "original complete-coverage read budget")
        if local_tubes is not None:
            need(type(local_tubes) is tuple and len(local_tubes) == reads,
                 "one local tube declaration for every original tick")
        if rate_envelopes is not None:
            need(type(rate_envelopes) is tuple and len(rate_envelopes) == reads
                 and all(type(x) is tuple and len(x) == 2 for x in rate_envelopes),
                 "two rate-envelope declarations per original tick")
        journal.update(kind=kind, valid_length=valid_length, reads=reads,
                       radius=radius, generation=binding["generation"],
                       local_tubes_requested=local_tubes is not None,
                       rate_boxes_requested=rate_envelopes is not None)
        e0 = e1 = Q(0)
        if radius == 0:
            output_error = Q(0)
            hidden_error = decoder_pre = Q(0)
            zero_identity = True
        else:
            zero_identity = False
            p0, p1 = (kind + ".stem.blocks.%d." % layer for layer in (0, 1))
            # Both layer0inputs are the exact same raw32 word token.
            drive0 = _linear(norms, p0 + "drive", Q(0), Q(6), g)
            time0 = _linear(norms, p0 + "time", Q(0), Q(6), g)
            gate0 = _linear(norms, p0 + "gate", Q(0), Q(6), g)
            journal["layer0_shared_input_forcing"] = dict(
                drive_pre=drive0, time_pre=time0, gate_pre=gate0)
            for ordinal in range(reads):
                row = dict(ordinal=ordinal, status="STARTED",
                           predecessor_state_errors=(e0, e1), layer0={}, layer1={})
                journal["steps"].append(row)
                envelopes = (None, None) if rate_envelopes is None else rate_envelopes[ordinal]
                e0 = _state_after(e0, drive0, time0, envelopes[0], row["layer0"], g)
                gate_error = min(Q(1), g.mul(Q(1, 4), gate0))
                mix_error = g.up(min(MIX_DIAMETER,
                    g.add(g.mul(Q(6), e0), g.mul(BOUNDARY_ABS, gate_error))))
                # Fixed residual-scale<=1, with no change to its source value.
                layer1_input = _linear(norms, p0 + "out", mix_error, BOUNDARY_ABS, g)
                row.update(layer0_gate_error=gate_error, layer0_mix_error=mix_error,
                           layer1_input_error=layer1_input, normalization={})
                local = None if local_tubes is None else local_tubes[ordinal]
                normalized = _local_normalization(layer1_input, local, row["normalization"], g)
                drive1 = _linear(norms, p1 + "drive", normalized, Q(6), g)
                time1 = _linear(norms, p1 + "time", normalized, Q(6), g)
                e1 = _state_after(e1, drive1, time1, envelopes[1], row["layer1"], g)
                row.update(status="COMPLETE", state_errors=(e0, e1),
                           layer1_normalized_error=normalized)
            state_error = max(e0, e1)
            hidden_error = g.up(min(Q(2), _linear(
                norms, kind + ".decoder.0", 2 * state_error, STATE_DIAMETER, g)))
            decoder_pre = _linear(norms, kind + ".decoder.2", hidden_error, Q(1), g)
            output_error = g.up(min(Q(1), decoder_pre / 4) if kind == "image"
                                else min(Q(2), decoder_pre))
        diameter = Q(1) if kind == "image" else Q(2)
        mse_error = g.up(output_error * (2 * diameter - output_error))
        conditional = radius != 0 and (local_tubes is not None or rate_envelopes is not None)
        result = dict(
            schema="hepta.hcsn.trunk-tube-bound.v1",
            status="CONDITIONAL_REAL_LIFT_BOUND" if conditional else "GLOBAL_REAL_LIFT_BOUND",
            generation=binding["generation"], binding_sha256=original.BINDING_SHA256,
            kind=kind, valid_length=valid_length, reads=reads, uniform_radius=radius,
            complete_original_tensors=48, uniform_radius_reselected=False,
            terminal_affecting_tensor_count=32,
            other16retain_identity_fee_and_runtime_obligations=True,
            state_errors=(e0, e1), decoder_hidden_error=hidden_error,
            decoder_pre_error=decoder_pre, output_error=output_error,
            original_valid_mask_MSE_difference_bound=mse_error,
            zero_radius_exact_identity=zero_identity,
            time_minimum_real_lift=DT_MIN, time_span_real_lift=DT_SPAN,
            ideal_same_rate_contraction_upper=Q(40, 41),
            literal_same_rate_contraction_upper=KAPPA,
            literal_boundary_excursion=ZETA,
            source_near_jump_not_silently_removed=True,
            declared_local_or_rate_premises=conditional,
            external_bridge_or_rate_certificate_validated_here=False,
            machine_roundoff_bound=False, perturbed_runtime_admission=False,
            model_or_quality_evaluations=False, old_uniform_result_overwritten=False,
            mathematical_common_input_action_history_required=True,
            norm_private_byte_acceptance_remains_external=True,
            bounds_trace_in_caller_journal=True, work=g.metadata())
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        try:
            journal.update(status="FAILED_OR_REFUSED", first_error=dict(
                type=type(error).__name__, message=str(error)[:4096]))
        except BaseException:
            pass
        raise
    finally:
        if g is not None:
            journal["work"] = g.metadata()


def rational_hex_export(value):
    """Bounded exact encoding avoids Python's decimal integer-string limit."""
    if type(value) is Q:
        return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
    if isinstance(value, dict):
        return {str(k): rational_hex_export(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [rational_hex_export(v) for v in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("unsupported bound evidence type")
