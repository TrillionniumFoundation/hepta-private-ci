"""SOURCE_ONLY: exact norm interface and analytic bounds; no model or risk call.

The fixed binding is public provenance, not private tensor bytes. Pass only
actual retained little-endian binary64 tensor bytes from that complete binding.
No PT deserializer, Torch import, target, file IO, sqrt, exp, or H is used here.
Returned bounds concern real-valued mathematical models, with a separate
near-branch bridge. They are not certified Torch rounding/error bounds.
"""
from fractions import Fraction as Q
import hashlib
import json
import math
import struct

BINDING_BYTES = 12031
BINDING_SHA256 = "dee88b52266072b23d4261387383f7e690428543dba227214b515f2b0727d778"
FULL_WORD_BYTES = 3583104
NORMALIZED_BOUND = Q(6)
NORMALIZATION_LIPSCHITZ = Q(6144)
RESIDUAL_SCALE_UPPER = Q(1)
BRANCH_B_DEFECT = Q(1, 320 * 2**52)


def _shapes():
    result = {}
    for kind, inputs, outputs, head_inputs in (
            ("image", 28, 784, 896), ("speech", 64, 4096, 2048)):
        result[kind + ".stem.input_projection.weight"] = [32, inputs]
        result[kind + ".stem.input_projection.bias"] = [32]
        result[kind + ".context_head.linear.weight"] = [32, head_inputs]
        result[kind + ".context_head.linear.bias"] = [32]
        for layer in range(2):
            for site in ("drive", "time", "gate", "out"):
                prefix = "%s.stem.blocks.%d.%s" % (kind, layer, site)
                result[prefix + ".weight"] = [32, 32]
                result[prefix + ".bias"] = [32]
        for index, rows, cols in ((0, 64, 128), (2, outputs, 64)):
            prefix = "%s.decoder.%d" % (kind, index)
            result[prefix + ".weight"] = [rows, cols]
            result[prefix + ".bias"] = [rows]
    return result


def _radius(value):
    if (type(value) is not Q or value < 0 or
            max(value.numerator.bit_length(), value.denominator.bit_length()) > 256):
        raise ValueError("explicit nonnegative rational tensor radius, at most 256 bits")
    return value


def norms_from_retained_words(binding_raw, words, radii, journal):
    """Each tensor has one uniform elementwise radius. Caller retains journal."""
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-retained norm journal")
    journal.update(status="STARTED", tensor_rows=[], words_completed=0,
                   model_calls=0, risk_calls=0, H_calls=0)
    try:
        if (type(binding_raw) is not bytes or len(binding_raw) != BINDING_BYTES or
                hashlib.sha256(binding_raw).hexdigest() != BINDING_SHA256):
            raise ValueError("exact original 48-tensor public binding")
        binding = json.loads(binding_raw)
        registry, shapes = binding["tensor_identities"], _shapes()
        if (set(registry) != set(shapes) or type(words) is not dict or
                set(words) != set(shapes) or type(radii) is not dict or
                set(radii) != set(shapes)):
            raise ValueError("all 48 raw tensors and all 48 explicit radii")
        result, total_bytes = {}, 0
        for name in sorted(shapes):
            identity, shape, raw = registry[name], shapes[name], words[name]
            radius = _radius(radii[name])
            count = math.prod(shape)
            row = dict(name=name, status="STARTED", words_completed=0,
                       input_identity_checked=False)
            journal["tensor_rows"].append(row)
            if (set(identity) != {"shape", "dtype", "device", "sha256"} or
                    identity["shape"] != shape or identity["dtype"] != "torch.float64" or
                    identity["device"] != "cpu" or type(raw) is not bytes or
                    len(raw) != count * 8 or
                    hashlib.sha256(raw).hexdigest() != identity["sha256"]):
                raise ValueError("complete original tensor identity: " + name)
            row["input_identity_checked"] = True
            columns = shape[1] if len(shape) == 2 else 1
            base, running = Q(0), Q(0)
            for index, (value,) in enumerate(struct.iter_unpack("<d", raw)):
                if not math.isfinite(value):
                    raise ValueError("nonfinite center word: " + name)
                running += abs(Q.from_float(value))
                row["words_completed"] += 1
                journal["words_completed"] += 1
                if (index + 1) % columns == 0:
                    base = max(base, running)
                    running = Q(0)
            delta = columns * radius
            result[name] = dict(shape=list(shape), center_norm=base,
                                radius_norm=delta, upper_norm=base + delta,
                                word_sha256=identity["sha256"])
            row["completed_norm"] = result[name]
            total_bytes += len(raw)
            row.update(status="COMPLETE", bytes=len(raw))
        if total_bytes != FULL_WORD_BYTES or journal["words_completed"] != 447888:
            raise ValueError("complete original raw-word count")
        journal.update(status="COMPLETE", tensors_completed=48,
                       bytes_verified=total_bytes)
        return dict(schema="hepta.hcsn.parameter-norm-contract.v1",
                    binding_sha256=BINDING_SHA256, generation=binding["generation"],
                    tensors=result, scope="MATHEMATICAL_REAL_LIFT_ONLY")
    except BaseException as error:
        try:
            journal.update(status="FAILED",
                           first_error=dict(type=type(error).__name__, message=str(error)))
        except BaseException:
            pass
        raise


def _linear(norms, prefix, input_error, reference_bound, include_radius):
    weight, bias = (norms["tensors"][prefix + suffix]
                    for suffix in (".weight", ".bias"))
    radius_w = weight["radius_norm"] if include_radius else Q(0)
    radius_b = bias["radius_norm"] if include_radius else Q(0)
    return weight["upper_norm"] * input_error + radius_w * reference_bound + radius_b


def _propagate(norms, kind, reads, include_radius, defect_b, clip_boundary):
    # Reference is always the invariant-box ideal flow. This also permits
    # a literal real-source trajectory with small boundary excursions.
    errors, trace = [(Q(0), Q(0)), (Q(0), Q(0))], []
    for ordinal in range(reads):
        input_error, layers = Q(0), []
        for layer in range(2):
            prefix = "%s.stem.blocks.%d." % (kind, layer)
            normalized_error = NORMALIZATION_LIPSCHITZ * input_error
            drive = _linear(norms, prefix + "drive", normalized_error,
                            NORMALIZED_BOUND, include_radius)
            duration_pre = _linear(norms, prefix + "time", normalized_error,
                                   NORMALIZED_BOUND, include_radius)
            gate_pre = _linear(norms, prefix + "gate", normalized_error,
                               NORMALIZED_BOUND, include_radius)
            before_b, before_a = errors[layer]
            after_a = min(Q(1), before_a + Q(3, 4) * drive + Q(1, 4) * duration_pre)
            after_b = (before_b + Q(3, 16) * before_a + Q(45, 32) * drive
                       + Q(3, 16) * duration_pre + defect_b)
            if clip_boundary:
                after_b = min(Q(1), after_b)
            errors[layer] = (after_b, after_a)
            mix_error = 6 * after_b + Q(15, 16) * gate_pre
            output_error = input_error + RESIDUAL_SCALE_UPPER * _linear(
                norms, prefix + "out", mix_error, Q(15, 4), include_radius)
            layers.append(dict(layer=layer, boundary=after_b, ready=after_a,
                               block_output_error=output_error))
            input_error = output_error
        trace.append(dict(completed_reads=ordinal + 1, layers=layers))
    state_error = max(value for pair in errors for value in pair)
    hidden_error = min(Q(2), _linear(
        norms, kind + ".decoder.0", 2 * state_error, Q(1), include_radius))
    decoder_pre = _linear(norms, kind + ".decoder.2", hidden_error,
                          Q(1), include_radius)
    output_error = (min(Q(1), decoder_pre / 4) if kind == "image"
                    else min(Q(2), decoder_pre))
    return dict(states=errors, output_error=output_error, trace=trace)


def _forward_radii_zero(norms, kind):
    sites = ["stem.blocks.0." + site for site in ("drive", "time", "gate", "out")]
    sites += ["stem.blocks.1.drive", "stem.blocks.1.time", "decoder.0", "decoder.2"]
    return all(norms["tensors"][kind + "." + site + suffix]["radius_norm"] == 0
               for site in sites for suffix in (".weight", ".bias"))


def terminal_parameter_bounds(norms, kind, valid_length, read_budget):
    """Uniform over admissible raw tokens, same input and action prefix.

    This performs bound arithmetic only. It cannot grant loader admission to
    perturbed checkpoints or certify the floating-point implementation.
    """
    if (norms.get("schema") != "hepta.hcsn.parameter-norm-contract.v1" or
            norms.get("binding_sha256") != BINDING_SHA256 or
            set(norms["tensors"]) != set(_shapes())):
        raise ValueError("complete norm contract from original retained words")
    if kind not in ("image", "speech") or type(valid_length) is not int:
        raise ValueError("fixed modality and integer valid length")
    if ((kind == "image" and valid_length != 784) or
            (kind == "speech" and not 1 <= valid_length <= 4096)):
        raise ValueError("original valid-coordinate domain")
    reads = (valid_length + 31) // 32
    if type(read_budget) is not int or not reads <= read_budget <= 128:
        raise ValueError("complete coverage must be legally affordable")
    ideal = _propagate(norms, kind, reads, True, Q(0), True)
    branch = _propagate(norms, kind, reads, False, BRANCH_B_DEFECT, False)
    diameter = Q(1) if kind == "image" else Q(2)
    identical = _forward_radii_zero(norms, kind)
    real_source_pair = (Q(0) if identical else
                        min(diameter, ideal["output_error"] + 2 * branch["output_error"]))
    return dict(schema="hepta.hcsn.parameter-modulus.v1", kind=kind,
                required_reads=reads, read_budget=read_budget,
                ideal_parameter=ideal, near_branch_bridge=branch,
                literal_real_source_pair_output_bound=real_source_pair,
                forward_affecting_parameters_identical=identical,
                physical_output_diameter_only=diameter,
                machine_roundoff_bridge="NOT_CERTIFIED_BY_THIS_MODULE",
                target_or_quality_values_computed=False,
                H_or_risk_calls=0,
                perturbed_checkpoint_runtime_admission=False)


def rational_export(value):
    """JSON-safe exact ratios; no decimal approximation."""
    if type(value) is Q:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is dict:
        return {key: rational_export(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [rational_export(item) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("unsupported certificate value")
