"""Exact source-only norm envelope for one original4324 analytic-row family."""
import time
CPU0, WALL0 = time.process_time(), time.monotonic()
from fractions import Fraction as F
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import traceback

U = F(1, 1 << 53)
HALF_SUBNORMAL = F(1, 1 << 1075)
BETA_LIMIT = F(1, 8)
MAX_INPUT_BYTES = 2 * 1024 * 1024
MAX_FINITE_BITS = 0x7FEFFFFFFFFFFFFF

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_object(items):
    value = {}
    for key, item in items:
        require(key not in value, "duplicate JSON key")
        value[key] = item
    return value

def parse(raw):
    def reject(value):
        raise ValueError("nonfinite JSON number: " + value)
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject)

def checked_read(path, limit=MAX_INPUT_BYTES):
    require(path.is_absolute(), "absolute file path required")
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "regular bounded input")
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            raw = handle.read(limit + 1)
        after = os.fstat(descriptor)
        visible = os.stat(path, follow_symlinks=False)
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
                                   value.st_ctime_ns, value.st_nlink)
        require(identity(before) == identity(after) == identity(visible), "input identity changed")
        require(len(raw) == before.st_size and len(raw) <= limit, "bounded full input read")
        return raw, {"bytes":len(raw), "sha256":sha(raw)}
    finally:
        os.close(descriptor)

def dump(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(descriptor)
    finally:
        os.close(descriptor)
    require(path.read_bytes() == raw, "artifact readback mismatch")
    return {"bytes":len(raw), "sha256":sha(raw)}

def budget(protocol):
    resources = protocol["resources"]
    require(time.process_time() - CPU0 <= resources["CPU_seconds"], "normscreen CPU budget")
    require(time.monotonic() - WALL0 <= resources["wall_seconds"], "normscreen wall budget")

def word(value):
    return struct.pack("<d", value)

def squared(values):
    return sum((value * value for value in values), F(0))

def float_at(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]

def ceil_sqrt(value):
    """Smallest finite nonnegative F64 whose exact square encloses value."""
    require(value >= 0, "nonnegative exact square")
    require(F(float_at(MAX_FINITE_BITS)) ** 2 >= value, "square root needs overflow")
    low, high = 0, MAX_FINITE_BITS
    while low < high:
        mid = (low + high) // 2
        if F(float_at(mid)) ** 2 >= value:
            high = mid
        else:
            low = mid + 1
    answer = float_at(low)
    require(F(answer) ** 2 >= value, "sqrt upper certificate")
    require(low == 0 or F(float_at(low - 1)) ** 2 < value, "sqrt minimality certificate")
    return {"value":answer, "f64_le_hex":word(answer).hex(),
            "squared_target_exact":str(value),
            "exact_upper_verified":True, "previous_float_too_small":True}

def flatten(network):
    require(set(network) == {"w1", "b1", "w2", "b2"}, "network key set")
    require(len(network["w1"]) == len(network["b1"]) == 48, "body rows")
    require(all(len(row) == 85 for row in network["w1"]), "body columns")
    require(len(network["w2"]) == len(network["b2"]) == 4, "readout rows")
    require(all(len(row) == 48 for row in network["w2"]), "readout columns")
    raw = ([x for row in network["w1"] for x in row] + network["b1"]
           + [x for row in network["w2"] for x in row] + network["b2"])
    require(all(type(value) in (int, float) for value in raw), "numeric parameter type")
    values = [float(value) for value in raw]
    require(len(values) == 4324 and all(math.isfinite(x) and abs(x) <= 1e6 for x in values),
            "finite native original4324 admission bounds")
    return values

def run(root, expected_seal):
    require(sys.flags.optimize == 0, "Python optimization mode is not admitted")
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and struct.calcsize("d") == 8, "binary64 Python float required")
    libc = ctypes.CDLL(None)
    libc.fegetround.restype = ctypes.c_int
    rounding_mode = libc.fegetround()
    require(rounding_mode == 0, "nearest-even mode required for signed-zero count")
    seal_raw, seal_pin = checked_read(root / "SOURCE_SEAL.json")
    require(seal_pin["sha256"] == expected_seal, "source seal identity")
    seal = parse(seal_raw)
    captured, source_pins = {}, {}
    for name, expected in seal["files"].items():
        require(Path(name).name == name, "flat sealed normscreen source")
        data, pin = checked_read(root / name)
        require(pin == {"bytes":expected["bytes"], "sha256":expected["sha256"]},
                "sealed source pin: " + name)
        captured[name], source_pins[name] = data, pin
    require("normscreen.py" in captured and "PROTOCOL.json" in captured, "required sealed sources")
    interpreter_path = Path(sys.executable).resolve(strict=True)
    interpreter_raw, interpreter_pin = checked_read(interpreter_path, 128*1024*1024)
    require(str(interpreter_path) == seal["python"]["resolved_path"]
            and interpreter_pin == seal["python"]["file"]
            and sys.version == seal["python"]["version"], "sealed Python implementation")
    require(Path(__file__).resolve() == (root / "normscreen.py").resolve(), "executed source path")
    protocol = parse(captured["PROTOCOL.json"])
    require(protocol["schema"] == "hepta.original4324.single-row-normscreen.v1", "protocol schema")
    require(protocol["kappa"] == 2 and protocol["belief_scale"] == 2
            and protocol["beta_limit_exact"] == "1/8", "fixed coefficient family")
    require(protocol["execution_permission"] == "SOURCE_FROZEN_ZERO_FORWARD_AUDIT",
            "design template cannot execute")
    out = root / "execution_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    phase, row_count, sqrt_count = "input_admission", 0, 0
    try:
        dump(out / "INTENT.json", {
            "source_seal_sha256":expected_seal, "source_commit":seal["git_commit"],
            "new_neural_calls":0, "DP_calls":0, "LP_MILP_calls":0,
            "candidate_checkpoints_created":0, "fixed_rows_to_bound":48,
            "neural_dependency_policy":"No model execution is authorized by this source-only result."
        })
        checkpoint_path = Path(protocol["checkpoint_path"])
        base_path = Path(protocol["base_path"])
        checkpoint_raw, checkpoint_pin = checked_read(checkpoint_path)
        base_raw, base_pin = checked_read(base_path)
        require(checkpoint_pin["sha256"] == protocol["checkpoint_sha256"], "checkpoint pin")
        require(base_pin["sha256"] == protocol["base_sha256"], "base overlay pin")
        checkpoint = parse(checkpoint_raw)
        network = checkpoint["network"]
        values = flatten(network)
        payload = struct.pack("<4324d", *values)
        require(len(base_raw) >= 8, "container prefix")
        header_length = struct.unpack("<Q", base_raw[:8])[0]
        require(0 < header_length <= len(base_raw) - 8, "container header extent")
        header = parse(base_raw[8:8 + header_length])
        require(set(header) == {"__metadata__", "network.f64"}, "container tensor set")
        require(header["network.f64"] == {"dtype":"F64", "shape":[4324],
                                         "data_offsets":[0,34592]}, "container layout")
        require(header["__metadata__"] == {
            "schema":"hepta.fit53.lossless-network-overlay.v1",
            "original_checkpoint_json":checkpoint_raw.decode(),
            "original_checkpoint_sha256":checkpoint_pin["sha256"]}, "container metadata")
        require(base_raw[8 + header_length:] == payload, "all4324 payload words")
        w1 = [[F(values[85*j+i]) for i in range(85)] for j in range(48)]
        b1 = [F(x) for x in values[4080:4128]]
        qweights = [[F(values[4128+48*i+j]) for j in range(48)] for i in range(3)]
        belief = [F(x) for x in values[4272:4320]]
        qbias = [F(x) for x in values[4320:4323]]
        belief_bias = F(values[4323])
        body_norm_squared = squared([x for row in w1 for x in row] + b1)
        belief_norm_squared = squared(belief + [belief_bias])
        q_norm_squared = squared([x for row in qweights for x in row] + qbias)
        require(min(body_norm_squared, belief_norm_squared, q_norm_squared) > 0,
                "relative norm denominators must be nonzero")
        historical_radius_squared = q_norm_squared / 4
        bias_errors = [U*(abs(value)+BETA_LIMIT)+HALF_SUBNORMAL for value in qbias]
        displacement = [BETA_LIMIT + error for error in bias_errors]
        q_delta_squared_bound = squared(displacement)
        for value, delta in zip(qbias, displacement):
            require(abs(value)+delta <= 1000000, "entire bias box must fit native parameter cap")
        phase = "exact48_row_envelopes"
        rows = []
        for j in range(48):
            budget(protocol)
            new_body = [F(0)] * 85
            new_body[83] = F(2)
            body_delta_squared = squared([a-b for a,b in zip(new_body,w1[j])] + [F(-1)-b1[j]])
            new_belief = [F(0)] * 48
            new_belief[j] = F(2)
            belief_delta_squared = squared([a-b for a,b in zip(new_belief,belief)] + [-belief_bias])
            direct = body_delta_squared + belief_delta_squared
            constant = squared(w1[j]) + b1[j]**2 + belief_norm_squared
            formula = constant + 9 + 2*b1[j] - 4*w1[j][83] - 4*belief[j]
            require(formula == direct, "independent D_j exact identity")
            old_body = values[85*j:85*(j+1)] + [values[4080+j]]
            new_body_words = [float(x) for x in new_body] + [-1.]
            old_belief = values[4272:4320] + [values[4323]]
            new_belief_words = [float(x) for x in new_belief] + [0.]
            changed_body = sum(word(a) != word(b) for a,b in zip(old_body,new_body_words))
            changed_belief = sum(word(a) != word(b) for a,b in zip(old_belief,new_belief_words))
            # Beta=0 still uses RN(old_bias + +0); a negative-zero word may change.
            zero_bias = [x + 0. for x in values[4320:4323]]
            require(all(F(a)-F(b) == 0 for a,b in zip(zero_bias,values[4320:4323])),
                    "beta-zero numeric Q bias identity")
            changed_zero_bias = sum(word(a) != word(b) for a,b in zip(zero_bias,values[4320:4323]))
            rows.append({
                "row":j, "body_delta_squared_exact":str(body_delta_squared),
                "belief_delta_squared_exact":str(belief_delta_squared),
                "D_j_beta_zero_squared_exact":str(direct), "formula_equal":True,
                "family_joint_squared_upper_exact":str(direct+q_delta_squared_bound),
                "body_relative_squared_exact":str(body_delta_squared/body_norm_squared),
                "belief_relative_squared_exact":str(belief_delta_squared/belief_norm_squared),
                "historical_Q147_radius_beta_zero_pass":direct <= historical_radius_squared,
                "changed_body_words":changed_body, "changed_belief_words":changed_belief,
                "changed_Q_bias_words_at_beta_zero":changed_zero_bias,
                "changed_words_at_beta_zero":changed_body+changed_belief+changed_zero_bias,
                "changed_words_entire_beta_box_upper":changed_body+changed_belief+3})
            require(rows[-1]["changed_words_entire_beta_box_upper"] <= 138,
                    "fixed support bound")
            row_count += 1
        phase = "minimal_upward_binary64_envelopes"
        joint_squared = max(F(row["family_joint_squared_upper_exact"]) for row in rows)
        envelopes = {
            "joint_absolute":ceil_sqrt(joint_squared),
            "body_relative":ceil_sqrt(max(F(row["body_relative_squared_exact"]) for row in rows)),
            "belief_relative":ceil_sqrt(max(F(row["belief_relative_squared_exact"]) for row in rows)),
            "Q_relative":ceil_sqrt(q_delta_squared_bound/q_norm_squared)}
        sqrt_count = len(envelopes)
        private = {
            "rows":rows, "envelopes":envelopes,
            "old_norm_squared_exact":{"body":str(body_norm_squared),"Belief":str(belief_norm_squared),
                                      "Q147":str(q_norm_squared)},
            "historical_Q147_radius_squared_exact":str(historical_radius_squared),
            "actual_serialized_Q_bias_displacement_enclosure_exact":[str(x) for x in displacement],
            "Q_bias_squared_displacement_bound_exact":str(q_delta_squared_bound),
            "beta_limit_exact":str(BETA_LIMIT),"rounding_unit_exact":str(U),
            "half_min_subnormal_exact":str(HALF_SUBNORMAL),
            "coordinate_norm_scope":"This radius bounds this frozen family; it is not coordinate-invariant or a global model quality criterion."
        }
        private_pin = dump(out / "NORMS.private.json", private)
        input_pin = dump(out / "INPUT_HASHES.json", {
            "checkpoint":checkpoint_pin,"base_overlay":base_pin,"source_seal":seal_pin,
            "source_files":source_pins,"checkpoint_path":str(checkpoint_path),"base_path":str(base_path),
            "python":{"resolved_path":str(interpreter_path),"file":interpreter_pin,"version":sys.version},
            "fegetround":rounding_mode})
        require(checked_read(interpreter_path, 128*1024*1024)[0] == interpreter_raw, "Python final bytes")
        require(libc.fegetround() == rounding_mode, "rounding mode changed")
        require(checked_read(checkpoint_path)[0] == checkpoint_raw, "checkpoint final bytes")
        require(checked_read(base_path)[0] == base_raw, "base final bytes")
        require(checked_read(root / "SOURCE_SEAL.json")[0] == seal_raw, "source seal final bytes")
        require(all(checked_read(root/name)[0] == data for name,data in captured.items()),
                "source final bytes")
        budget(protocol)
        result = {
            "schema":"hepta.original4324.single-row-normscreen.result.v1",
            "status":"EXACT_SOURCE_ONLY_ENVELOPE_COMPLETE",
            "source_seal_sha256":expected_seal,"source_commit":seal["git_commit"],
            "checkpoint_sha256":checkpoint_pin["sha256"],"base_sha256":base_pin["sha256"],
            "rows_bounded":row_count,"independent_norm_formula_equalities":row_count,
            "minimal_upward_sqrt_certificates":sqrt_count,"family_envelopes":envelopes,
            "changed_words_max":max(row["changed_words_entire_beta_box_upper"] for row in rows),
            "historical_Q147_radius_beta_zero_pass_count":sum(
                row["historical_Q147_radius_beta_zero_pass"] for row in rows),
            "historical_radius_is_not_the_cross_layer_admission_rule":True,
            "row_selected":None,"beta_selected":None,"candidate_checkpoints_created":0,
            "new_neural_calls":0,"new_worlds":0,"gradient_steps":0,"DP_calls":0,
            "LP_MILP_calls":0,"all_state_noninferiority_established":False,
            "fresh512_accessed":False,"final1024_accessed":False,"NDU_status":"Unpriced",
            "private_certificate":private_pin,"input_manifest":input_pin,
            "original_bytes_preserved":True,
            "CPU_seconds_before_result_serialization":time.process_time()-CPU0,
            "wall_seconds_before_result_serialization":time.monotonic()-WALL0,
            "timing_scope":"From immediately after import time; includes all remaining stdlib imports and input/exact arithmetic/output checks. Outer receipt includes interpreter startup."
        }
        require(sum(path.stat().st_size for path in out.iterdir())
                <= protocol["resources"]["max_output_bytes"]-65536, "normscreen output budget")
        pin = dump(out / "RESULT.json", result)
        dump(out / "COMPLETE.json", {"result":pin,"status":result["status"]})
        print(json.dumps({"result":pin,"status":result["status"],"rows_bounded":row_count,
                          "new_neural_calls":0}, allow_nan=False))
    except BaseException:
        dump(out / "FAILURE.json", {
            "phase":phase,"error":traceback.format_exc(),"rows_completed":row_count,
            "sqrt_certificates_completed":sqrt_count,"new_neural_calls":0,
            "candidate_checkpoints_created":0,"CPU_seconds":time.process_time()-CPU0,
            "wall_seconds":time.monotonic()-WALL0})
        raise

if __name__ == "__main__":
    require(len(sys.argv) == 3, "normscreen.py ABSOLUTE_ROOT EXPECTED_SOURCE_SEAL_SHA256")
    run(Path(sys.argv[1]).resolve(), sys.argv[2])
