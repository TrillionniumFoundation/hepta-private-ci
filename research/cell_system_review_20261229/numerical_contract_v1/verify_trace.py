"""Outward rational audit of one externally pinned trace; no Torch or FFI."""
import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import math
import os
from pathlib import Path
import platform
import struct
import sys
import tempfile
import time
from interval_core import BITS, Interval as I, error_upper, ideal_coefficients
from interval_core import linear, local_rms_upper, norm_upper, normalize
from interval_core import require, sigmoid, sqrt_bounds, upper

S = 1 << 24
DIM, TOKENS, LAYERS = 4, 8, 2
SCHEMA = "hepta.hcsn.numerical-contract.trace.v1"
MODEL_SHA = "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3"
CONFIG_SHA = "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e"
ELF_SHA = "13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f"
HEADS = {"audit_logits": 3, "audit_regression": 1}
CACHE_KEYS = ("input", "normalized_input", "drive_pre", "time_pre", "gate_pre", "gate",
              "mix", "out_linear", "output", "db", "g", "rb", "da", "ra", "dt",
              "call", "put", "hit", "equilibrium", "b", "ready", "previous_b",
              "previous_ready", "boundary", "events")

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result

def tensor(spec, shape, dtype="float32"):
    require(isinstance(spec["shape"], list) and all(type(n) is int and n > 0 for n in spec["shape"]),
            "invalid declared tensor shape")
    require(spec["dtype"] == dtype and spec["shape"] == shape, "tensor type/shape mismatch")
    require(all(type(n) is int and n > 0 for n in shape), "invalid tensor dimension")
    count = math.prod(shape)
    size, code = (4, "f") if dtype == "float32" else (8, "d")
    require(isinstance(spec["raw_little_endian_hex"], str)
            and len(spec["raw_little_endian_hex"]) == 2 * size * count, "tensor byte count mismatch")
    raw = bytes.fromhex(spec["raw_little_endian_hex"])
    require(raw.hex() == spec["raw_little_endian_hex"], "noncanonical tensor hex")
    require(type(spec["bytes"]) is int and spec["bytes"] == len(raw), "tensor declared length mismatch")
    require(hashlib.sha256(raw).hexdigest() == spec["sha256"], "tensor content identity mismatch")
    values = struct.unpack("<" + code * count, raw)
    require(spec["finite"] is True, "tensor finite metadata mismatch")
    require(all(math.isfinite(value) for value in values), "nonfinite tensor")
    if dtype == "float64" and not shape:
        require(spec["python_hex"] == values[0].hex(), "scalar hexadecimal identity mismatch")
    exact = [F.from_float(value) for value in values]
    if not shape:
        return exact[0]
    if len(shape) == 1:
        return exact
    if len(shape) == 2:
        return [exact[i * shape[1]:(i + 1) * shape[1]] for i in range(shape[0])]
    require(len(shape) == 3 and shape[0] == 1, "only fixed single-batch traces supported")
    return [exact[i * shape[2]:(i + 1) * shape[2]] for i in range(shape[1])]

def load_parameters(trace):
    for key, value in (("model_seed", 2026122901), ("input_seed", 2026122902), ("parameter_count", 200)):
        require(type(trace["model"][key]) is int and trace["model"][key] == value, "frozen model metadata mismatch")
    declared = trace["model"]["config"]
    for key, value in (("width", DIM), ("layers", LAYERS), ("input_dim", DIM)):
        require(type(declared[key]) is int and declared[key] == value, "configuration shape metadata mismatch")
    require(declared["bias"] is True and declared["scan_mode"] == "sequential", "configuration execution metadata mismatch")
    require(set(declared["heads"]) == set(HEADS), "configuration head set mismatch")
    for name, width in HEADS.items():
        spec = declared["heads"][name]
        require(type(spec["dim"]) is int and spec["dim"] == width
                and spec["kind"] == ("ce" if name == "audit_logits" else "mse"), "head semantic metadata mismatch")
    source = trace["model"]["source_sha256"]
    require(source["model_py"] == MODEL_SHA and source["config_py"] == CONFIG_SHA,
            "model/config source identity mismatch")
    expected = {"input_projection": (DIM, DIM)}
    expected.update({f"blocks.{layer}.{site}": (DIM, DIM)
                     for layer in range(LAYERS) for site in ("drive", "time", "gate", "out")})
    expected.update({"heads." + name: (width, DIM) for name, width in HEADS.items()})
    data = trace["model"]["state_dict"]
    require(set(data) == {site + suffix for site in expected for suffix in (".weight", ".bias")},
            "unexpected or incomplete parameter tensor set")
    parameters = {site: (tensor(data[site + ".weight"], [rows, columns]),
                         tensor(data[site + ".bias"], [rows]))
                  for site, (rows, columns) in expected.items()}
    require(sum(math.prod(spec["shape"]) for spec in data.values()) == 200, "actual parameter count mismatch")
    keys = ("dt_min", "dt_max", "rms_eps", "initial_boundary", "initial_ready", "effective_residual_scale")
    config = {key: tensor(trace["model"]["config_float64"][key], [], "float64") for key in keys}
    require(0 < config["dt_min"] <= config["dt_max"] <= 1 and config["rms_eps"] > 0,
            "configuration outside the declared audit domain")
    require(all(0 <= config[key] <= 1 for key in ("initial_boundary", "initial_ready")),
            "initial state outside unit square")
    names = {"a": "CALL_A", "u": "CALL_U", "w": "CALL_W", "bias": "CHANNEL_BIAS"}
    constants = {key: tensor(trace["model"]["constants_float64"][name], [], "float64")
                 for key, name in names.items()}
    require(constants == {"a": F(6830034681444665, 36028797018963968),
                          "u": F(4763710519349229, 18014398509481984),
                          "w": F(6213535460020733, 36028797018963968),
                          "bias": F.from_float(.825)}, "stored source constant mismatch")
    require(tensor(trace["model"]["constants_float64"]["BOUNDARY_RATE"], [], "float64") == F(3, 4),
            "boundary rate identity mismatch")
    return parameters, config, constants

def path_tensors(path):
    require(len(path["blocks"]) == LAYERS, "wrong layer count")
    blocks = []
    for index, block in enumerate(path["blocks"]):
        require(type(block["index"]) is int and block["index"] == index, "wrong layer order")
        cache = {key: tensor(block["cache"][key], [1, TOKENS, DIM]) for key in CACHE_KEYS}
        pair = block["cache"]["final_state"]
        require(len(pair) == 2, "incomplete final state")
        cache["final_b"] = tensor(pair[0], [1, DIM])[0]
        cache["final_ready"] = tensor(pair[1], [1, DIM])[0]
        require(cache["final_b"] == cache["b"][-1] and cache["final_ready"] == cache["ready"][-1],
                "cache final state does not match last token")
        blocks.append(cache)
    embedding = tensor(path["embedding"], [1, TOKENS, DIM])
    hidden = tensor(path["hidden"], [1, TOKENS, DIM])
    for layer, cache in enumerate(blocks):
        require(cache["input"] == (embedding if layer == 0 else blocks[layer - 1]["output"]),
                "layer input does not equal actual predecessor output")
        predecessor = path["embedding"] if layer == 0 else path["blocks"][layer - 1]["cache"]["output"]
        require(path["blocks"][layer]["cache"]["input"]["raw_little_endian_hex"]
                == predecessor["raw_little_endian_hex"], "layer input bits differ from predecessor output")
    require(hidden == blocks[-1]["output"], "final hidden does not match last block")
    require(path["hidden"]["raw_little_endian_hex"] == path["blocks"][-1]["cache"]["output"]["raw_little_endian_hex"],
            "final hidden bits differ from last block")
    require(set(path["heads"]) == set(HEADS), "unexpected head set")
    heads = {name: tensor(path["heads"][name], [1, TOKENS, width]) for name, width in HEADS.items()}
    require(len(path["final_state"]) == LAYERS, "wrong final state count")
    for layer, state in enumerate(path["final_state"]):
        require(tensor(state["b"], [1, DIM])[0] == blocks[layer]["final_b"], "final b mismatch")
        require(tensor(state["ready"], [1, DIM])[0] == blocks[layer]["final_ready"], "final ready mismatch")
    return dict(embedding=embedding, hidden=hidden, blocks=blocks, heads=heads)

def integer(value, maximum=(1 << 64) - 1):
    require(type(value) is int and 0 <= value <= maximum, "invalid unsigned integer")
    return value

def verify_native(native, candidate):
    require(type(native["scale"]) is int and native["scale"] == S, "native scale metadata mismatch")
    require(native["managed_api"] == "hepta.hcsn.affine-witness.managed-lifetime.v2", "managed API mismatch")
    require(native["elf_sha256"] == ELF_SHA, "native artifact identity mismatch")
    calls = native["calls"]
    require(len(calls) == 2 * LAYERS * TOKENS * DIM, "wrong completed native call count")
    calls_by_id = {}
    for call in calls:
        identity = integer(call["id"])
        require(identity not in calls_by_id, "duplicate native call id")
        require(len(call["abi_words"]) == 6, "wrong ABI width")
        for word in call["abi_words"]:
            integer(word)
        integer(call["returned_word"])
        calls_by_id[identity] = call
    require(set(calls_by_id) == set(range(len(calls))), "noncontiguous call identities")
    require(len(native["initial_states"]) == LAYERS, "wrong native initial state count")
    initial, previous = {}, {}
    for layer, state in enumerate(native["initial_states"]):
        require(type(state["layer"]) is int and state["layer"] == layer, "initial layer order mismatch")
        require(len(state["b"]) == len(state["ready"]) == 1, "wrong initial batch size")
        require(len(state["b"][0]) == len(state["ready"][0]) == DIM, "wrong initial state width")
        for channel in range(DIM):
            b, ready = integer(state["b"][0][channel], S), integer(state["ready"][0][channel], S)
            initial[layer, channel] = previous[layer, channel] = (b, ready)
    transitions = native["transitions"]
    require(len(transitions) == LAYERS * TOKENS * DIM, "wrong transition count")
    indexed = {}
    for row in transitions:
        key = (row["layer"], row["token"], row["channel"])
        require(all(type(value) is int for value in key) and type(row["batch"]) is int
                and row["batch"] == 0, "invalid transition coordinates")
        require(key not in indexed, "duplicate transition")
        indexed[key] = row
    expected = set(product(range(LAYERS), range(TOKENS), range(DIM)))
    require(set(indexed) == expected, "incomplete native transition domain")
    used_calls = set()
    for layer, token, channel in sorted(expected):
        row, cache = indexed[layer, token, channel], candidate["blocks"][layer]
        require(set(row["coefficients_q24"]) == {"db", "g", "rb", "da", "ra"}, "coefficient field mismatch")
        for name, maximum in (("previous", S), ("next", S), ("numerators", S*S), ("call_ids", len(calls)-1)):
            require(set(row[name]) == {"b", "ready"}, "state component field mismatch")
            for value in row[name].values():
                integer(value, maximum)
        coeff = {key: integer(row["coefficients_q24"][key], S) for key in ("db", "g", "rb", "da", "ra")}
        for key, word in coeff.items():
            actual = cache[key][token][channel]
            require(0 <= actual <= 1 and (actual * S).numerator // (actual * S).denominator == word,
                    "coefficient is not exact floor of actual floating value")
        require(coeff["db"] + coeff["g"] + coeff["rb"] <= S
                and coeff["da"] + coeff["ra"] <= S, "integer row budget exceeded")
        b, ready = previous[layer, channel]
        require(row["previous"] == dict(b=b, ready=ready), "native prestate chain mismatch")
        numerator_b = coeff["db"] * b + coeff["g"] * ready + coeff["rb"] * S
        numerator_ready = coeff["da"] * ready + coeff["ra"] * S
        require(row["numerators"] == dict(b=numerator_b, ready=numerator_ready), "numerator mismatch")
        next_b, next_ready = numerator_b // S, numerator_ready // S
        require(row["next"] == dict(b=next_b, ready=next_ready), "native state differs from exact quotient")
        expected_abi = {"b": [b, ready, coeff["db"], coeff["g"], coeff["rb"], next_b],
                        "ready": [ready, 0, coeff["da"], 0, coeff["ra"], next_ready]}
        for component in ("b", "ready"):
            identity = integer(row["call_ids"][component])
            require(identity in calls_by_id and identity not in used_calls, "missing or reused actual call")
            used_calls.add(identity)
            call = calls_by_id[identity]
            require(call["context"] == dict(layer=layer, batch=0, token=token, channel=channel)
                    and all(type(value) is int for value in call["context"].values()), "native call context mismatch")
            require(call["abi_words"] == expected_abi[component]
                    and call["returned_word"] == row["next"][component], "actual FFI record mismatch")
        require(cache["b"][token][channel] == F(next_b, S)
                and cache["ready"][token][channel] == F(next_ready, S), "float state differs from native Q24")
        require(cache["previous_b"][token][channel] == F(b, S)
                and cache["previous_ready"][token][channel] == F(ready, S), "cached prestate mismatch")
        previous[layer, channel] = next_b, next_ready
    require(used_calls == set(calls_by_id), "unconsumed native calls")
    return initial

def matrix_norms(matrix):
    row = max(sqrt_bounds(sum((x*x for x in values), F(0)))[1] for values in matrix)
    frobenius = sqrt_bounds(sum((x*x for values in matrix for x in values), F(0)))[1]
    return row, frobenius

def vector_error(actual, ideal, euclidean=True):
    require(len(actual) == len(ideal), "error vector shape mismatch")
    bounds = [error_upper(a, b) for a, b in zip(actual, ideal)]
    return norm_upper(bounds) if euclidean else max(bounds)

def exact_linear(parameters, site, values):
    matrix, bias = parameters[site]
    return [sum((weight * F(value) for weight, value in zip(row, values)), intercept)
            for row, intercept in zip(matrix, bias)]

def report_bound(value):
    return dict(exact=str(value), display=float(value))

def validate_contracts(trace, parameters, config, constants, candidate, reference, initial):
    inputs = tensor(trace["input"], [1, TOKENS, DIM])
    ideal_inputs = [linear(*parameters["input_projection"], row) for row in inputs]
    input_bounds = [vector_error(actual, ideal) for actual, ideal in zip(candidate["embedding"], ideal_inputs)]
    global_input_bounds = input_bounds[:]
    rho = config["effective_residual_scale"]
    q = 1 / (1 + config["dt_min"] / 2)
    drive_gain = F(513, 512) * min(config["dt_max"], F(2))
    time_gain = (config["dt_max"] - config["dt_min"]) / 4
    global_rms = I.point(config["rms_eps"]).sqrt().reciprocal().hi
    records, checks, unresolved = [], [], []
    for layer in range(LAYERS):
        cache = candidate["blocks"][layer]
        prefix = f"blocks.{layer}."
        D = matrix_norms(parameters[prefix + "drive"][0])[0]
        T = matrix_norms(parameters[prefix + "time"][0])[0]
        G = matrix_norms(parameters[prefix + "gate"][0])[1]
        O = matrix_norms(parameters[prefix + "out"][0])[1]
        H = 6 * abs(rho) * O * sqrt_bounds(F(DIM))[1]
        ideal_b = [I.point(config["initial_boundary"])] * DIM
        ideal_ready = [I.point(config["initial_ready"])] * DIM
        E = max(max(abs(F(initial[layer, channel][0], S) - config["initial_boundary"]),
                    abs(F(initial[layer, channel][1], S) - config["initial_ready"])) for channel in range(DIM))
        initial_error = E
        global_E = E
        output_bounds, global_output_bounds, ideal_outputs, token_records = [], [], [], []
        for token in range(TOKENS):
            actual_input, X = cache["input"][token], input_bounds[token]
            R, input_norm_low, minimum_norm = local_rms_upper(actual_input, X, config["rms_eps"])
            local_norm = normalize(actual_input, config["rms_eps"])
            local_u = linear(*parameters[prefix + "drive"], local_norm)
            local_v = linear(*parameters[prefix + "time"], local_norm)
            local_gate = [sigmoid(v) for v in linear(*parameters[prefix + "gate"], local_norm)]
            au = vector_error(cache["drive_pre"][token], local_u, False)
            av = vector_error(cache["time_pre"][token], local_v, False)
            ag = vector_error(cache["gate"][token], local_gate)
            require(all(0 <= value <= 1 for value in cache["gate"][token]), "gate outside unit interval")
            eta_b = eta_r = F(0)
            for channel in range(DIM):
                ideal = ideal_coefficients(cache["drive_pre"][token][channel],
                                           cache["time_pre"][token][channel], config, constants)
                errors = {key: error_upper(cache[key][token][channel], ideal[key]) for key in ideal}
                eta_b = max(eta_b, errors["db"] + errors["g"] + errors["rb"])
                eta_r = max(eta_r, errors["da"] + errors["ra"])
            mix = [6 * (b - F(3, 8)) * gate for b, gate in zip(cache["b"][token], cache["gate"][token])]
            exact_output = [x + rho * value for x, value in zip(actual_input,
                              exact_linear(parameters, prefix + "out", mix))]
            ao = vector_error(cache["output"][token], exact_output)
            epsilon = max(eta_b + F(4, S), eta_r + F(3, S))
            z = drive_gain * au + time_gain * av + epsilon
            w = F(15, 4) * abs(rho) * O * ag + ao
            L, C = (drive_gain * D + time_gain * T) * R, 1 + F(15, 16) * abs(rho) * O * G * R
            E = min(F(1), upper(q * E + L * X + z))
            Y = upper(min(C * X + H * E + w, X + H + ao))
            global_L = (drive_gain * D + time_gain * T) * global_rms
            global_C = 1 + F(15, 16) * abs(rho) * O * G * global_rms
            global_X = global_input_bounds[token]
            global_E = min(F(1), upper(q * global_E + global_L * global_X + z))
            global_Y = upper(min(global_C * global_X + H * global_E + w, global_X + H + ao))
            output_bounds.append(Y)
            global_output_bounds.append(global_Y)

            normalized = normalize(ideal_inputs[token], config["rms_eps"])
            us = linear(*parameters[prefix + "drive"], normalized)
            vs = linear(*parameters[prefix + "time"], normalized)
            gs = [sigmoid(v) for v in linear(*parameters[prefix + "gate"], normalized)]
            new_b, new_ready = [], []
            for channel in range(DIM):
                coefficients = ideal_coefficients(us[channel], vs[channel], config, constants)
                new_b.append((coefficients["db"] * ideal_b[channel]
                              + coefficients["g"] * ideal_ready[channel] + coefficients["rb"]).intersect(0, 1))
                new_ready.append((coefficients["da"] * ideal_ready[channel]
                                  + coefficients["ra"]).intersect(0, 1))
            ideal_b, ideal_ready = new_b, new_ready
            ideal_mix = [6 * (b - F(3, 8)) * gate for b, gate in zip(ideal_b, gs)]
            ideal_output = [x + rho * value for x, value in zip(ideal_inputs[token],
                              linear(*parameters[prefix + "out"], ideal_mix))]
            ideal_outputs.append(ideal_output)
            checked_state = max(vector_error(cache["b"][token], ideal_b, False),
                                vector_error(cache["ready"][token], ideal_ready, False))
            checked_hidden = vector_error(cache["output"][token], ideal_output)
            for component, enclosure, radius in (("state", checked_state, E), ("hidden", checked_hidden, Y)):
                checks.append(dict(layer=layer, token=token, component=component,
                                   error_upper=str(enclosure), bound=str(radius), resolved=enclosure <= radius))
                if enclosure > radius:
                    unresolved.append(dict(layer=layer, token=token, component=component,
                                           interpretation="Enclosure does not establish the bound; overlap alone proves no violation."))
            token_records.append({key: report_bound(value) for key, value in
                dict(input_error=X, input_norm_lower=input_norm_low, minimum_segment_norm=minimum_norm,
                     rms_lipschitz_upper=R, a_drive=au, a_time=av, a_gate=ag, a_output=ao,
                     eta_b=eta_b, eta_ready=eta_r, epsilon=epsilon, state_bound=E,
                     hidden_bound=Y, global_hidden_bound=global_Y,
                     independent_state_error_upper=checked_state, independent_hidden_error_upper=checked_hidden).items()})
        records.append(dict(layer=layer, initial_state_error=report_bound(initial_error),
                            norm_bounds={key: report_bound(value) for key, value in
                            dict(drive_row=D, time_row=T, gate_frobenius=G, out_frobenius=O).items()},
                            tokens=token_records))
        ideal_inputs, input_bounds, global_input_bounds = ideal_outputs, output_bounds, global_output_bounds

    head_records = {}
    for name in HEADS:
        site = "heads." + name
        N = matrix_norms(parameters[site][0])[0]
        per_token = []
        for token in range(TOKENS):
            actual = candidate["heads"][name][token]
            ideal = linear(*parameters[site], ideal_inputs[token])
            exact_at_actual = exact_linear(parameters, site, candidate["hidden"][token])
            arithmetic = vector_error(actual, exact_at_actual, False)
            bound = upper(N * input_bounds[token] + arithmetic)
            checked = vector_error(actual, ideal, False)
            item = dict(token=token, arithmetic=report_bound(arithmetic), bound=report_bound(bound),
                        independent_error_upper=report_bound(checked), resolved=checked <= bound,
                        global_bound=report_bound(upper(N * global_input_bounds[token] + arithmetic)))
            if checked > bound:
                unresolved.append(dict(token=token, component=name, interpretation="interval too wide or contract requires investigation"))
            if name == "audit_logits":
                proposed = max(range(len(actual)), key=lambda index: actual[index])
                margin = min(ideal[proposed].lo - value.hi for index, value in enumerate(ideal) if index != proposed)
                item.update(candidate_argmax=proposed, ideal_margin_lower=report_bound(margin),
                            argmax_qualified_by_strict_margin=margin > 2 * bound)
            item["ideal_output_intervals"] = [dict(lo=str(value.lo), hi=str(value.hi)) for value in ideal]
            per_token.append(item)
        head_records[name] = dict(row_norm_upper=report_bound(N), tokens=per_token)
    observed_float_difference = max(abs(a-b) for x, y in zip(candidate["hidden"], reference["hidden"])
                                    for a, b in zip(x, y))
    return dict(status="qualified_for_frozen_trace" if not unresolved else "unresolved",
                method="outward rational local contracts and an independently composed ideal-real interval forward",
                q_upper=str(q), drive_gain_upper=str(drive_gain), time_gain=str(time_gain),
                global_rms_upper=str(global_rms), layers=records, heads=head_records,
                state_hidden_enclosure_checks=checks, unresolved=unresolved,
                observed_float32_reference_hidden_difference=report_bound(observed_float_difference),
                observed_float_difference_norm="maximum absolute coordinate difference",
                observed_float_difference_used_as_an_ideal_error_bound=False)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--expected-trace-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    require(args.trace.stat().st_size <= 8_000_000, "trace exceeds audit byte limit")
    raw = args.trace.read_bytes()
    require(len(raw) <= 8_000_000, "trace exceeds audit byte limit")
    identity = hashlib.sha256(raw).hexdigest()
    require(identity == args.expected_trace_sha256, "external trace identity mismatch")
    trace = json.loads(raw, object_pairs_hook=no_duplicates,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON literal")))
    require(trace["schema"] == SCHEMA, "trace schema mismatch")
    parameters, config, constants = load_parameters(trace)
    candidate, reference = path_tensors(trace["candidate"]), path_tensors(trace["reference"])
    initial = verify_native(trace["native"], candidate)
    result = validate_contracts(trace, parameters, config, constants, candidate, reference, initial)
    result.update(schema="hepta.hcsn.numerical-contract.check.v1", trace_sha256=identity,
                  trace_bytes=len(raw), interval_fractional_bits=BITS,
                  checked_completed_native_calls=len(trace["native"]["calls"]),
                  checked_transitions=len(trace["native"]["transitions"]),
                  new_native_calls_by_checker=0, new_model_calls_by_checker=0, training_steps=0,
                  future_input_contract_established=False, task_improvement_established=False,
                  elapsed_ns=time.perf_counter_ns()-started, python=sys.version, platform=platform.platform(),
                  checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  interval_core_sha256=hashlib.sha256(Path(__file__).with_name("interval_core.py").read_bytes()).hexdigest())
    payload = (json.dumps(result, ensure_ascii=False, indent=2)+"\n").encode()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=args.output.parent, prefix=".numerical-contract-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, args.output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(json.dumps(dict(status=result["status"], result_bytes=len(payload),
                          result_sha256=hashlib.sha256(payload).hexdigest(), elapsed_ns=result["elapsed_ns"],
                          unresolved=len(result["unresolved"]))))
    return 0 if not result["unresolved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
