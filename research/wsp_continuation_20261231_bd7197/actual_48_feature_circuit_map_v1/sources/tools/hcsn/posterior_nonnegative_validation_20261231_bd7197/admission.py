"""Standard-library-only field/source admission. No NumPy, RNG, model or LP import."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE_COMMIT = "93a45fc0561cd4c958dfc37cf56e2a69123aa64d"
MODULE = "tools.hcsn.posterior_nonnegative_validation_20261231_bd7197"
OWN_FILES = ("__init__.py", "admission.py", "contract.py", "run.py", "verify.py", "execute.py",
             "PROTOCOL_ZH.md", "PREDECLARED_PROTOCOL_ZH.md", "SEED_SCHEDULE.json", "SOURCE_MANIFEST.json")

ARCHIVES = {
    "old": ("fields/POSTERIOR_FIELDS.npz", "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"),
    "hcsn": ("fields/HCSN_FIELDS.npz", "2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee"),
    "ewma": ("fields/EWMA_FIELDS.npz", "22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261"),
}
ARCHIVE_ARRAY_KEYS = {
    "old": ("hcsn_prior", "hcsn_posterior_probe", "ewma_prior", "ewma_posterior_probe"),
    "hcsn": ("hcsn_prior", "hcsn_joint_candidate"),
    "ewma": ("ewma_prior", "ewma_joint_candidate"),
}
EVIDENCE = {
    "hcsn": ("evidence/HCSN_QUALIFICATION.json", "1dffabd57ef13895019ec3f790645689165c9f943f471781757e81cc1f2eec8e"),
    "ewma": ("evidence/EWMA_QUALIFICATION.json", "ef997fcdeaf0c88562ef22b57c72023291049b0438084cf184eb3341c9cd95e6"),
    "independent": ("evidence/INDEPENDENT_RECOVERY_REVIEW.json", "b69151163ae7531edb8fdf2f74efb8fb3dc9b0afad01fe81a290b4e54aa2d504"),
}
ARRAYS = {
    "hcsn_parent": ("old", "hcsn_prior", "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"),
    "ewma_parent": ("old", "ewma_prior", "34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"),
    "hcsn_mixed_sign_control": ("old", "hcsn_posterior_probe", "d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd"),
    "ewma_mixed_sign_control": ("old", "ewma_posterior_probe", "0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7"),
    "hcsn_nonnegative_residual": ("hcsn", "hcsn_joint_candidate", "3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"),
    "ewma_nonnegative_residual": ("ewma", "ewma_joint_candidate", "8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"),
}
REPRESENTATIONS = ("hcsn", "ewma")
PARENTS = {r: r+"_parent" for r in REPRESENTATIONS}
CONTROLS = {r: r+"_mixed_sign_control" for r in REPRESENTATIONS}
PRIMARY = {r: r+"_nonnegative_residual" for r in REPRESENTATIONS}


def expected_admission():
    roles = {}
    for r in REPRESENTATIONS:
        for role, method in (("parent", PARENTS[r]), ("fixed_old_mixed_sign_control", CONTROLS[r]),
                             ("sole_qualified_new_candidate", PRIMARY[r])):
            archive, key, digest = ARRAYS[method]
            roles[method] = dict(representation=r, role=role, archive=archive, array_key=key,
                                 array_sha256=digest, shape=[2, 48], dtype="<f4", bytes=384)
    return dict(schema="hepta.posterior-nonnegative-field-admission.bd7197.v1",
        archives={k:dict(path=v[0],sha256=v[1]) for k,v in ARCHIVES.items()},
        evidence={k:dict(path=v[0],sha256=v[1]) for k,v in EVIDENCE.items()}, roles=roles,
        fixed_candidate_count=2, field_selection=False, original_constraints_per_representation=354,
        original_stored_two_row_rms_l1_budget=4,
        saved_row_qualification_is_not_unseen_validation=True)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _read_relative(base, relative):
    item=Path(relative)
    if item.is_absolute() or ".." in item.parts:
        raise ValueError("Relative admission asset path without parent traversal required")
    path=base/item
    if path.is_symlink() or not path.is_file():
        raise ValueError("Regular admission file required")
    path.resolve().relative_to(base.resolve())
    return path.read_bytes()


def load_admission(path):
    path=Path(path).resolve()
    raw=path.read_bytes()
    manifest=json.loads(raw)
    if manifest != expected_admission():
        raise ValueError("Exactly the frozen six roles, three archives and three qualification records required")
    payloads={}
    for definitions in (ARCHIVES,EVIDENCE):
        for key,(relative,sha) in definitions.items():
            data=_read_relative(path.parent,relative)
            if digest(data)!=sha:
                raise ValueError("Frozen admission asset changed: "+relative)
            payloads[relative]=data
    review=json.loads(payloads[EVIDENCE["independent"][0]])
    if not (review["review_pass"] is True and review["qualified_fields"]==list(REPRESENTATIONS)
            and review["original_failure_preserved"] is True
            and review["owner_result_sha256"]=="aea97c41cb8f4b85c9e19b280f388a50490b6d80c5684e795d9230ade20a5cbe"):
        raise ValueError("The completed independent saved-row qualification is absent")
    for r in REPRESENTATIONS:
        report=json.loads(payloads[EVIDENCE[r][0]])
        guard,stored=report["original_guard_check"],report["stored_check"]
        probe=review["probes"][r]
        array=ARRAYS[PRIMARY[r]]
        if not (report["representation"]==r and report["status"]=="completed"
                and report["accepted"] is True and report["guard_completed"] is True
                and report["head_readout_rows_completed"]==354
                and report["fields_archive_sha256"]==ARCHIVES[r][1]
                and report["candidate_array_sha256"]==array[2] and report["field_key"]==array[1]
                and report["actual_field_shape"]==[2,48] and report["actual_field_dtype"]=="<f4"
                and report["candidate_bytes"]==384):
            raise ValueError("The actual candidate words are not bound to the completed original guard")
        if not (guard["protected_rows"]==354 and guard["accepted"] is True
                and guard["exact_stored_margin_pass"] is True and guard["stored_metric_budget_pass"] is True
                and guard["stored_metric_budget"]==4 and guard["failed_margin_rows"]==[]
                and guard["observed_readout_values_inside_error_bounds"] is True
                and guard["minimum_certified_excess"]>=0):
            raise ValueError("The original 354 margin/enclosure/budget gate failed")
        if not all(stored[k] is True for k in ("accepted","stored_budget_pass","new_and_parent_rows_centered",
               "effective_q_a_nonnegative","q_pair_antisymmetric","original_guard_metric_matches_two_row_cost")):
            raise ValueError("Actual F32 subspace or absolute two-row budget gate failed")
        if not 0 <= Fraction(stored["actual_two_output_absolute_cost_exact"]) <= 4:
            raise ValueError("The exact saved two-row cost exceeds the original budget")
        if not (probe["qualified"] is True and probe["candidate_available"] is True
                and probe["actual_fields_archive_sha256"]==ARCHIVES[r][1]
                and probe["qualification_sha256"]==EVIDENCE[r][1]
                and probe["candidate_array_sha256"]==array[2]
                and probe["original_constraints_exactly_verified"]==354
                and probe["all354_original_mu_rows_checked"] is True
                and probe["gamma99_and196_min_subnormal_guard_recomputed"] is True
                and probe["f32_materialization_all96_words_verified"] is True
                and probe["q_nonnegative_and_antisymmetric"] is True
                and probe["guard_failed_rows"]==[]):
            raise ValueError("Independent frozen-byte qualification does not match the candidate")
    identity=dict(admission_manifest_sha256=digest(raw),
        asset_sha256={name:digest(data) for name,data in sorted(payloads.items())}, roles=manifest["roles"])
    return manifest,payloads,identity


def snapshot_admission(path,destination):
    manifest,payloads,identity=load_admission(path)
    destination=Path(destination)
    destination.mkdir(parents=True,exist_ok=False)
    for relative,data in payloads.items():
        target=destination/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as handle: handle.write(data)
    target=destination/"ADMISSION.json"
    with target.open("xb") as handle: handle.write(Path(path).read_bytes())
    if load_admission(target)[2]!=identity:
        raise ValueError("Admission snapshot changed")
    return target,identity


def fingerprint():
    manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    if tuple(manifest["own_sources"])!=OWN_FILES or manifest["historical_base_commit"]!=BASE_COMMIT:
        raise ValueError("Frozen source inventory changed")
    result={}
    for item in manifest["dependencies"]:
        actual=digest((ROOT/item["path"]).read_bytes())
        if actual!=item["sha256"]:
            raise ValueError("Frozen dependency changed: "+item["path"])
        result[item["path"]]=actual
    for name in OWN_FILES:
        result[str((HERE/name).relative_to(ROOT))]=digest((HERE/name).read_bytes())
    return result


def source_freeze_value(admission_path):
    identity=load_admission(admission_path)[2]
    return dict(schema="hepta.posterior-nonnegative-validation-source-freeze.bd7197.v1",
        historical_base_commit=BASE_COMMIT,new_source_git_commit=None,
        source_sha256=fingerprint(),admission_identity=identity,
        seed_schedule_sha256=digest((HERE/"SEED_SCHEDULE.json").read_bytes()),
        status_at_freeze="NO_REGISTERED_OBSERVATIONS_GENERATED",
        source_identity_is_content_digest=True)


def verify_source_freeze(expected_sha,admission_path):
    raw=(HERE/"SOURCE_FREEZE.json").read_bytes()
    if len(expected_sha)!=64 or digest(raw)!=expected_sha:
        raise ValueError("Full actual source-freeze SHA256 required")
    if json.loads(raw)!=source_freeze_value(admission_path):
        raise ValueError("Source, admission or seed schedule no longer matches the explicit freeze")
    return dict(source_freeze_sha256=expected_sha,historical_base_commit=BASE_COMMIT,
                new_source_git_commit=None)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Metadata-only admission/source freeze; no observation generation")
    parser.add_argument("--fields",required=True)
    parser.add_argument("--write-source-freeze",action="store_true")
    args=parser.parse_args()
    value=source_freeze_value(args.fields)
    if args.write_source_freeze:
        target=HERE/"SOURCE_FREEZE.json"
        with target.open("xb") as handle:
            handle.write((json.dumps(value,indent=2,ensure_ascii=False)+"\n").encode())
        print(json.dumps(dict(source_freeze_sha256=digest(target.read_bytes()),path=str(target),
                             source_file_count=len(value["source_sha256"]),registered_observations=0)))
    else:
        print(json.dumps(value,indent=2))
