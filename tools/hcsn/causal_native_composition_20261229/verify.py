"""Post-run checker. No reference file is passed to the model process."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

ROUTES = "64b3e66be075c5ef0c4dcffa848ac9d89d2abfc51f6cb5b718964d038c25ca3f"
INPUTS = "41990befef5568f62f84e2ddfa7ca6fed411d9ab66e4d495e2a18d58719d54ae"
SHARDS = "08360a81db61c13bb5a7a20808a4804861c0d9c2bc3c88f8802e9cd058f96e89"
RELEASE = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def load(path, expected):
    b = path.read_bytes()
    need(sha(b) == expected, path.name)
    return json.loads(b)


def release_check(release, shards):
    files = release["files"]
    for shard in shards["rows"]:
        g = shard["graph"]
        tag = g["preset"]
        for name, pin in [("stem.py", g["stem_py_sha256"]),
                          (f"results/{tag}/weights.npz", g["npz_sha256"]),
                          (f"results/{tag}/manifest.json", g["manifest_sha256"])]:
            need(files[name][1] == pin, ("release mismatch", name))


def check(run, shards, refs, keys, keys_sha):
    rust = Path(__file__).with_name("dense.rs").read_text()
    events = ast.literal_eval(rust.split("pub const EVENTS:", 1)[1].split("=", 1)[1].split(";", 1)[0].strip())
    need(len(events) == 4 and all(len(e) == 32 for e in events), "literal shape")
    need(run["shards_sha256"] == SHARDS and len(run["rows"]) == 3, "count")
    summary = []
    for tag, row, shard in zip(("0.1B", "0.5B", "1B"), run["rows"], shards["rows"], strict=True):
        meta = row["metadata"]
        ref = keys_sha[tag]
        d, layers = ref["width"], ref["layers"]
        length = d * layers * 16 + 120
        need(row["size"] == tag and meta["width"] == d and meta["layers"] == layers and
             length == row["state_bytes_per_step"], "shape")
        info = meta["package"]
        need(info["release"] == RELEASE and info["generation"] == 1 and
             info["graph"] == shard["graph_digest"] and info["full"] == ref["base_sha256"] and
             info["full"] == shard["graph"]["full_stream_sha256"] and
             meta["compact_sha256"] == shard["compact"]["manifest_digest"], "pins")
        need(meta["tensor_count"] == 2 + 8 * layers and meta["bytes"] == shard["graph"]["full_bytes"], "layout")
        need(row["warm_cold_byte_equal"] and row["cold_noop_unchanged"] and row["negative_files_unchanged"], "equality")
        need(len(row["unchanged_on_rejection"]) == 16 and len(row["steps"]) == 4 and
             len(row["cold_replay"]) == 2 and len(row["state_files"]) == 9, "tests")
        if keys:
            b = (keys / (tag + ".f32")).read_bytes()
            need(sha(b) == ref["sha256"] and sha(b[:16*d]) == ref["key_sha256"] and
                 sha(b[16*d:]) == ref["act_sha256"], "raw pin")
        seq = 0
        before = "00" * 32
        prev = [0] * 8
        rest = [4596297, 11996549]
        pair = b"".join(x.to_bytes(8, "little") for x in rest) * (layers * d)
        generation = (1).to_bytes(8, "little")
        last = sha(b"HCSNCS01" + bytes.fromhex(info["model"]) + generation + bytes(8) + pair + bytes(64))
        choices = []
        for t, step in enumerate(row["steps"]):
            p, ack = step["payload"], step["ack"]
            need(step["authority_deny_all"] and step["duplicate_idempotent"], "posture")
            need(ack["generation"] == 1 and ack["release"] == p["release"] == info["release"] and
                 ack["model"] == p["model"] == info["model"], "model")
            need(p["frame"] == seq == t and p["size"] == tag and p["mask"] == [15, 11, 1, 13][t], "input")
            raw = b"".join(x.to_bytes(8, "little", signed=True) for x in events[t])
            need(sha(raw) == p["event_sha256"], "event digest")
            need(p["before_checkpoint"] == before and p["before_state"] == last and
                 p["previous_q24"] == prev, "history")
            seq += 1
            need(ack["sequence"] == seq and ack["state"] == p["after_state"], "ack")
            encoded = json.dumps(p, separators=(",", ":"), sort_keys=True).encode()
            need(sha(encoded) == ack["payload"], "payload digest")
            for k, ext in [("payload", ".json"), ("state", ".bin")]:
                need(row["state_files"][ack[k] + ext] == ack[k], "artifact pin")
            choice = [v for v in refs if v["size"] == tag and v["frame"] == t and v["mask"] == p["mask"]]
            need(len(choice) == 1 and {k: p[k] for k in choice[0]} == choice[0], "native route mismatch")
            if keys:
                need(sha(b[4*d*t:4*d*(t+1)]) == p["key_sha256"], "hidden key mismatch")
            choices.append(p["selected"])
            last, before, prev = ack["state"], ack["checkpoint"], p["next_q24"]
        for n, replay in zip((1, 4), row["cold_replay"], strict=True):
            step = row["steps"][n-1]
            need(replay["native_replay"] and replay["changed_payload_conflict"] and
                 replay["recovered_sequence"] == n and replay["temporal"] == step["temporal"] and
                 replay["checkpoint"] == step["ack"]["checkpoint"] and replay["state"] == step["ack"]["state"],
                 "cold replay")
        summary.append(dict(size=tag, key_matches=4 if keys else None, route_matches=4, choices=choices,
                            sidecar_bytes=length, negative_cases=len(row["unchanged_on_rejection"]),
                            temporal_digests=len(set(s["temporal"] for s in row["steps"])),
                            pair_digests=len(set(s["payload"]["pairs_sha256"] for s in row["steps"]))))
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("results", type=Path)
    ap.add_argument("shards", type=Path)
    ap.add_argument("guard", type=Path)
    ap.add_argument("release", type=Path)
    ap.add_argument("--keys", type=Path, help="Optional prior route_guard directory of sanitized .f32 files")
    args = ap.parse_args()
    run = json.loads(args.results.read_bytes())
    refs = load(args.guard / "ROUTES.json", ROUTES)
    keys_sha = load(args.guard / "INPUTS.json", INPUTS)
    shards = load(args.shards, SHARDS)
    release_check(load(args.release, RELEASE), shards)
    summary = check(run, shards, refs, args.keys, keys_sha)
    print(json.dumps(summary, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
