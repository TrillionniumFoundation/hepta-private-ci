"""Exact source-constant/comparison-system checks; no model execution.

Illustrative norm caps are hypotheses, not measured weights. Only the
SHA-pinned, reviewed _constants function is evaluated without importing Torch.
"""
import argparse
import ast
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import time

MODEL = "tools/hcsn/direct_stem_20261227/upstream/model.py"
CONFIG = "tools/hcsn/direct_stem_20261227/upstream/config.py"
PINS = {
    MODEL: "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    CONFIG: "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
}
SCALE = 1 << 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_pinned(root):
    result, identities = {}, []
    for relative, expected in PINS.items():
        raw = (root / relative).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        require(digest == expected, "source identity mismatch: " + relative)
        result[relative] = ast.parse(raw.decode())
        identities.append(dict(path=relative, bytes=len(raw), sha256=digest,
            git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()))
    return result, identities


def source_constants(model_ast, final_conversion):
    definitions = [node for node in model_ast.body
        if isinstance(node, ast.FunctionDef) and node.name == "_constants"]
    require(len(definitions) == 1, "unique reviewed constant function required")
    module = ast.Module(body=definitions, type_ignores=[])
    environment = {"__builtins__": {}, "Fraction": F, "float": final_conversion}
    exec(compile(module, "<SHA-pinned constant function>", "exec"), environment)
    return environment["_constants"]()


def field(b, ready, call, put, hit):
    return (-F(3, 4)*b+(9*call+27*put)/64+F(3, 16)*hit*ready,
            F(1, 2)-(F(1, 2)+hit)*ready)


def exact_source_checks(source):
    exact = source_constants(source[MODEL], lambda x: x)
    require(exact == (F(469, 2474), F(2944, 11133), F(640, 3711)),
            "rational source constants changed")
    stored = tuple(F.from_float(x) for x in source_constants(source[MODEL], float))
    caps = (F(1, 5), F(27, 100), F(9, 50))
    require(all(0 <= value <= cap for value, cap in zip(stored, caps)),
            "stored source constant exceeds proof cap")
    call_cap = F(5, 2)*caps[0]+7*caps[1]+2*caps[2]
    require(call_cap == F(11, 4), "call derivative cap")
    put_cap, hit_cap = F(9, 8), F(3, 4)
    forcing_b = F(3, 4)*((3*call_cap+9*put_cap)/16+hit_cap/4)
    require(forcing_b == F(513, 512) and forcing_b >= hit_cap, "forcing algebra")
    inward = []
    for fixed_b, (ready, call, put, hit) in product((F(0), F(1)),
            product((F(0), F(1)), repeat=4)):
        velocity = field(fixed_b, ready, call, put, hit)[0]
        require(velocity >= 0 if fixed_b == 0 else velocity <= 0,
                "boundary face points outward")
        inward.append(velocity)
    for fixed_ready, hit in product((F(0), F(1)), repeat=2):
        velocity = field(F(0), fixed_ready, F(0), F(0), hit)[1]
        require(velocity >= 0 if fixed_ready == 0 else velocity <= 0,
                "ready face points outward")
        inward.append(velocity)
    row_bounds = [max(-F(3, 4)+F(3, 16)*hit, -F(1, 2)-hit)
                  for hit in (F(0), F(1))]
    require(max(row_bounds) == -F(1, 2), "uniform logarithmic norm")
    ideal_gap_cap = F(1, 9999)
    require(F.from_float(1e-4) < ideal_gap_cap < 1, "illustrative ideal-gap cap")
    series_cap = ideal_gap_cap**4/(320*(1-ideal_gap_cap))
    require(0 < series_cap < F(1, SCALE), "series remainder scale")
    return dict(source_constant_exact_ratios=list(map(str, exact)),
        source_constant_stored_binary64=list(map(str, stored)),
        source_constant_upper_bounds=list(map(str, caps)),
        call_derivative_cap=str(call_cap), put_derivative_cap=str(put_cap),
        hit_derivative_cap=str(hit_cap), drive_forcing_cap=str(forcing_b),
        inward_face_vertex_checks=len(inward),
        logarithmic_norm_endpoint_bounds=list(map(str, row_bounds)),
        uniform_logarithmic_norm_upper="-1/2",
        illustrative_ideal_gap_cap=str(ideal_gap_cap),
        series_b_row_cap_assuming_this_ideal_gap_and_duration_at_most_one=str(series_cap),
        actual_rounded_gap_defect_qualified=False,
        series_scope="Conditional ideal-gap illustration only. Bounding the stored near threshold does not establish this ideal-gap hypothesis for an actual floating implementation.",
        vertex_to_continuum_step="Analytic multiaffine/affine extrema argument in THEOREM_ZH; no numerical sampling.")


def illustrative_envelope():
    # Declared mathematical hypotheses, not reconstructed model parameters.
    width, tokens, layers = 16, 32, 2
    tau_min, tau_max, rms_inverse_upper = F(1, 20), F(1), F(1001)
    require(F.from_float(.05) >= tau_min, "default duration lower bound")
    require(F.from_float(1e-6)*rms_inverse_upper**2 >= 1,
            "default RMS inverse-root upper bound")
    K, q = F(513, 512), 1/(1+tau_min/2)
    duration_gain = (tau_max-tau_min)/4
    drive_gain = K*min(tau_max, F(2))
    D = T = G = O = rho = F(1)
    L = (drive_gain*D+duration_gain*T)*rms_inverse_upper
    C, H = 1+F(15, 16)*rho*O*G*rms_inverse_upper, 6*rho*O*4
    xs, records = [F(0)]*tokens, []
    for layer in range(layers):
        state_error, output = F(1, SCALE), []
        for input_error in xs:
            state_error = min(F(1), q*state_error+L*input_error+F(4, SCALE))
            output.append(min(C*input_error+H*state_error, input_error+H))
        maximum = max(output)
        records.append(dict(layer=layer, max_hidden_bound_exact=str(maximum),
            max_hidden_bound_display=float(maximum),
            per_token_bound_exact=list(map(str, output))))
        xs = output
    return dict(type="deterministic comparison-system illustration",
        model_weight_norms_measured=False, model_parameters_reconstructed=False,
        native_calls=0, model_forward_calls=0, training_steps=0,
        assumed_width=width, tokens=tokens, layers=layers,
        assumed_drive_time_gate_out_norm_caps="1", assumed_residual_scale="1",
        shared_input_projection_error="0", assumed_initial_state_error="1/16777216",
        assumed_only_defect="4/16777216 per state step; other arithmetic defects zero as a hypothetical contract",
        q_upper=str(q), rms_inverse_upper=str(rms_inverse_upper),
        drive_gain_upper=str(drive_gain), duration_gain=str(duration_gain),
        input_state_gain=str(L), residual_input_gain=str(C), state_output_gain=str(H),
        layers_result=records,
        interpretation="The second-layer bound is too loose to establish small logit error or argmax preservation. These norm caps and zero arithmetic defects were not established for any previous model run.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    source, identities = read_pinned(args.source_root)
    report = dict(schema="hepta.hcsn.multilayer.exact-checks.v1", status="passed",
        source_identities=identities, exact_checks=exact_source_checks(source),
        illustration=illustrative_envelope(),
        mathematical_proof="THEOREM_ZH.md, independently reviewed separately",
        scope="Source constants, finite multilinear vertices and exact rational envelope evaluation; not a formal verifier for the full analytic proof.",
        method_sha256=hashlib.sha256(Path(__file__).with_name("THEOREM_ZH.md").read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        model_execution_performed=False, native_execution_performed=False,
        floating_arithmetic_defects_qualified=False, task_quality_claimed=False,
        rsi_established=False, python=sys.version, platform=platform.platform(),
        elapsed_ns=time.perf_counter_ns()-started)
    raw = (json.dumps(report, ensure_ascii=False, indent=2)+"\n").encode()
    # Publish complete bytes without replacing an existing result. This is not
    # a claim about directory durability after a sudden loss of power.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=args.output.parent,
                prefix=".exact-checks-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, args.output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(json.dumps(dict(status=report["status"], result_bytes=len(raw),
        result_sha256=hashlib.sha256(raw).hexdigest(), elapsed_ns=report["elapsed_ns"],
        vertex_checks=report["exact_checks"]["inward_face_vertex_checks"])))


if __name__ == "__main__":
    main()
