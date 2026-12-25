"""Verify the saved exact contradiction from its complete archive; execute no archived code."""
from pathlib import Path
from fractions import Fraction
import argparse, ast, gzip, hashlib, io, json, math, resource, struct, sys, time, zipfile

resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
sys.set_int_max_str_digits(20000)
start = time.monotonic()
cpu = time.process_time()
root = Path(__file__).resolve().parent
def require(condition, message):
    if not condition:
        raise ValueError(message)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def rational(value):
    require(set(value) == {"numerator", "denominator"}, "rational fields")
    n, d = int(value["numerator"]), int(value["denominator"])
    require(d > 0, "positive denominator")
    result = Fraction(n, d)
    require(result.numerator == n and result.denominator == d, "reduced fraction")
    return result
def encode(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
def pinned(path, size, digest):
    path = Path(path)
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(tuple(getattr(before, x) for x in fields) == tuple(getattr(after, x) for x in fields), "stable original")
    require(len(raw) == size and sha(raw) == digest, "complete original bytes")
    return raw
def npy(z, name, dtype, shape, width):
    raw = z.read(name + ".npy")
    require(raw[:6] == b"\x93NUMPY", "NPY magic")
    version = raw[6:8]
    require(version in (b"\x01\x00", b"\x02\x00", b"\x03\x00"), "NPY version")
    prefix = 10 if version == b"\x01\x00" else 12
    extent = int.from_bytes(raw[8:prefix], "little")
    header = ast.literal_eval(raw[prefix:prefix+extent].decode("utf-8" if version == b"\x03\x00" else "latin1"))
    require(header == {"descr": dtype, "fortran_order": False, "shape": shape}, "NPY exact schema")
    payload = raw[prefix+extent:]
    require(len(payload) == math.prod(shape)*width, "NPY exact extent")
    return payload
def exact_float(raw, index):
    value = struct.unpack_from("<d", raw, index*8)[0]
    require(math.isfinite(value), "finite original binary64")
    return Fraction(*value.as_integer_ratio())

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--archive", required=True, type=Path,
                    help="the exact Complete_Evidence private ZIP saved in Library")
args = parser.parse_args()
archive_sha = "8d0b39ff96085c231551791bdf4e79c4c8bea6eea4a39a25d727836105d9350c"
archive_raw = pinned(args.archive, 1713055, archive_sha)
with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
    names = archive.namelist()
    require(len(names) == len(set(names)) == 39, "complete unique archive members")
    def member(name, size, digest):
        raw = archive.read(name)
        require(len(raw) == size and sha(raw) == digest, "pinned archive member: " + name)
        return raw
    protocol = json.loads(member("case/PROTOCOL_FROZEN.json", 3605,
        "d8d2cfa7aeb28cc23d28fad5c83f9b9f81177bd1cb1aa7b5b5601ced1a55c9c0"))
    raw_result = member("case/local_execution/RESULT.json", 90474,
        "d203c7664c375325e35cb15b2858e7cdf7e4faf62bf057aa64d2e5f5de4c4803")
    result = json.loads(raw_result)
    original_members = {
        "certificate": "original_inputs/certificate/EXACT_SEPARATION_CERTIFICATE.json",
        "combined2241": "original_inputs/combined2241/COMBINED2241_PROTECTED_INPUTS.private.npz",
        "outer": "original_inputs/outer/EXACT_NECESSARY_OUTER_SYSTEM.json.gz",
    }
    require(set(original_members) == set(protocol["source_pins"]), "complete original input mapping")
    originals = {key: member(original_members[key], row["bytes"], row["sha256"])
                 for key, row in protocol["source_pins"].items()}
certificate = json.loads(originals["certificate"])
outer = json.loads(gzip.decompress(originals["outer"]))
indices = certificate["positive_indices"]
require(indices == protocol["original_comparison_indices"] and len(indices) == 50, "original support")
weights = list(map(rational, result["lambda_prime"]))
require(len(weights) == 50 and all(value > 0 for value in weights), "strictly positive nonzero combination")
require(result["rank"] == 49 and result["pivot_columns"] == list(range(49)) and result["free_columns"] == [49], "reported pivot/free identity")
require(weights[49] == rational(certificate["positive_weights"][49]), "unchanged original free variable")
with zipfile.ZipFile(io.BytesIO(originals["combined2241"])) as z:
    hidden = npy(z, "hidden49", "<f8", (2241,49), 8)
    scores = npy(z, "BP4_q", "<f8", (2241,6), 8)
    labels = npy(z, "desired_actions", "|u1", (2241,), 1)
    masks = npy(z, "masks", "|b1", (2241,6), 1)
normal = [Fraction(0) for _ in range(49)]
ideal = Fraction(0)
radius_four = Fraction(0)
for ordinal, index in enumerate(indices):
    row = outer["rows"][index]
    require(row["row"] == index, "original comparison index")
    position = row["position"]
    winner, competitor = row["winner"], row["competitor"]
    require(winner == labels[position] and masks[6*position+winner] and masks[6*position+competitor], "actual original label and legal mask")
    require((winner == 1 and competitor in (4,5)) or (competitor == 1 and winner in (4,5)), "WAIT versus fixed terminal")
    sign = 1 if winner == 1 else -1
    terminal = competitor if sign == 1 else winner
    require(row["editable_action_count"] == 1 and row["strict_relaxed_to_weak"] == (competitor < winner), "original action semantics")
    for j in range(49):
        normal[j] += weights[ordinal]*sign*exact_float(hidden,49*position+j)
    ideal += weights[ordinal]*sign*exact_float(scores,6*position+terminal)
    radius_four += weights[ordinal]*rational(row["rhs_for_A_times_Q_minus_R"])
require(all(value == 0 for value in normal), "49 original unscaled exact zero residuals")
require(all(rational(value) == 0 for value in result["all_49_scaled_residuals"]), "reported scaled residuals")
require(ideal > 0 and radius_four > 0, "both exact positive contradictions")
require(ideal == rational(result["weighted_ideal_saved_terminal_rhs"]) and radius_four == rational(result["weighted_original_R4_outer_rhs"]), "independent original-source gap equality")
out = {
    "schema": "hepta.portable.original-input-nullspace-verification.v1",
    "archive_sha256": archive_sha, "archive_bytes": len(archive_raw),
    "archive_members": 39, "archived_source_executed": False,
    "passed": True, "verifier_sha256": sha(Path(__file__).read_bytes()),
    "result_sha256": sha(raw_result), "complete_original_input_pins": protocol["source_pins"],
    "original_support_rows": indices, "strictly_positive_multipliers": 50,
    "all_49_original_unscaled_residuals_zero": True,
    "weighted_ideal_saved_terminal_rhs": encode(ideal),
    "weighted_original_R4_outer_rhs": encode(radius_four),
    "ideal_gap_display_only": float(ideal), "R4_gap_display_only": float(radius_four),
    "minimum_multiplier_display_only": float(min(weights)),
    "independent_decoder": "struct binary64 followed by exact as_integer_ratio, not solver bit decoder",
    "exact_eliminations": 0, "new_linear_system_solves": 0, "LP": 0, "Actor": 0, "DP": 0,
    "new_weights": 0, "rank_independently_recomputed": False,
    "proof_requires_rank_claim": False,
    "scope": "Fixed old labels, original hidden49, saved terminal constants: ideal real WAIT head impossible at any radius. F32 claim remains original R4 necessary outer only.",
    "CPU_seconds": time.process_time()-cpu, "wall_seconds": time.monotonic()-start,
    "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
}
raw = (json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
sys.stdout.write(raw.decode("utf-8"))
