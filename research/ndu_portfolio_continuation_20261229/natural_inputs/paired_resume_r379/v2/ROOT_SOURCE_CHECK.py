"""Independent source/transport check; no candidate import or model execution."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import time
import zlib

ROOT = Path("/workspace/scratch/282018167c22")
DEST = ROOT / "ndu_r380_resume_check_v1"
START = time.monotonic()
CHECKS = 0

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def need(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise ValueError(message)

def bundle(name, expected):
    raw = (ROOT / name / "BUNDLE.complete.json").read_bytes()
    need(pin(raw) == expected, name + " complete frozen bundle")
    doc = json.loads(raw)
    rows = doc["files"]
    field = "relative_path" if "relative_path" in rows[0] else "filename"
    need(len({r[field] for r in rows}) == len(rows), "unique source member names")
    for row in rows:
        need(pin(row["content"].encode()) == {k: row[k] for k in ("bytes", "sha256")},
             "complete source member pin: " + row[field])
    return {r[field]: r for r in rows}

def text(rows, name):
    return rows[name]["content"]

def obj(rows, name):
    return json.loads(text(rows, name))

def main():
    v2 = bundle("ndu_r378_paired_resume_source_v2", {
        "bytes": 2683408, "sha256": "dfe363bea353647404292143b50cc3d17998ffcd5b5343430bfbcfccc7fc7b04"})
    v1 = bundle("ndu_r378_paired_resume_source_v1", {
        "bytes": 2603358, "sha256": "b1c1c9f01e6009f28f1984e5bc177ef452a3e8aac1f16ffa6ea725748ed37e31"})
    parsed = 0
    for name, row in v2.items():
        if name.startswith("candidate/") and name.endswith(".py"):
            ast.parse(row["content"], filename=name)
            parsed += 1
    owner = text(v2, "candidate/OWNER.py")
    tree = ast.parse(owner)
    assignments = {}
    wanted = {"PACK_PIN", "PACK_ZLIB_PIN", "PACK_ZLIB_B64", "INPUT_MEMBERS", "ORIGINAL14_MEMBERS"}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in wanted:
                assignments[target.id] = ast.literal_eval(node.value)
    need(set(assignments) == wanted, "all frozen owner literals")
    packed = base64.b64decode(assignments["PACK_ZLIB_B64"], validate=True)
    need(pin(packed) == assignments["PACK_ZLIB_PIN"], "exact owner compressed source packet")
    inflater = zlib.decompressobj()
    raw = inflater.decompress(packed, assignments["PACK_PIN"]["bytes"] + 1)
    need(inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail,
         "bounded complete source decompression")
    need(pin(raw) == assignments["PACK_PIN"], "expanded packet pin")
    need(raw.decode() == text(v2, "candidate/PUBLIC_PACK.json"), "expanded packet equals retained source")
    public = json.loads(raw)
    old_raw = public["original_archive_raw"].encode()
    need(pin(old_raw) == public["original_archive_pin"], "original 33-source archive")
    original = json.loads(old_raw)
    members = [{"name": "repo/" + r["relative_path"], "text": r["content"],
                "bytes": r["bytes"], "sha256": r["sha256"]} for r in original["files"]]
    frozen = original["original_freeze"]
    members.append(dict(name="metadata/ORIGINAL_SOURCE_FREEZE.json",
                        text=frozen["content"], bytes=frozen["bytes"], sha256=frozen["sha256"]))
    members += public["quality"] + public["helpers"] + [public["environment"]]
    need(len(members) == len({r["name"] for r in members}) == 64, "exact64 staged members")
    for row in members:
        need(pin(row["text"].encode()) == {k: row[k] for k in ("bytes", "sha256")}, "expanded member pin")
        need(row["text"] == text(v2, "candidate/source/" + row["name"]), "expanded/staged equality")
    review = obj(v2, "review/SOURCE_REVIEW.json")
    unchanged = review["unchanged_science_files"]
    need(len(unchanged) == 13, "exact frozen13 science inventory")
    for name, expected in unchanged.items():
        key = "candidate/source/quality/" + name
        need(text(v2, key) == text(v1, key), "v1/v2 science unchanged: " + name)
        need(pin(text(v2, key).encode()) == expected, "unchanged science independent pin")
    inputs = obj(v2, "candidate/NORMAL_PRIVATE_INPUT_PINS.json")
    original14 = obj(v2, "candidate/ORIGINAL14_INPUT_PINS.json")
    need(inputs == assignments["INPUT_MEMBERS"] and original14 == assignments["ORIGINAL14_MEMBERS"],
         "owner and normal manifest pins agree")
    selected = "STATE.stratified_global_only.g000.trial.1.pt"
    need(set(inputs) - set(original14) == {selected} and len(inputs) == 15 and len(original14) == 14,
         "one unchanged original container, exact original14")
    need(all(inputs[k] == v for k, v in original14.items()), "all original input pins unchanged")
    need(sum(p["bytes"] for p in original14.values()) == 3248049, "original14 total")
    need(sum(p["bytes"] for p in inputs.values()) == 6098768 < 8388608, "normal15 cap")
    need(max(p["bytes"] for p in inputs.values()) <= 4194304, "per input cap")
    raw = (ROOT / "ndu_r379_accepted_parent_full_state_originals" / selected).read_bytes()
    need(pin(raw) == inputs[selected], "actual local selected original bytes; no deserialization")
    resume = obj(v2, "candidate/source/quality/RESUME_INPUT_MANIFEST.json")
    currents = [obj(v2, "candidate/source/quality/" + spec["current_source_file"])
                for spec in resume["arms"].values()]
    identities = currents[0]["parameter_buffer_identities"]
    need(len(identities) == 44 and all(c["parameter_buffer_identities"] == identities for c in currents),
         "both complete CURRENT identities agree")
    result = dict(schema="hepta.root.accepted-g001-v2-source-check.v1", passed=True,
                  checks=CHECKS, v1_members=len(v1), v2_members=len(v2),
                  candidate_python_sources_parsed=parsed, expanded_source_members=64,
                  unchanged_science_files=13, original14_bytes=3248049, normal_input_files=15,
                  normal_input_bytes=6098768, source_container_bytes=2850719,
                  source_container_deserializations=0, candidate_imports=0,
                  new_model_forward_calls=0, new_model_backward_calls=0, provider_calls=0,
                  elapsed_seconds=time.monotonic()-START)
    data = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (DEST / "RESULT.json").open("xb") as out:
        need(out.write(data) == len(data), "result complete write")
        out.flush()
        os.fsync(out.fileno())
    need((DEST / "RESULT.json").read_bytes() == data, "result readback")
    print(data.decode(), end="")

if __name__ == "__main__":
    main()
