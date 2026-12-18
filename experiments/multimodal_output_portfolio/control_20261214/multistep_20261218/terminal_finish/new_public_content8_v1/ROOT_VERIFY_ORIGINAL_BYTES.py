"""Independent byte-level retention check; no array interpretation or scoring."""
import hashlib
import json
from pathlib import Path
import zipfile

ART = Path("/workspace/scratch/81f07e346b54/runtime_public8_artifacts")
DEST = Path("/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/new_public_content8_v1")
def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
def archive(name, size, sha, git, count):
    p = ART / name
    raw = p.read_bytes()
    assert len(raw) == size and hashlib.sha256(raw).hexdigest() == sha
    assert git_blob(raw) == git
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == count
        assert all(not n.startswith("/") and ".." not in Path(n).parts for n in names)
        assert z.testzip() is None
        data = {n: z.read(n) for n in names}
    return data, {"archive": name, **digest(raw), "git_blob": git, "members": count,
                  "crc": True, "duplicate_members": False}
enc, er = archive("ORIGINAL_ENCODER_RESULTS.zip", 2344488,
    "e67c4bb88fbfac3ea839a34be7ad9881a09cc10a45d944ee33d0bdb6719783ec",
    "9f00dff5fbe3cc0763af116ca599d05b29df3a0f", 30)
em = json.loads(enc["results/artifact-manifest.json"])
assert digest(enc["results/artifact-manifest.json"])["sha256"] == "052af1f12872732622ba2c975949cb15029303b728988c1dad3c6c811cfe94c2"
assert em["complete"] and len(em["files"]) == 19
for item in em["files"]:
    assert digest(enc["results/" + item["path"]]) == {k: item[k] for k in ("bytes", "sha256")}
binding = json.loads(enc["SOURCE_BINDING.json"])
assert len(binding["source_git_blobs"]) == 7
for name, sha in binding["source_git_blobs"].items():
    assert git_blob(enc["sources/" + name]) == sha
er.update(schema="new8-root-encoder-original-byte-check-v1", complete=True,
          result_manifest_members=19, scientific_source_blobs=7,
          array_values_interpreted=False, quality_or_model_execution=False,
          historical_encoder_v1_unknown=True,
          member_digests={n:digest(v) for n,v in enc.items()})
pol, pr = archive("POLICY_ONLY_INPUTS.zip", 1549731,
    "7a2a4f97d3acd58994d75a5887af6bcf06e2d9e12209693dbc99067f29a077c9",
    "c1bdc9e61da81e4b7703fa4fe5851bbbd2fd5dde", 88)
pm = json.loads(pol["PACKAGE_MANIFEST.json"])
assert set(pm["files"]) == set(pol) - {"PACKAGE_MANIFEST.json"}
for name, item in pm["files"].items():
    assert digest(pol[name]) == item
gm_raw=(DEST / "GENERATION_MANIFEST_FOR_ROOT_CHECK.original.json").read_bytes()
gm = json.loads(gm_raw)
assert hashlib.sha256(gm_raw).hexdigest()=="72d48fc3030910de26862c607da3a8a78fca15885de25a1197024178067aec0a"
assert gm["complete"] and len(gm["files"]) == 115
gd = {x["path"]: {k:x[k] for k in ("bytes","sha256")} for x in gm["files"]}
origin_checks = 0
for name, raw in pol.items():
    if name.startswith("encoder/"):
        assert raw == enc["results/" + name.removeprefix("encoder/")]
        origin_checks += 1
    elif name.startswith("generation/"):
        assert digest(raw) == gd[name.removeprefix("generation/")]
        origin_checks += 1
    elif name == "POLICY_FROZEN.original.json":
        assert digest(raw)["sha256"] == "fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"
        assert git_blob(raw) == "bec854909138f448796fbd55be4fbdf04bebfdf7"
        origin_checks += 1
    else:
        assert name in {"PACKAGE_BINDING.json", "PACKAGE_MANIFEST.json"}
assert origin_checks == 86
assert not any("EVALUATION_ONLY" in n or "TRAJECTORIES" in n for n in pol)
staged = ART / "decision_inputs_v1"
for name, raw in pol.items():
    assert (staged/name).read_bytes() == raw
assert (staged/"encoder/artifact-manifest.json").read_bytes() == enc["results/artifact-manifest.json"]
assert (staged/"generation/artifact-manifest.json").read_bytes() == gm_raw
pr.update(schema="new8-root-policy-transport-byte-check-v1", complete=True,
          original_file_comparisons=origin_checks, package_manifest_comparisons=87,
          staged_all_88_members_byte_equal=True, two_original_manifests_byte_equal=True,
          array_values_interpreted=False, decisions_executed=False,
          quality_or_model_execution=False, cohort_identities_and_order_remain=True,
          decision_function_excludes_identifiers_required=True,
          member_digests={n:digest(v) for n,v in pol.items()})
for folder, report in (("encoder_independent_v2",er),("generation_v1",pr)):
    path = DEST/folder/"ROOT_ORIGINAL_BYTE_CHECK.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x") as out:
        json.dump(report,out,indent=2,sort_keys=True,allow_nan=False)
        out.write("\n")
print(json.dumps({"encoder":{k:v for k,v in er.items() if k!="member_digests"},
                  "policy":{k:v for k,v in pr.items() if k!="member_digests"}},indent=2))

