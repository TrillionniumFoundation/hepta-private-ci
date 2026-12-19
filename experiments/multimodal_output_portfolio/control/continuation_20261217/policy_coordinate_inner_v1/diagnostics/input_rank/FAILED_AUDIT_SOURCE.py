#!/usr/bin/env python3
"""Pure-data exact rank audit of saved F32 actor inputs; no actor/core/model import."""
import os, stat, json, hashlib, struct
from pathlib import Path
from fractions import Fraction as F

ROOT = Path("/tmp/hepta_ndu_20261217/hildreth_slot_batch_490_originals/three_root_hildreth_slot_batch_v2")
OUT = Path("/tmp/hepta_ndu_20261217/policy_actor_input_rank_v1")
MANIFEST = "27b09acbe7b081dee23363a7f89d95c3af121646"
CHECKPOINT_SHA = "dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e"
IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
observations, checks = [], []

def check(ok, label):
    if not ok:
        raise ValueError(label)
    checks.append(label)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_computed": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def fp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink]

def read(name):
    path = ROOT / name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        check(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "regular-single-link:"+name)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read()
        b = os.fstat(fd)
        c = os.lstat(path)
        check(fp(a) == fp(b) == fp(c) and len(raw) == a.st_size, "stable-file:"+name)
    finally:
        os.close(fd)
    observations.append({"name": name, **identity(raw), "before": fp(a), "after": fp(b)})
    return raw

def f32_fraction(word):
    bits = int.from_bytes(word, "little")
    sign, exponent, mantissa = (-1 if bits >> 31 else 1), (bits >> 23) & 255, bits & 0x7fffff
    check(exponent != 255, "finite-input-word")
    units = mantissa if exponent == 0 else (8388608 + mantissa) << (exponent - 1)
    return F(sign * units, 1 << 149)

def pair(q):
    return [str(q.numerator), str(q.denominator)]

def rref(rows):
    a = [list(row) for row in rows]
    source_rows = list(range(len(a)))
    pivots, selected = [], []
    r = 0
    for col in range(len(a[0])):
        candidates = [j for j in range(r, len(a)) if a[j][col]]
        if not candidates:
            continue
        j = candidates[0]
        a[r], a[j] = a[j], a[r]
        source_rows[r], source_rows[j] = source_rows[j], source_rows[r]
        divisor = a[r][col]
        a[r] = [x / divisor for x in a[r]]
        for k in range(len(a)):
            if k != r and a[k][col]:
                factor = a[k][col]
                a[k] = [x - factor * y for x, y in zip(a[k], a[r])]
        pivots.append(col)
        selected.append(source_rows[r])
        r += 1
        if r == len(a):
            break
    check(all(not any(row) for row in a[r:]), "rref-zero-tail")
    return a, pivots, selected

def determinant(rows):
    a = [list(row) for row in rows]
    d = F(1)
    for col in range(len(a)):
        candidates = [j for j in range(col, len(a)) if a[j][col]]
        if not candidates:
            return F(0)
        j = candidates[0]
        if j != col:
            a[col], a[j] = a[j], a[col]
            d = -d
        pivot = a[col][col]
        d *= pivot
        for k in range(col+1, len(a)):
            factor = a[k][col] / pivot
            a[k] = [x-factor*y for x,y in zip(a[k],a[col])]
    return d

raw_manifest = read("ARTIFACT_MANIFEST.json")
check(identity(raw_manifest)["git_blob_computed"] == MANIFEST, "fixed-parent-manifest")
manifest = json.loads(raw_manifest)
items = {x["name"]: x for x in manifest["files"]}
check(len(items) == len(manifest["files"]) == 489, "489-listed-originals")
rows, row_records = [], []
for ti, video in enumerate(IDS):
    name = "calculation/joint_gated/round_01/actual/tree_%02d.json" % ti
    raw = read(name)
    pin = identity(raw)
    check(items[name]["bytes"] == pin["bytes"] and items[name]["sha256"] == pin["sha256"], "manifest-tree:"+name)
    tree = json.loads(raw)
    check(tree["video_id"] == video and tree["requested_modalities"] == [True]*4, "fixed-train-and-masks:"+video)
    check(len(tree["policy_nodes"]) == 9, "nine-policy-nodes:"+video)
    for ni, node in enumerate(tree["policy_nodes"]):
        h = bytes.fromhex(node["state_f32_hex"])
        remaining = node["remaining_refines"]
        check(len(h) == 64 and remaining == (2 if ni == 0 else 1), "frozen-node-layout")
        extra = struct.pack("<7f", remaining/2, (2-remaining)/2, 1, 1, 1, 1, 1)
        raw_row = h + extra
        row = [f32_fraction(raw_row[k:k+4]) for k in range(0, 92, 4)]
        check(row[16]+row[17] == 1 and all(x == 1 for x in row[18:]), "budget-and-constant-relations")
        rows.append(row)
        row_records.append({"tree":ti,"node":ni,"video_id_metadata_only":video,
                            "public_history_sha256_metadata_only":node["public_history_sha256"],
                            "actor_input_and_bias_f32le_hex":raw_row.hex()})
check(len(rows) == 72 and all(len(row) == 23 for row in rows), "72-by-23")
reduced, pivots, selected = rref(rows)
rank = len(pivots)
minor = determinant([[rows[i][j] for j in pivots] for i in selected])
check(minor != 0, "nonzero-original-pivot-minor")
basis = []
for free in [j for j in range(23) if j not in pivots]:
    vector = [F(0)]*23
    vector[free] = F(1)
    for i, col in enumerate(pivots):
        vector[col] = -reduced[i][free]
    check(all(sum(x*y for x,y in zip(row,vector)) == 0 for row in rows), "exact-null-vector")
    basis.append(vector)
known = []
for mask in range(18,22):
    v = [F(0)]*23
    v[mask], v[22] = F(1), F(-1)
    known.append(v)
v = [F(0)]*23
v[16],v[17],v[22] = F(1),F(1),F(-1)
known.append(v)
check(all(sum(x*y for x,y in zip(row,v)) == 0 for row in rows for v in known), "five-declared-null-directions")
known_rank = len(rref(known)[1])
h_rank = len(rref([row[:16] for row in rows])[1])
extra_rank = len(rref([row[16:] for row in rows])[1])
checkpoint_name = "calculation/checkpoints/joint_gated_proposal_01.f32le"
checkpoint = read(checkpoint_name)
check(hashlib.sha256(checkpoint).hexdigest() == CHECKPOINT_SHA and len(checkpoint) == 3308492, "fixed-generator-checkpoint")
old_words = [checkpoint[57088+4*i:57088+4*i+4].hex() for i in (106,114)]
check(old_words == ["c3998c3b"]*2, "root-reported-old-words-locally-verified")
new_word = "9a8c803f"
old_value, new_value = f32_fraction(bytes.fromhex(old_words[0])), f32_fraction(bytes.fromhex(new_word))
delta = new_value-old_value
check(106 == 4*22+18 and 114 == 110+4 and 855 == 106*8+7 and 919 == 114*8+7, "parameter-and-scan-coordinates")
result = {
    "schema":"hepta.policy-actor-input-exact-rank.v1",
    "pure_data_only":True,"model_actor_interval_execution":False,
    "row_count":72,"columns":[*(("h_%02d"%i) for i in range(16)),"remaining_half","used_half",
        "mask_text","mask_image","mask_audio","mask_video","bias_one"],
    "exact_fraction_rank":rank,"h_only_rank":h_rank,"seven_extra_columns_rank":extra_rank,
    "nullity":23-rank,"declared_relations_rank":known_rank,
    "declared_relations_span_entire_nullspace":known_rank == 23-rank,
    "unique_complete_input_words":len({r["actor_input_and_bias_f32le_hex"] for r in row_records}),
    "pivot_columns":pivots,"independent_original_row_indices":selected,
    "nonzero_minor_exact":pair(minor),"rref_nonzero_rows":[[pair(x) for x in row] for row in reduced[:rank]],
    "nullspace_basis":[[pair(x) for x in v] for v in basis],
    "named_nullspace_basis":[[pair(x) for x in v] for v in known],
    "five_action_affine_map_rank":5*rank,"parameter_count":115,"linear_kernel_dimension":5*(23-rank),
    "equivalence_scope":"exact-real preactivation maps on these 72 saved training inputs only; not F32 operation-order equivalence, not all possible model states, not policy/global optimality",
    "selected_control_words":{"old_locally_verified_words":old_words,
       "new_both_words_root_message_only":new_word,"old_exact":pair(old_value),"new_exact":pair(new_value),
       "equal_actual_delta_exact":pair(delta),"delta_minus_one_exact":pair(delta-1),
       "new_word_original_artifact_received_here":False},
    "inputs":observations,"checks_passed":len(checks),"checks_sha256":hashlib.sha256(
        json.dumps(checks,separators=(",",":")).encode()).hexdigest()
}
matrix = {"schema":"hepta.saved-actor-input-f32-matrix.v1","columns":result["columns"],
          "rows":row_records,"metadata_not_actor_features":["video_id_metadata_only","public_history_sha256_metadata_only"],
          "constant_features_constructed_exactly_from_original_remaining_and_requested_mask":True}
OUT.mkdir(parents=True, exist_ok=True)
for name, obj in (("EXACT_RANK_RESULT.json",result),("SAVED_TRAIN_ACTOR_INPUTS.json",matrix)):
    raw = (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    path = OUT/name
    with path.open("xb") as f:
        f.write(raw)
    check(path.read_bytes() == raw, "output-readback:"+name)
    print(json.dumps({"file":str(path),**identity(raw)}))
print(json.dumps({k:result[k] for k in ("exact_fraction_rank","h_only_rank","seven_extra_columns_rank",
      "nullity","declared_relations_rank","declared_relations_span_entire_nullspace",
      "unique_complete_input_words","five_action_affine_map_rank","linear_kernel_dimension",
      "selected_control_words","checks_passed")}))
