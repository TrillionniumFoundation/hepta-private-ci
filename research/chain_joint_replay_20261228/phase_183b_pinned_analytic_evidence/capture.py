"""Local source audit. Python sources are parsed as syntax trees only."""
import ast
import base64
import hashlib
import json
import lzma
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCI = "experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228/"
RES = "research/ndu_portfolio_audit_20261228/"
HCSN = "tools/hcsn/linear_work_scan_20261228/"
ENTRY = SCI.replace("/",".")+"qualify"
PUBLIC = "GENERAL_NDU_PUBLIC_EXECUTION_RECEIPT.json"
EARLIER = "R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json"
ADDENDUM = "RUNTIME_COUNTERS_ADDENDUM.json"
RAW = (
    "ARTIFACTS_SHA256.json", "CLOUD_VERIFICATION.json", "INDEPENDENT_REVIEW.json",
    "LOCAL_COLAB_COMPARISON.json", "LOCAL_EXECUTION_RECEIPT.json", "independent_review.log",
    "qualification_colab.json", "qualification_local.json", "qualification_stderr.log",
    "qualification_stdout.log",
)
OLD = "89d163d27b29ea433cd22a4e784b2340d008d18f"
NEW = "d58520d330c6fe5e2c3a0eb58db904da898f3b6e"
CHAIN_HEAD = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
DELTA = "ec5c1d42e554e3a6de4b407104ba7e787caab25883edaa1a4bcf31c046e856c1"
EARLIER_SHA = "686f32625b2f49675d2ddb22a64e8279c959a7174f487a40b21b16da14c8e24b"
CROSS_SHA = "7021a99b6321d46c6e3117017d2a129326ccf0e066c43dbd8360967162681645"
PINS = {"mains178.json":"5767df3d84795a29a881332dd6a75b22040c91f54bda60460a7d70fd3bba370c",
        "mains183.json":"863a49fc50a973707a07b2034009c8fc2063a34eedfe66324cb8cc0d84052a43",
        "cross169/result.json":CROSS_SHA,
        "delta183.json":DELTA}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def desc(raw):
    return dict(bytes=len(raw),sha256=sha(raw))


def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def dump(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("ascii")


def pick(obj, fields):
    return {k:obj[k] for k in fields.split()}


def syntax(raw):
    tree = ast.parse(raw)
    modules = set()
    names = {}
    calls = {}
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            modules.update(x.name for x in n.names)
        if isinstance(n,ast.ImportFrom):
            modules.add("."*n.level+(n.module or ""))
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)):
            names.setdefault(n.name,[]).append(n.lineno)
        if isinstance(n,ast.Call):
            s = ast.unparse(n.func)
            if s.endswith((".step",".backward",".grad",".gradcheck",".gradgradcheck",
                           ".load_state_dict",".closed_gradient",".adjoint_gradient")):
                calls.setdefault(s,[]).append(n.lineno)
    return {"imports": sorted(modules), "definitions": names, "calls":calls}


def collect(root=HERE.parent):
    frozen = {}
    for name,pin in PINS.items():
        raw = (root/name).read_bytes()
        check(sha(raw)==pin, name)
        frozen[name] = raw.decode()
    change = json.loads(frozen["delta183.json"])
    content = {}
    for f in change["files"]:
        name = f["filename"]
        raw = (root/"new183"/name).read_bytes()
        check(f["status"] == "added" and blob(raw) == f["sha"], "Git blob "+name)
        content[name] = raw
    for name in RAW:
        frozen[SCI+name] = content[SCI+name].decode()
    prior = (root/"new178/root"/EARLIER).read_bytes()
    check(sha(prior)==EARLIER_SHA, "earlier receipt")
    receipts = {EARLIER:prior, PUBLIC:content[RES+PUBLIC]}
    aggregate = json.loads(content[RES+ADDENDUM])
    counters = {}
    check(len(aggregate["records"])==2,"counter snapshot count")
    for item in aggregate["records"]:
        name = item["original_public_receipt_filename"]
        record = json.loads(receipts[name])
        check(item["request_id"] == record["request_id"] and
              item["original_public_receipt_sha256"] == sha(receipts[name]),"counter pairing")
        counters[name] = dict(
            original=pick(record,"runtime_submit_attempts kernel_submit_attempts science_submit_attempts release_phase release_submit_attempts"),
            addendum=pick(item,"original_public_receipt_sha256 original_kernel_submit_attempts_field original_field_snapshot_phase phase_counters final_kernel_submit_attempts final_kernel_counter_source"))
    published = json.loads(receipts[PUBLIC])
    public = pick(published,"schema provider state outcome source_sha256 source_bytes actual_spec missing_expected_artifacts artifact_manifest phase_elapsed_seconds phase_exit_codes bundle_all_passed qualification_steps scientific_source_sha256 qualification_elapsed_seconds runtime")
    proof = content[RES+"GENERAL_NDU_SENSITIVITY_ZH.md"]
    review = content[RES+"GENERAL_NDU_PROOF_REVIEW_ZH.md"].decode()
    check(sha(proof) in review and str(len(proof)) in review, "proof scope")
    check("没有修改原证明或运行数值资格" in review, "review scope")
    profile = content[HCSN+"SECOND_ORDER_PROFILE.md"].decode()
    external = "ea633cd4468bfcc6c665e06f5a23df416197a3768960e14809b572beff97ec7f"
    check(external in profile and "51 项检查" in profile and "626 个参数" in profile, "profile")
    check("接点" in profile and "光滑分支内部" in profile, "smoothness condition")
    records = {k:dict(**desc(v), git=blob(v)) for k,v in content.items()}
    readme = json.loads(content[SCI+"INDEPENDENT_REVIEW.json"])["readme_review"]["sha256"]
    check(readme != sha(content[SCI+"README_ZH.md"]), "earlier README has its own identity")
    data = dict(records=records, public=public, counters=counters,
                proof_review_mentions=desc(proof), earlier_review_readme_sha256=readme,
                external_profile_reference=dict(sha256=external, checks=51, parameters=626),
                python={k:syntax(v) for k,v in content.items() if k.endswith(".py")})
    return {"sources.json":dump(data),"evidence.xz64":base64.b64encode(lzma.compress(dump(frozen)))+b"\n"}


if __name__ == "__main__":
    for key, val in collect().items():
        print(key,len(val),sha(val))
        with (HERE/key).open("xb") as f:
            f.write(val)
