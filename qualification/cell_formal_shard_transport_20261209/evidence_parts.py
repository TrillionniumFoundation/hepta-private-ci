"""A bounded, source-independent evidence coding check; only synthetic bytes."""
import hashlib
import json
from pathlib import Path
import sys

BLOCK = 128 * 1024
SLOTS = 16
CAP = BLOCK * SLOTS
FIRST_ARCHIVE_BYTE_COUNT = 1522816
NAMES = [f"evidence-part-{i:02d}.bin" for i in range(SLOTS)]
PARITY = "evidence-xor-parity.bin"
SCHEMA = "hepta.offline-evidence-blocks.v1"


class Refused(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Refused(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def xor_parts(parts):
    value = 0
    for part in parts:
        value ^= int.from_bytes(part, "little")
    return value.to_bytes(BLOCK, "little")


def encode(data):
    require(isinstance(data, bytes) and 0 < len(data) <= CAP, "BODY_SIZE")
    pieces = {name: data[i*BLOCK:(i+1)*BLOCK] for i, name in enumerate(NAMES)}
    parity = xor_parts(pieces.values())
    record = {"schema": SCHEMA, "block_bytes": BLOCK, "slots": SLOTS, "size": len(data),
              "sha256": sha(data), "parts": [{"name": name, "size": len(pieces[name]),
                                               "sha256": sha(pieces[name])} for name in NAMES],
              "parity": {"name": PARITY, "size": BLOCK, "sha256": sha(parity)}}
    raw = canonical(record)
    return raw, sha(raw), {**pieces, PARITY: parity}


def recover(manifest, pinned_manifest_sha, supplied):
    require(isinstance(manifest, bytes) and len(manifest) <= 16*1024, "MANIFEST_SIZE")
    require(sha(manifest) == pinned_manifest_sha, "MANIFEST_PIN")
    m = json.loads(manifest)
    require(canonical(m) == manifest and type(m) is dict and set(m) == {
        "schema", "block_bytes", "slots", "size", "sha256", "parts", "parity"}, "MANIFEST_SCHEMA")
    require(m["schema"] == SCHEMA and m["block_bytes"] == BLOCK and m["slots"] == SLOTS
            and type(m["size"]) is int and 0 < m["size"] <= CAP, "MANIFEST_PROFILE")
    require(type(m["parts"]) is list and len(m["parts"]) == SLOTS
            and type(m["parity"]) is dict and set(m["parity"]) == {"name", "size", "sha256"}
            and m["parity"]["name"] == PARITY and m["parity"]["size"] == BLOCK, "MANIFEST_LAYOUT")
    require(type(supplied) is dict and set(supplied) <= {*NAMES, PARITY}, "UNDECLARED_ARTIFACT")
    parts, missing = {}, []
    for i, meta in enumerate(m["parts"]):
        name = NAMES[i]
        length = max(0, min(BLOCK, m["size"]-i*BLOCK))
        require(type(meta) is dict and set(meta) == {"name", "size", "sha256"} and
                meta["name"] == name and type(meta["size"]) is int and meta["size"] == length, "PART_LAYOUT")
        if name not in supplied:
            missing.append(i)
            continue
        chunk = supplied[name]
        require(type(chunk) is bytes and len(chunk) == length and sha(chunk) == meta["sha256"], "PART_CORRUPT")
        parts[name] = chunk
    if PARITY in supplied:
        parity = supplied[PARITY]
        require(type(parity) is bytes and len(parity) == BLOCK and sha(parity) == m["parity"]["sha256"], "PARITY_CORRUPT")
    require(len(missing) <= 1, "MULTIPLE_MISSING")
    if missing:
        require(PARITY in supplied, "PARITY_REQUIRED")
        i = missing[0]
        name = NAMES[i]
        recovered = xor_parts([supplied[PARITY], *parts.values()])[:m["parts"][i]["size"]]
        require(sha(recovered) == m["parts"][i]["sha256"], "RECONSTRUCTED_PART_HASH")
        parts[name] = recovered
    out = b"".join(parts[name] for name in NAMES)
    require(len(out) == m["size"] and sha(out) == m["sha256"], "FINAL_BODY_HASH")
    return out, [NAMES[i] for i in missing]


def main(output):
    # Every nonempty full part differs. These are not claimed to be HMM evidence bytes.
    pattern = b"".join(hashlib.shake_256(("synthetic-fixture:" + str(i)).encode()).digest(BLOCK)
                       for i in range(SLOTS))[:FIRST_ARCHIVE_BYTE_COUNT]
    assert len(pattern) == FIRST_ARCHIVE_BYTE_COUNT
    manifest, pinned, all_parts = encode(pattern)
    assert len({sha(c) for n, c in all_parts.items() if n in NAMES and c}) == 12
    cases = []
    def success(name, parts, recovered_expected):
        out, recovered = recover(manifest, pinned, parts)
        assert out == pattern and recovered == recovered_expected
        cases.append({"case": name, "passed": True, "reconstructed": recovered, "verified_body_sha256": sha(out)})
    def refusal(name, reason, function):
        try:
            function()
        except Refused as e:
            assert str(e) == reason
            cases.append({"case": name, "passed": True, "refusal": reason})
        else:
            raise AssertionError("Expected rejection " + name)
    success("complete", all_parts, [])
    success("no_parity_no_erasure", {k:v for k,v in all_parts.items() if k != PARITY}, [])
    for i in (0, 11):
        success("one_declared_part_erased:" + str(i), {k:v for k,v in all_parts.items() if k != NAMES[i]}, [NAMES[i]])
    two_missing = {k:v for k,v in all_parts.items() if k not in {NAMES[0], NAMES[1]}}
    refusal("two_erasures", "MULTIPLE_MISSING", lambda: recover(manifest, pinned, two_missing))
    no_parity = {k:v for k,v in all_parts.items() if k not in {NAMES[11], PARITY}}
    refusal("no_parity_for_one_erasure", "PARITY_REQUIRED", lambda: recover(manifest, pinned, no_parity))
    bad = dict(all_parts); bad[NAMES[0]] = bytes([bad[NAMES[0]][0] ^ 1]) + bad[NAMES[0]][1:]
    refusal("corrupt_is_not_silent_erasure", "PART_CORRUPT", lambda: recover(manifest, pinned, bad))
    swapped = dict(all_parts); swapped[NAMES[0]], swapped[NAMES[1]] = swapped[NAMES[1]], swapped[NAMES[0]]
    refusal("swapped_coordinates", "PART_CORRUPT", lambda: recover(manifest, pinned, swapped))
    badp = dict(all_parts); badp[PARITY] = bytes([badp[PARITY][0] ^ 1]) + badp[PARITY][1:]
    refusal("altered_parity", "PARITY_CORRUPT", lambda: recover(manifest, pinned, badp))
    refusal("wrong_manifest_pin", "MANIFEST_PIN", lambda: recover(manifest, "0"*64, all_parts))
    refusal("undeclared_extra", "UNDECLARED_ARTIFACT", lambda: recover(manifest, pinned, {**all_parts, "surprise":b""}))
    refusal("oversize", "BODY_SIZE", lambda: encode(b"x"*(CAP+1)))
    result = {"schema": "hepta.offline-evidence-blocks-diagnostic.v1", "python": sys.version, "passed": True,
              "source_sha256": sha(Path(__file__).read_bytes()), "manifest": json.loads(manifest),
              "manifest_sha256": pinned, "declared_outputs_future_design": 19,
              "fixture_bytes": len(pattern), "fixture_sha256": sha(pattern), "block_bytes": BLOCK,
              "slots": SLOTS, "nonempty_data_parts": 12, "single_erasure_tolerance": 1,
              "proof": "Bytewise XOR on zero-padded equal-width coordinates recovers any one missing part. Fixed roster, independent manifest pin, every part hash, length and final body hash are checked.",
              "model_calls": 0, "rng_calls": 0, "provider_calls": 0, "cases": cases,
              "scope": "Synthetic local codec only. Not an HMM artifact recovery, authorship/custody proof, lossless collect guarantee or provider execution. Two missing parts fail closed, and size above 2 MiB requires a different preregistered representation."}
    with Path(output).open("x") as f:
        json.dump(result, f, indent=2); f.write("\n")
    print(json.dumps({"passed": True, "cases": len(cases), "manifest_sha256": pinned,
                      "fixture_sha256": sha(pattern), "fixture_bytes": len(pattern)}))


if __name__ == "__main__":
    main(sys.argv[1])
