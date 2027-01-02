"""Read original native records only; no compiler, HIA runner, or model calls."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import struct
import sys
import time

ROOT = Path(sys.argv[1])
ATTEMPT = ROOT / "attempt_r0"
START = time.monotonic()
CHECKS = 0


def require(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(message)


def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def lines(path):
    return [json.loads(raw) for raw in path.read_bytes().splitlines()]


def probability(bits):
    exponent = (bits >> 52) & 2047
    fraction = bits & ((1 << 52) - 1)
    require(bits >> 63 == 0 and exponent != 2047, "positive finite native probability")
    if exponent == 0:
        return Fraction(fraction, 1 << 1074)
    numerator = (1 << 52) | fraction
    shift = exponent - 1075
    return Fraction(numerator << shift, 1) if shift >= 0 else Fraction(numerator, 1 << -shift)


protocol = json.loads((ROOT / "PROTOCOL_R0.private.json").read_bytes())
result = json.loads((ATTEMPT / "RESULT.json").read_bytes())
child = json.loads((ATTEMPT / "child/RESULT.json").read_bytes())
closed = json.loads((ATTEMPT / "CLOSED.json").read_bytes())
terminal = json.loads((ROOT / "OUTER_TOOL_TERMINAL.private.json").read_bytes())
require(terminal["exit_code"] == 0, "original process exit")
require(not list(ATTEMPT.rglob("FAILURE.json")), "no suppressed failure")
for name, expected in closed["files"].items():
    require(digest(ATTEMPT / name) == expected, "closed original bytes: " + name)
for name in ["SOURCE_BEFORE.private.json", "SOURCE_AFTER_BUILD.private.json", "SOURCE_AFTER.private.json"]:
    require(json.loads((ATTEMPT / name).read_bytes()) == protocol["inputs"], "frozen source identities")
require(sum(row["bytes"] for row in closed["files"].values()) <= protocol["budgets"]["max_output_bytes"],
        "bounded original output")
expected = lines(Path(protocol["expected"]))
base = lines(ATTEMPT / "child/BASE_RECORDS.jsonl")
repeats = lines(ATTEMPT / "child/IDEMPOTENCE_RECORDS.jsonl")
intents = lines(ATTEMPT / "child/CALL_INTENTS.jsonl")
returns = lines(ATTEMPT / "child/CALL_RETURNS.jsonl")
abi = json.loads((ATTEMPT / "child/ABI_RECORDS.json").read_bytes())
require(len(base) == len(expected) == 5011 and base == expected, "all original expected rows")
require(digest(ATTEMPT / "child/BASE_RECORDS.jsonl") == protocol["inputs"][protocol["expected"]],
        "expected complete raw bytes")
require(len(repeats) == 4984 and len(intents) == len(returns) == 10009 and len(abi) == 14,
        "complete planned inventories")
for count, (intent, returned) in enumerate(zip(intents, returns)):
    require(intent["call_id"] == returned["call_id"] == count, "continuous original invocation identifiers")
    require(len(intent["owned_before_hex"]) == len(returned["owned_after_hex"]), "whole owned views")
cursor = repeat_index = success = semantic = 0
for row in base:
    for kind in ["base"] + (["idempotence"] if row["return_code"] == 96 else []):
        wanted = dict(row)
        if kind == "idempotence":
            source = bytearray.fromhex(row["source_hex"])
            output = bytearray.fromhex(row["output_after_hex"])
            selected = output[32:40]
            source[24:32] = selected
            output[24:32] = selected
            wanted.update(source_hex=source.hex(), output_after_hex=output.hex())
            require(repeats[repeat_index] == wanted, "complete repeated reply with selected candidate echo")
            repeat_index += 1
        intention, observed = intents[cursor], returns[cursor]
        require(intention["identity"] == {"kind": kind, "ordinal": row["ordinal"]}, "base/repeat original identity")
        before = [wanted[k] for k in ["source_hex", "output_before_hex", "workspace_before_hex"]]
        after = [wanted[k] for k in ["source_hex", "output_after_hex", "workspace_after_hex"]]
        require(intention["owned_before_hex"] == before, "full pre-call bytes")
        require(observed["owned_after_hex"] == after, "full normally returned bytes")
        require(intention["range_lengths"] == [len(bytes.fromhex(raw)) for raw in before], "loan lengths")
        require(observed["return_code"] == wanted["return_code"], "original native return")
        cursor += 1
    if row["return_code"] != 96:
        continue
    words = struct.unpack("<12Q", bytes.fromhex(row["output_after_hex"]))
    source_words = struct.unpack("<5Q", bytes.fromhex(row["source_hex"]))
    require(words[2:4] == source_words[2:4] and words[8] == source_words[4], "original parent/candidate/divisor echoes")
    p, q, qmin, qmax = map(probability, [words[2], words[4], words[5], words[6]])
    divisor = words[8]
    beta = Fraction(divisor - 1, divisor)
    lower = max(Fraction(1, 128), beta * p)
    upper = min(Fraction(127, 128), 1 - beta * (1 - p))
    require(lower <= qmin <= q <= qmax <= upper, "exact labelwise multiplicative retention")
    require(probability(words[5] - 1) < lower and probability(words[6] + 1) > upper,
            "both binary64 inward endpoints are tight")
    require(q >= beta * p and 1 - q >= beta * (1 - p), "both label probabilities protected")
    require(words[7] == divisor - 1 and 0 < words[11] <= 110, "exact beta and bounded searches")
    denominator = 1 << 59
    scaled = p * denominator
    require(scaled.denominator == 1, "narrow parent exact dyadic scale")
    parent = scaled.numerator
    require(words[9] == parent - parent // divisor and
            words[10] == parent + (denominator - parent) // divisor,
            "exact original closed-form integer endpoints")
    success += 1
    semantic += 1
for offset, record in enumerate(abi):
    intent, returned = intents[cursor + offset], returns[cursor + offset]
    require(intent["identity"]["kind"] == record["family"], "ABI family identity")
    require(intent["range_lengths"] == record["range_lengths"], "ABI ranges")
    require(intent["owned_before_hex"] == record["owned_before_hex"] and
            returned["owned_after_hex"] == record["owned_after_hex"] and
            returned["return_code"] == record["return_code"], "complete ABI observations")
    if offset < 12:
        require(record["owned_before_hex"] == record["owned_after_hex"], "refusal preserves all owned bytes")
        require(record["return_code"] == (offset // 3 + 1) << 32, "independent ABI refusal classes")
    else:
        require(record["return_code"] == 96, "adjacent nonoverlapping views accepted")
observed_counts = {
    "entered": len(intents), "completed": len(returns),
    "success": sum(row["return_code"] == 96 for row in returns),
    "core_refusal": sum(row["return_code"] == 0xffffffff for row in returns),
    "abi_refusal": sum(row["return_code"] not in (96, 0xffffffff) for row in returns),
    "idempotence": repeat_index, "adjacency": 2,
}
require(observed_counts == child["calls"] == result["native_calls"], "derived original call counts")
require(success == semantic == 4984, "all original successful base cases checked independently")
report = {
    "schema": "hepta.retention-narrow.original-readback.r0", "status": "passed",
    "original_native_calls": observed_counts, "whole_byte_base_rows": len(base),
    "whole_byte_repeat_rows": repeat_index, "exact_rational_base_rows": semantic,
    "abi_rows": len(abi), "checks": CHECKS, "wall_seconds": time.monotonic() - START,
    "readback_compiler_calls": 0, "readback_native_calls": 0, "new_task_samples": 0,
    "artifact": digest(ATTEMPT / "retention.so"),
    "original_result": digest(ATTEMPT / "RESULT.json"),
    "original_archive_sha256": "30ce5bd98d2a53162b3deeee2c3865f64dd93606b974326ea1c7232c17548382",
    "scope": "saved original bytes and exact rational inequalities; no fresh execution; finite input batch",
}
output = ROOT / "INDEPENDENT_READBACK_R0.json"
with output.open("x") as stream:
    json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps(report, sort_keys=True))
