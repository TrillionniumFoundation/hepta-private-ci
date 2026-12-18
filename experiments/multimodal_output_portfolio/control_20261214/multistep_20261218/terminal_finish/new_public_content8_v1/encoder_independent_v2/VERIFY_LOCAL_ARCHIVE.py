"""Read-only integrity audit of the original new8 encoder archive; no quality."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/workspace/scratch/81f07e346b54/runtime_public8_artifacts")
PARTIAL = ROOT / "ORIGINAL_ENCODER_RESULTS.zip.partial"
FINAL = ROOT / "ORIGINAL_ENCODER_RESULTS.zip"
EXPECTED_FILES = json.loads(r'''{"LAUNCH.executed.py":{"bytes":5468,"sha256":"28fc97bf608682f2b6ee1f832d119ee4870e7d2e868c4f2757afcd3ed0d21aa3"},"RUNTIME_LIMITS.json":{"bytes":415,"sha256":"9f4d864a4b38648b313bb8d78853b26336ec1f279d3f0d2591dcd429d0a530a6"},"SOURCE_BINDING.json":{"bytes":2493,"sha256":"e90f06dfef85ad800477d4b50a4a6ffd82fe0aa31d3ab0015712c64ef05e59c7"},"results/CLIP_BINDING.json":{"bytes":190782,"sha256":"23065252201057940441bf3fdfecd922de2b51172fee37d3698375275324686c"},"results/ENCODER_AUDIT.npz":{"bytes":159049,"sha256":"08a9af5a880d9afb022b351b199dfee61cec867f6f97f485756a9cd8adc610fb"},"results/ENCODER_BINDING.json":{"bytes":40022,"sha256":"837c8f5c6b88e395adcf620ea41e5f1d543a07d6cb687c0bcfb2ac9916971f47"},"results/EVALUATION_ONLY_COHORTS.json":{"bytes":5343,"sha256":"14228305fedd9a9aa3f82f90ae99c60a81b393cb0b52d00cc53f5f6ca98fb923"},"results/EVALUATION_ONLY_TARGETS.npz":{"bytes":1283394,"sha256":"18df4df9c8be5361aecf4e4f550baa0dbfc09d2bd9a3202bcf2a721e2103c709"},"results/POLICY_INPUT_INDEX.json":{"bytes":4395,"sha256":"f79361b37f63609658794d581fad39541b3aec813da2243acdd76a2362375548"},"results/RESULT.json":{"bytes":30770,"sha256":"03ff00d8fa6209ba14fa3b112ef592eec9201c3c479820efe517790822bb7bb2"},"results/artifact-manifest.json":{"bytes":3105,"sha256":"052af1f12872732622ba2c975949cb15029303b728988c1dad3c6c811cfe94c2"},"results/policy_inputs/cohort_000.npz":{"bytes":46050,"sha256":"eb36ca12b48d2f905c3d936f68f7c9a6e49882753ff6e9d86dd2d57476803b27"},"results/policy_inputs/cohort_001.npz":{"bytes":46050,"sha256":"f708ab15a1c964971565efd1cb605a426c775eca86532f708af6cc5a1170bb30"},"results/policy_inputs/cohort_002.npz":{"bytes":46051,"sha256":"7b96472f8358791a7b944ab10f6ce62f57e40cec5f5777219e5e3f0ef3f3c914"},"results/policy_inputs/cohort_003.npz":{"bytes":46055,"sha256":"03bc14624977a2238baa76508a8720999c00274281640c13aa6be0a1070e6031"},"results/policy_inputs/cohort_004.npz":{"bytes":46054,"sha256":"10f986f9d5e4285334b8be9550961db9082e378653335cda05d846e7edd8e9d6"},"results/policy_inputs/cohort_005.npz":{"bytes":46054,"sha256":"1d496abde1968687afd2454022fd8af53c654865815a517d860de08fc32cffd7"},"results/policy_inputs/cohort_006.npz":{"bytes":46056,"sha256":"073b7703d20eb9336bd761288e4f0deb88294dc1329993697daa07c92f88e644"},"results/policy_inputs/cohort_007.npz":{"bytes":46059,"sha256":"d4a8b7cf3a3e23a7c45caa6e094d7986c43eb966981eaf9d0da1a0437e40d511"},"results/policy_inputs/cohort_008.npz":{"bytes":46069,"sha256":"d049b456f9ceefbbed9ff728ad1a03f113d8eb5db531760c8a48ca08a6627a86"},"results/policy_inputs/cohort_009.npz":{"bytes":46069,"sha256":"27bdcfaf3044496031d049d83e12dda84340e21ac7ac42e97dd9f7b612eaa461"},"results/policy_inputs/cohort_010.npz":{"bytes":46093,"sha256":"23293ce1d6dc35d2072fe8955efddfff5ca626984037cf55ca6bba671fdc5fe0"},"results/policy_inputs/cohort_011.npz":{"bytes":46092,"sha256":"112978a8e9b4bb06cdcfd6871a7675a8de865d0bb0f6d41e5affb87334285b74"},"sources/DESIGN_ZH.md":{"bytes":8029,"sha256":"63339e47bcfe84901b7882d773471b0897ae9a53bfce29f500aa7087d4ee2e85"},"sources/PROTOCOL.json":{"bytes":6356,"sha256":"7832b790e3ed2cd88980f22f86e07e622bfc90f61c61ad11776cd61722644cb9"},"sources/common.py":{"bytes":6645,"sha256":"5d778c89425e8a1c5408e3e56ddab9b48f44faad50f6669fb012a357846c7f59"},"sources/encode_new.py":{"bytes":9412,"sha256":"03171f8eefffb4fa41e66baaf6b27cd4356ef11c6b46847e0f1bc54dfbe23644"},"sources/integrators.py":{"bytes":9759,"sha256":"5b3d929cbaf69626522d6256f598b6806f9d6cb4a06592337cfa236b596ee689"},"sources/prefix_plan.py":{"bytes":9686,"sha256":"aae0324af9648f22ae1be8786bf2733149343131239673b4ed3a6817e77fb6cf"},"sources/run_new.py":{"bytes":12595,"sha256":"1ee4e8562191bfb9053ff3a693c6c58918231d215bb6d9049010fde13dc046f9"}}''')
raw = PARTIAL.read_bytes()
assert len(raw) == 2344488
assert hashlib.sha256(raw).hexdigest() == "e67c4bb88fbfac3ea839a34be7ad9881a09cc10a45d944ee33d0bdb6719783ec"
git_sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
assert git_sha == "9f00dff5fbe3cc0763af116ca599d05b29df3a0f"
members = {}
with zipfile.ZipFile(PARTIAL) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 30
    assert set(names) == set(EXPECTED_FILES)
    assert archive.testzip() is None
    for name in names:
        data = archive.read(name)
        record = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        assert record == EXPECTED_FILES[name], name
        members[name] = record
    manifest = json.loads(archive.read("results/artifact-manifest.json"))
    assert manifest["complete"] is True
    assert len(manifest["files"]) == 19
    for record in manifest["files"]:
        assert members["results/" + record["path"]] == {k: record[k] for k in ("bytes", "sha256")}
    binding = json.loads(archive.read("SOURCE_BINDING.json"))
    for name, expected in binding["source_git_blobs"].items():
        data = archive.read("sources/" + name)
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert actual == expected, name
    result = json.loads(archive.read("results/RESULT.json"))
    assert result["complete"] is True and not result["failures"]
    assert result["generator_calls"] == 0 and result["quality_computed"] is False
    assert result["policy_fitted"] is False and result["new_noise_draws"] == 0
    assert result["training_steps"] == 0
    assert result["entered_batches"] == result["completed_batches"] == {"clip": 1, "encoder": 1}
assert not FINAL.exists()
PARTIAL.rename(FINAL)
report = {
    "schema": "new8-encoder-local-byte-integrity-v1",
    "complete": True, "archive": str(FINAL), "archive_bytes": len(raw),
    "archive_sha256": hashlib.sha256(raw).hexdigest(), "archive_git_blob": git_sha,
    "member_count": len(members), "all_member_crc_sha256_and_sizes_equal": True,
    "all_19_result_manifest_members_equal": True, "all_seven_science_source_blobs_equal": True,
    "result_complete_and_encoding_only": True, "array_interpretation": False,
    "model_or_quality_execution": False, "original_encoder_v1_history_remains_unknown": True,
    "members": members
}
output = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
with (ROOT / "ENCODER_LOCAL_VERIFICATION.json").open("x") as handle:
    handle.write(output)
print(output, end="")

