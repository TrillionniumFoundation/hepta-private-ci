#!/usr/bin/env python3
"""Independently verify the retained scalar candidate using exact rational arithmetic.
No model imports, forward calls, optimizer steps or edits are performed.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib, json, math, struct, zipfile
ROOT = Path(__file__).resolve().parent
pbytes = (ROOT / "private_input.json").read_bytes()
p = json.loads(pbytes)
source = bytes.fromhex(p["source_hex"])
candidate = bytes.fromhex(p["candidate_hex"])
proposal = p["proposal"]
def sha(b): return hashlib.sha256(b).hexdigest()
def need(ok, message):
    if not ok: raise RuntimeError(message)
need(len(source) == len(candidate) == 34592, "complete 4324-word payload")
need(sha(source) == "5488f06d833e77d27792396e221fd374be38e2b990cbdf626e9b28fd2ccd2769", "source hash")
need(sha(candidate) == "0827ee66b40e75756684e0655cd3a18449280272e6e419bf47c3402479d32a16", "candidate hash")
sx = struct.unpack("<4324d", source)
cx = struct.unpack("<4324d", candidate)
need(all(math.isfinite(x) for x in sx + cx), "finite words")
changed = [i for i in range(4324) if source[i*8:i*8+8] != candidate[i*8:i*8+8]]
need(changed == [4323], "one exact changed F64 word")
lower, upper = F(proposal["maximum_CALL_threshold"]), F(proposal["minimum_PUT_threshold"])
base, actual = F(sx[-1]), F(cx[-1])
center = (lower + upper) / 2
clipped = min(max(center, base - 4), base + 4)
need(lower < upper, "nonempty original real interval")
need(F(proposal["unconstrained_center"]) == center, "exact midpoint")
need(F(proposal["radius_clipped_center"]) == clipped, "midpoint projected to radius domain")
need(candidate[-8:].hex() == proposal["candidate_bias_word_le"], "serialized proposal is actual file word")
neighbors = [math.nextafter(cx[-1], -math.inf), cx[-1], math.nextafter(cx[-1], math.inf)]
distances = [abs(F(x) - clipped) for x in neighbors]
need(distances[1] == min(distances), "closest representable F64 to exact center")
word = struct.unpack("<Q", candidate[-8:])[0]
ties = sum(x == distances[1] for x in distances)
need(ties == 1 or word % 2 == 0, "nearest ties to even")
margin = min(actual - lower, upper - actual)
need(margin >= F(1, 2**20), "required exact scalar margin")
need(margin == F(proposal["exact_admission"]["minimum_exact_signed_logit"]), "independent threshold margin")
need(min(map(F, proposal["exact_admission"]["all_exact_margins"])) == margin, "all target minimum agrees")
norm2 = sum((F(x)-F(y))**2 for x,y in zip(sx,cx))
need(norm2 == F(proposal["exact_admission"]["exact_squared_distance"]), "independent full payload squared norm")
need(norm2 <= 16, "radius4")
need(min(clipped-lower, upper-clipped) == F(proposal["maximum_real_minimum_signed_margin_in_radius"]), "maximum real margin")
proof = {
 "schema":"hepta.wsp.r22.scalar.independent-actual-verification.v1",
 "private_input_sha256":sha(pbytes), "source_sha256":sha(source),
 "candidate_sha256":sha(candidate), "payload_bytes_each":len(source),
 "changed_indices":changed, "protected_words_identical":4323,
 "all_words_finite":True, "exact_center_formula_verified":True,
 "exact_projection_verified":True, "F64_nearest_even_verified":True,
 "single_serialized_candidate_verified":True,
 "minimum_exact_margin":str(margin), "margin_display":float(margin),
 "required_margin":"1/1048576", "margin_multiple_display":float(margin * 2**20),
 "exact_squared_distance":str(norm2), "L2_distance_display":math.sqrt(float(norm2)),
 "maximum_scalar_margin_within_real_radius_verified":True,
 "minimum_norm_claimed":False, "original_values_published":False,
 "new_model_calls":0, "new_candidate_generation":0,
 "scope":"Independent byte and rational check of already retained candidate; physical forward and root-law observations remain separately bound."
}
out = ROOT / "public"
out.mkdir(exist_ok=True)
(out / "INDEPENDENT_SCALAR_VERIFICATION.json").write_text(json.dumps(proof,indent=2,sort_keys=True)+"\n")
priv = ROOT / "private"
priv.mkdir(exist_ok=True)
(priv / "SOURCE_RESTORED.HEAD.f64").write_bytes(source)
(priv / "CHEBYSHEV_SINGLE_BIAS.HEAD.f64").write_bytes(candidate)
(priv / "SCALAR_CENTER_PROPOSAL.json").write_text(p["small_files"]["private/SCALAR_CENTER_PROPOSAL.json"])
# Preserve the original exact arm text supplied separately, not a reserialization.
arm = (ROOT / "original_arm.json").read_bytes()
need(sha(arm) == "f8a2e973990d6dea1c4d4e6e22111f732ef5f48106060bb1ea6f6e154d3679b5", "complete original private arm")
(priv / "CHEBYSHEV_SINGLE_BIAS.json").write_bytes(arm)
for name, text in p["primary_files"].items():
    (priv / name).write_text(text)
manifest = {"schema":"hepta.wsp.r22.scalar.private-originals.v1","files":[]}
for path in sorted(priv.iterdir()):
    b = path.read_bytes()
    manifest["files"].append({"path":path.name,"bytes":len(b),"sha256":sha(b)})
mtext = json.dumps(manifest,indent=2,sort_keys=True)+"\n"
(priv / "PRIVATE_MANIFEST.json").write_text(mtext)
zpath = ROOT / "PRIVATE_ORIGINALS.zip"
with zipfile.ZipFile(zpath,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for path in sorted(priv.iterdir()):
        z.write(path,path.name)
with zipfile.ZipFile(zpath) as z:
    need(z.testzip() is None,"zip CRC")
    for item in manifest["files"]:
        b = z.read(item["path"])
        need(len(b)==item["bytes"] and sha(b)==item["sha256"],"zip member identity")
receipt = {"schema":"hepta.wsp.r22.scalar.private-archive-receipt.v1",
 "bytes":zpath.stat().st_size,"sha256":sha(zpath.read_bytes()),
 "member_count":len(manifest["files"])+1,"complete_CRC_and_member_hash_verification":True,
 "published_to_git":False,"private_source_and_candidate_present":True,
 "contents":manifest["files"]}
(out/"PRIVATE_ARCHIVE_RECEIPT.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps({"verification":proof,"private_archive":receipt},sort_keys=True))
