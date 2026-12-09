"""Independently derive a complete artifact roster before allocating the remote resource."""
import hashlib
import json


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def build(plan):
    chunk_size = plan["max_single_file"]
    total = plan["predeclared_body_bytes"]
    names = plan["files"][:plan["slots"]]
    parity = bytearray(chunk_size)
    files = {}
    for index, name in enumerate(names):
        take = min(chunk_size, max(0, total-index*chunk_size))
        block = hashlib.shake_256(f"synthetic-fixture:{index}".encode()).digest(take)
        files[name] = block
        for position, value in enumerate(block):
            parity[position] ^= value
    body = b"".join(files.values())
    assert len(body) == total and sha(body) == plan["body_sha256"]
    parity_name = "evidence-xor-parity.bin"
    parity = bytes(parity)
    files[parity_name] = parity
    manifest = {"schema": "hepta.offline-evidence-blocks.v1", "size": total, "sha256": sha(body),
                "slots": len(names), "block_bytes": chunk_size,
                "parts": [{"name": n, "sha256": sha(files[n]), "size": len(files[n])} for n in names],
                "parity": {"name": parity_name, "size": len(parity), "sha256": sha(parity)}}
    m = canonical(manifest)
    assert sha(m) == plan["manifest_sha256"]
    files["evidence-manifest.json"] = m
    files["transport-summary.json"] = canonical({"schema": "hepta.evidence.transport.deterministic-summary.v1",
        "body_sha256": sha(body), "body_bytes": len(body), "manifest_sha256": sha(m),
        "data_slots": len(names), "parity_slots": 1, "empty_slots": sum(not files[n] for n in names),
        "declared_artifacts": 19, "model_calls": 0, "rng_draws": 0})
    assert list(files) == plan["files"] and len(files) == 19
    roster = {k: {"bytes":len(v),"sha256":sha(v)} for k,v in files.items()}
    return roster, m
