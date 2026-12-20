"""Read-only algebraic replay of the already-produced 2288-row certificate.

Uses only Python standard library; performs no optimization, model evaluation,
parameter selection, or new sampling. This checks the certificate algebra and
its frozen inputs. The necessary-outer derivation and original Actor arithmetic
contract remain separately reviewed assumptions, not inferred from LP status.
"""
import argparse
import ast
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
import zipfile

START = time.monotonic()
CPU = time.process_time()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def frac(value):
    need(set(value) == {"numerator", "denominator"}, "rational schema")
    return F(int(value["numerator"]), int(value["denominator"]))


def f64_npz(path, member, expected_shape):
    with zipfile.ZipFile(path) as z:
        need(z.namelist().count(member + ".npy") == 1, "unique NPY member")
        raw = z.read(member + ".npy")
    stream = io.BytesIO(raw)
    need(stream.read(6) == b"\x93NUMPY", "NPY magic")
    version = stream.read(2)
    need(version in (b"\x01\x00", b"\x02\x00"), "NPY version")
    size = struct.unpack("<H" if version == b"\x01\x00" else "<I",
                         stream.read(2 if version == b"\x01\x00" else 4))[0]
    header = ast.literal_eval(stream.read(size).decode("latin1"))
    need(header == {"descr": "<f8", "fortran_order": False,
                    "shape": expected_shape}, "exact F64 NPY header")
    payload = stream.read()
    need(len(payload) == 8 * math.prod(expected_shape), "NPY payload length")
    values = [x[0] for x in struct.iter_unpack("<d", payload)]
    need(all(math.isfinite(x) for x in values), "finite stored data")
    return values


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("protocol", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--combined", type=Path)
args = parser.parse_args()
protocol_bytes = args.protocol.read_bytes()
need(hashlib.sha256(protocol_bytes).hexdigest() ==
     "c88b06f642de95dca7486c531d890c0ad1b750543e0c06552259e9ce7743f77e",
     "exact reviewed protocol")
protocol = json.loads(protocol_bytes)
combined = args.combined or Path(protocol["inputs"]["combined2288"]["path"])
pin = protocol["inputs"]["combined2288"]
combined_bytes = combined.read_bytes()
need(len(combined_bytes) == pin["bytes"] and
     hashlib.sha256(combined_bytes).hexdigest() == pin["sha256"],
     "frozen combined 2288 input")
manifest = json.loads((args.output / "OUTPUT_MANIFEST.json").read_text())
for entry in manifest["files"]:
    raw = (args.output / entry["path"]).read_bytes()
    need(len(raw) == entry["bytes"] and
         hashlib.sha256(raw).hexdigest() == entry["sha256"],
         "output manifest: " + entry["path"])

system = json.loads(gzip.decompress((args.output /
    "EXACT_NECESSARY_OUTER_SYSTEM.json.gz").read_bytes()))
cert = json.loads((args.output / "EXACT_SEPARATION_CERTIFICATE.json").read_text())
result = json.loads((args.output / "RESULT.json").read_text())
need(len(system["rows"]) == 5760 and len(system["fixed_terminal_rows"]) == 1822,
     "frozen comparison counts")
need(all(row[4] == 1 for row in system["fixed_terminal_rows"]),
     "saved fixed comparisons passed")
hidden = f64_npz(combined, "hidden49", (2288, 49))
marginals = f64_npz(args.output / "RAW_INEQUALITY_MARGINALS.npz",
                    "marginals", (5760,))
nonnegative = [max(F(0), -F.from_float(x)) for x in marginals]
maximum = max(nonnegative)
need(maximum > 0 and maximum == frac(cert["normalization_positive_maximum"]),
     "original multiplier normalization")
weights = [x / maximum for x in nonnegative]
positive = [i for i, x in enumerate(weights) if x > 0]
need(positive == cert["positive_indices"] and len(positive) == 99,
     "original positive support")
need([weights[i] for i in positive] == [frac(x) for x in cert["positive_weights"]],
     "no modified/search multipliers")
normal = [F(0)] * 147
weighted_rhs = F(0)
positions = []
for index in positive:
    row = system["rows"][index]
    need(row["row"] == index, "stable comparison row")
    position = row["position"]
    need(0 <= position < 2288, "state position")
    positions.append(position)
    h = [F.from_float(x) for x in hidden[position * 49:(position + 1) * 49]]
    need(h[-1] == 1, "exact bias coordinate")
    weighted_rhs += weights[index] * frac(row["rhs_for_A_times_Q_minus_R"])
    for sign, action in ((1, row["winner"]), (-1, row["competitor"])):
        if action in (1, 2, 3):
            for j, x in enumerate(h):
                normal[(action - 1) * 49 + j] += sign * weights[index] * x
need(normal == [frac(x) for x in cert["summed_normal"]], "exact summed normal")
need(weighted_rhs == frac(cert["weighted_required_rhs"]), "exact weighted RHS")
normal2 = sum((x * x for x in normal), F(0))
need(normal2 == frac(cert["summed_normal_norm_squared"]), "exact normal norm")
rho2 = frac(system["remaining_Q_radius_squared"])
need(rho2 == frac(cert["remaining_Q_radius_squared"]) and
     rho2 + frac(system["fixed_B_distance_squared"]) == 16,
     "original full 196-coordinate radius accounting")
support = frac(cert["ball_support_upper"])
need(support >= 0 and support * support >= rho2 * normal2,
     "exact outward ball support, no numerical square root")
separation = weighted_rhs - support
need(separation > 0 and separation == frac(cert["exact_separation_margin"])
     == frac(result["exact_separation_margin"]), "positive exact separation")
need(result["infeasibility_proved"] is True and
     cert["fixed_labels_F32_original_radius_infeasible_proved"] is True,
     "claim agrees with algebra")
need(result["counts"]["new_LP_solver_calls"] == 1 and
     result["counts"]["completed_LP_returns"] == 1,
     "one original LP record")
print(json.dumps({
    "schema": "closed2288-independent-certificate-algebra-replay.v1",
    "status": "EXACT_ALGEBRA_PASS",
    "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
    "verified_output_files": len(manifest["files"]),
    "exact_positive_multipliers": len(positive),
    "unique_contributing_states": len(set(positions)),
    "contributing_design_states": len({p for p in positions if p < 1387}),
    "contributing_fresh_states": len({p for p in positions if p >= 1387}),
    "contributing_new16_state_positions": sorted({p for p in positions if p >= 2272}),
    "contributing_relabelled_old_root_positions": sorted({p for p in positions if p in (1599, 2043)}),
    "exact_separation_margin": cert["exact_separation_margin"],
    "new_solver_calls": 0,
    "new_model_forward_or_backward": 0,
    "new_candidate_or_parameter_write": 0,
    "scope": "Certificate algebra and frozen file identities only; necessary-outer derivation and original Actor arithmetic contract are separate reviewed assumptions.",
    "CPU_seconds": time.process_time() - CPU,
    "wall_seconds": time.monotonic() - START,
}, sort_keys=True, indent=2))
