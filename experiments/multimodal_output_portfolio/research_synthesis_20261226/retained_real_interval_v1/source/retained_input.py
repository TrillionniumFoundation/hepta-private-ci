"""Bounded scalar projection from the one already accepted complete RESULT.

No original tree/owner/class is reconstructed. No target or model is loaded.
"""
from fractions import Fraction as Q
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import struct
from exact_core import Refused, REFERENCE, rational

INPUT_BYTES = 1225529
INPUT_SHA = "99b975018c6e8c9a97a3ff46ca6bebbfe4f0de24cb3ab5b4dc7fa562f44b11ef"
SOURCE_SHA = "2a4f9e5d0b61f186f8f19fa68db4c080377c2f24553d40c3d1c1c457f4a5b7b4"
REFINE_WORD = "3f826e978d4fdf3c"
EMIT_WORD = "3f726e978d4fdf3c"
OWNERS = (
    "bc16988d9074f2b1fe176279fa335d91497a1e0479f96439c7cd14bc57b6e0b2",
    "7fcc239479c949ccba464a7a653ceff5aa190a83eb8c8974df03978affd53b7e",
    "cb5ced05dab4747330ed7625f8c4c396908195530f4e8392d09fa9199eab62f8",
    "9648d2d7d793afc9d12bd1c6d5a751ae15efb0f9c8e44c2c94243f73b8571f9f")


def require(ok, message):
    if not ok:
        raise Refused(message)


def word_q(word, *, negative_infinity=False):
    require(type(word) is str and len(word) == 16 and
            all(c in "0123456789abcdef" for c in word), "Canonical F64 big-endian word")
    bits = int(word, 16)
    sign = -1 if bits >> 63 else 1
    exponent = (bits >> 52) & 2047
    fraction = bits & ((1 << 52) - 1)
    if exponent == 2047:
        if negative_infinity and bits == 0xfff0000000000000:
            return None
        raise Refused("NaN/infinity outside explicit zero log-mass representation")
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    shift = -1074 if exponent == 0 else exponent - 1023 - 52
    value = Q(sign * mantissa * (1 << shift)) if shift >= 0 else Q(sign * mantissa, 1 << -shift)
    return rational(value)


def scalar(value):
    # The pinned producer used Python's lossless JSON float roundtrip. Preserve
    # its recovered binary64 word, rather than treating decimal text as exact.
    require(type(value) is float, "Explicit saved JSON F64 scalar")
    word = struct.pack(">d", value).hex()
    return word_q(word)


def array_words(row, shape, *, log=False):
    require(type(row) is dict and set(row) == {"c_order_hex", "dtype", "shape", "sha256"}
            and row["dtype"] == "<f8" and row["shape"] == list(shape), "Exact saved F64 array declaration")
    count = 1
    for n in shape:
        count *= n
    require(type(row["c_order_hex"]) is str and len(row["c_order_hex"]) == 16 * count,
            "Exact fixed array extent")
    raw = bytes.fromhex(row["c_order_hex"])
    require(sha256(raw).hexdigest() == row["sha256"], "Complete saved array bytes")
    return tuple(word_q(raw[i:i+8][::-1].hex(), negative_infinity=log)
                 for i in range(0, len(raw), 8))


def paths():
    out = [()]
    for depth in range(2):
        out.extend(p + ((a, s),) for p in tuple(out) if len(p) == depth
                   for a in (1, 2) for s in (-1, 1))
    return tuple(sorted(out, key=lambda p: (len(p), p)))


PATHS = paths()


def read_original(path):
    path = Path(path)
    require(path.is_absolute() and not path.is_symlink(), "Absolute regular original input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == INPUT_BYTES,
                "Pinned single-link original RESULT extent")
        chunks, remaining = [], INPUT_BYTES + 1
        while remaining:
            part = os.read(fd, min(remaining, 1 << 20))
            if not part:
                break
            chunks.append(part); remaining -= len(part)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    raw = b"".join(chunks)
    require(token(before) == token(after) and len(raw) == INPUT_BYTES and sha256(raw).hexdigest() == INPUT_SHA,
            "Unchanged complete original RESULT SHA")
    return raw


def project(raw):
    require(len(raw) == INPUT_BYTES and sha256(raw).hexdigest() == INPUT_SHA,
            "Exact accepted common-reference RESULT only")
    def invalid(value):
        raise Refused("Nonfinite JSON constant: " + value)
    result = json.loads(raw, parse_constant=invalid)
    require(result["schema"] == "ndu.retained-reference.result.v1" and result["passed"] is True
            and result["source_manifest_sha256"] == SOURCE_SHA,
            "Actual accepted common-reference result identity")
    require(tuple(map(scalar, result["reference_coefficients"])) == REFERENCE,
            "The preregistered common coefficient triple")
    require(len(result["paired_results"]) == 4 and result["original_menu_unchanged"]["selected_index"] == 1,
            "Complete base plus three endpoints; original menu remains unchanged")
    tables = []
    for index, row in enumerate(result["paired_results"]):
        require(row["identities"]["owner"] == OWNERS[index] and len(row["node_rows"]) == 21,
                "Fixed owner order and full visible tree")
        fixed = tuple(map(scalar, row["row_fixed_fees"]))
        require(len(fixed) == 2 and all(0 <= q <= Q(1, 32) for q in fixed), "Saved root fee domain")
        contexts = tuple(map(scalar, row["reference_context_values"]))
        require(len(contexts) == 2, "Two saved reference context candidates")
        nodes = {}
        hints = {(): tuple(contexts[i] + fixed[i] for i in range(2))}
        for source in row["node_rows"]:
            path = tuple(tuple(x) for x in source["path"])
            require(path in PATHS and path not in nodes, "Each fixed path appears exactly once")
            gross = array_words(source["gross_words"], (2,))
            require(all(0 <= q <= 1 for q in gross), "Saved gross values in [0,1]")
            logs = array_words(source["log_policy_words"], (2, 3), log=True)
            log_rows = (logs[:3], logs[3:])
            if len(path) == 2:
                require(log_rows == ((Q(0), None, None),) * 2 and source["scalar_rows"] == [],
                        "Forced terminal Emit support")
            else:
                require(all(x is not None and -3 <= x <= 0 for x in logs)
                        and len(source["scalar_rows"]) == 4, "Complete interior action support")
            steps = {}
            for sr in source["scalar_rows"]:
                action, i = sr["action"], sr["row"]
                require(type(action) is int and action in (1, 2) and type(i) is int and i in (0, 1)
                        and (action, i) not in steps, "Unique action/row scalar")
                weights = tuple(map(scalar, sr["raw_weights"]))
                increments = tuple(map(scalar, sr["increments"]))
                require(len(weights) == len(increments) == 2 and min(weights) >= Q(1, 16)
                        and max(weights) <= Q(15, 16) and increments[0] < increments[1]
                        and all(abs(x) <= 4 for x in increments), "Saved two-atom law domain")
                require(tuple(map(scalar, sr["reference_coefficients"])) == REFERENCE
                        and struct.pack(">d", sr["current_fee"]).hex() == REFINE_WORD,
                        "Same common reference and actual stored Refine fee word")
                original_coefficients = tuple(map(scalar, sr["original_coefficients"]))
                require(len(original_coefficients) == 3, "Original coefficient provenance")
                fee = scalar(sr["current_fee"])
                steps[action, i] = {"weights": weights, "increments": increments,
                    "fee": fee, "hint": scalar(sr["reference_cubic_value"]),
                    "original_coefficients": original_coefficients}
                # This is merely a rational candidate centre from saved FP
                # returns, not recovery of missing native input words.
                mean, z = scalar(sr["reference_mean"]), scalar(sr["reference_z"])
                total, d = sum(weights), increments[1] - increments[0]
                for sign, proposal in ((-1, mean - weights[1] / total * z * d),
                                       (1, mean + weights[0] / total * z * d)):
                    child = path + ((action, sign),)
                    if child not in hints:
                        hints[child] = [None, None]
                    hints[child][i] = rational(proposal)
            if len(path) < 2:
                require(set(steps) == {(a, i) for a in (1, 2) for i in (0, 1)}, "Four actual scalar rows")
            nodes[path] = {"gross": gross, "logs": log_rows, "steps": steps,
                           "identity": source["node_identity"]}
        require(set(nodes) == set(PATHS) and set(hints) == set(PATHS)
                and all(len(h) == 2 and all(type(q) is Q for q in h) for h in hints.values()),
                "Complete aligned nodes and nonauthoritative candidate hints")
        tables.append({"index": index, "identities": row["identities"], "nodes": nodes,
            "hints": {p: tuple(h) for p, h in hints.items()}, "fixed_fees": fixed,
            "root_hint": scalar(row["reference_recursive_ndu"]),
            "original_menu_unchanged": result["original_menu_unchanged"]})
    require(word_q(REFINE_WORD) / 2 == word_q(EMIT_WORD), "Exact binary scaling of same PRICE products")
    return tuple(tables)
