"""Pack original twelve Colab returns and the separately retained local supplement."""

import datetime
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "research/hcsn_boundary_only_20261219"
EVIDENCE = BASE / "qvi_unknown_state_v1/cloud/evidence_8ed2"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    groups = {seed: [] for seed in (6203, 8201, 8202, 8203)}
    cases = {seed: [] for seed in groups}
    for identity_path in sorted(EVIDENCE.glob("*/CASE_IDENTITY.json")):
        identity = json.loads(identity_path.read_text())
        seed = identity["seed"]
        if seed not in groups:
            continue
        case_id = identity["case_id"]
        admitted = BASE / "audit/cloud_admitted" / case_id
        admission = json.loads((admitted / "MAIN_ADMISSION.json").read_text())
        if identity["request_id"] != admission["request_id"]:
            raise ValueError("Case/request admission differs")
        archive = identity_path.parent / next(name for name in identity["declared_artifacts"] if name.endswith(".zip"))
        if digest(archive) != admission["archive_sha256"]:
            raise ValueError("Original archive differs from independent admission")
        with zipfile.ZipFile(archive) as bundle:
            if bundle.testzip() is not None:
                raise ValueError("Original archive CRC failure")
        entries = [identity_path, identity_path.parent / "COLLECTION_RECEIPT.json",
                   ROOT / identity["local_source"], admitted / "MAIN_ADMISSION.json"]
        entries += [identity_path.parent / name for name in identity["declared_artifacts"]]
        entries += [path for path in (identity_path.parent / "provider_stdout.log",
                    identity_path.parent / "provider_stderr.log", admitted / "MAIN_INPUT_ADMISSION.json") if path.exists()]
        groups[seed].extend(entries)
        cases[seed].append({"case_id": case_id, "request_id": identity["request_id"],
                            "archive_sha256": admission["archive_sha256"]})
    first = EVIDENCE / "level0"
    first_admission = BASE / "audit/cloud_admitted/development_seed6203_level0/MAIN_ADMISSION.json"
    first_plan = json.loads((first / "PLAN_INTENT.json").read_text())
    first_provider = json.loads((first / "COLLECTION_RECEIPT.json").read_text())
    first_archive = first / "unknown_state_development_seed6203_level0.zip"
    first_capsule = BASE / "qvi_unknown_state_v1/cloud/capsules_8ed2a476e0b3_development_r2/unknown_state_development_seed6203_level0.py"
    if (digest(first_archive) != json.loads(first_admission.read_text())["archive_sha256"]
            or digest(first_capsule) != first_plan["expected_source_sha256"]
            or first_provider["request_id"] != "hcsn-us-v2-8ed2-dev6203-l0-d20a"):
        raise ValueError("Original first-case admission differs")
    groups[6203] += [path for path in first.iterdir() if path.is_file() and not path.is_symlink()]
    groups[6203] += [first_admission, first_capsule, EVIDENCE / "FIRST_CASE_ADMISSION.json"]
    cases[6203].append({"case_id": "development_seed6203_level0", "request_id": first_provider["request_id"],
                        "archive_sha256": digest(first_archive),
                        "admission_format": "Original first-case record retained unchanged"})
    for seed in groups:
        expected = {("development" if seed == 6203 else "qualification") + "_seed%d_level%d" % (seed, level)
                    for level in (0, 1, 2)}
        if len(cases[seed]) != 3 or {entry["case_id"] for entry in cases[seed]} != expected:
            raise ValueError("Incomplete or repeated original case matrix")
    local = BASE / "audit/local_fallback_q8201_l1_d20a"
    groups[8201] += [path for path in local.iterdir() if path.is_file() and not path.is_symlink()]
    groups[8201] += list(local.glob("*/record/MAIN*ADMISSION.json"))
    groups[8201] += [BASE / "audit" / name for name in ("LOCAL_FALLBACK_ARITHMETIC_20261221.json",
        "LOCAL_FALLBACK_8201_LEVEL1_INTENT.json", "COLAB_REPLICATION_8201_LEVEL1_INTENT.json",
        "CROSS_PROVIDER_INPUT_COMPARISON_20261221.json")]
    groups[8201] += [EVIDENCE / "batches/wave2/Q8201_L1_RECONCILED_REJECTION.json"]
    groups[6203] += [BASE / "audit/cloud_admitted" / name for name in (
        "WAVE3_AVAILABLE_ARITHMETIC_REVIEW.json", "Q8203_LEVEL2_ARITHMETIC_REVIEW.json",
        "Q8201_LEVEL1_REPLICA1_ARITHMETIC_REVIEW.json")]
    groups[6203] += [BASE / "audit" / name for name in ("UNKNOWN_STATE_FULL_COHORT_20261221.json",
        "COMPUTE_DISCOVERY_20261221_R2.json", "CLOUD_ADMITTED_EXTRACTION_COMPACTION_20261221.json")]
    groups[6203] += [EVIDENCE / name for name in ("AUTHORIZATION_AND_IDENTITIES.json",
        "PUBLISHED_FREEZE_VERIFICATION.json", "QUALIFICATION_AUTHORIZATION.json", "FIXED_ACCOUNT_SCHEDULE_AMENDMENT.json")]
    archives = []
    for seed, paths in groups.items():
        members = []
        output = BASE / "audit" / ("RAW_UNKNOWN_STATE_SEED%d_20261221.zip" % seed)
        with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
            for path in sorted(set(paths)):
                if not path.is_file() or path.is_symlink():
                    raise ValueError("Only retained regular files may be packed")
                raw, name = path.read_bytes(), path.relative_to(ROOT).as_posix()
                members.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
                bundle.writestr(name, raw, compress_type=zipfile.ZIP_STORED if path.suffix == ".zip" else zipfile.ZIP_DEFLATED)
            manifest = {"schema": "hcsn.unknown-state.seed-archive.v1", "seed": seed,
                "recorded_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "source_commit": "8ed2a476e0b334a78713bdf7a38d16776d40b95e",
                "capsule_manifest_commit": "d20a502a01a18cb7c8b9f10096d9db206c5aa7a9",
                "cases": cases[seed], "includes_separate_local_supplement": seed == 8201,
                "members": members, "self_excluded": True,
                "scope": "Original returned archives preserved byte-for-byte with provider/source/input admissions and exact captured source capsules. No fitter, model or experimental RNG executed while packing."}
            bundle.writestr("ARCHIVE_MANIFEST.json", json.dumps(manifest, indent=2) + "\n")
        with zipfile.ZipFile(output) as bundle:
            if bundle.testzip() is not None:
                raise ValueError("Delivery archive CRC failure")
            for member in members:
                raw = bundle.read(member["path"])
                if len(raw) != member["bytes"] or hashlib.sha256(raw).hexdigest() != member["sha256"]:
                    raise ValueError("Packed source bytes differ")
        receipt = {"path": str(output.relative_to(ROOT)), "bytes": output.stat().st_size,
                   "sha256": digest(output), "members": len(members) + 1, "seed": seed,
                   "cases": 3, "local_supplement": seed == 8201}
        with output.with_suffix(".json").open("x") as stream:
            json.dump(receipt, stream, indent=2)
            stream.write("\n")
        archives.append(receipt)
    print(json.dumps(archives))


if __name__ == "__main__":
    main()
