"""Strict separated past-only bank reader; no future file is accepted."""
import copy
from pathlib import Path
import time

from shared_capture_joint_v1.prepare_capture_inputs import typed_digest
from . import bank_contract as contract
from .bank_io import decoded,digest,identity,read_exact,verify_after
from .return_contract import FEATURE_SPEC,SCORE_SPEC,features_from_past,validate_features

COMMON_KEYS={"source_declaration","source_digest","source_freeze_sha256","dataset_manifest",
    "feature_schema_digest","score_rule_digest","requests","is_private",
    "selection_fixed_before_execution","development_heldout","new_semantic_alignment"}
ROW_KEYS={"request_id","split","capture_id","capture_index","window_start","past_sha256",
    "image_sha256","past_frame_sha256","input_tensor_digests","features"}
TERMINAL_ROW_KEYS=ROW_KEYS|{"future_sha256","future_frame_sha256"}

def pin(value):
    if (type(value) is not dict or set(value)!={"bytes","sha256"}
            or type(value["bytes"]) is not int or not 0<value["bytes"]<=4*1024*1024
            or not contract.hex64(value["sha256"])):
        raise ValueError("bounded complete file identity")

def validate_common(manifest,source_freeze_sha256,terminal=False):
    if (manifest["source_declaration"]!=contract.source_declaration()
            or manifest["source_digest"]!=digest(contract.source_declaration())
            or manifest["source_freeze_sha256"]!=source_freeze_sha256
            or manifest["dataset_manifest"]!=contract.BANK_MANIFEST
            or manifest["feature_schema_digest"]!=digest(FEATURE_SPEC)
            or manifest["score_rule_digest"]!=digest(SCORE_SPEC)
            or manifest["is_private"] is not True or manifest["selection_fixed_before_execution"] is not True
            or manifest["development_heldout"] is not True or manifest["new_semantic_alignment"] is not False):
        raise ValueError("unchanged original development-bank and frozen rules")
    rows=manifest["requests"]
    if type(rows) is not list or len(rows)!=34:raise ValueError("34 original captures")
    for row,expected in zip(rows,contract.requests()):
        if type(row) is not dict or set(row)!=(TERMINAL_ROW_KEYS if terminal else ROW_KEYS):
            raise ValueError("exact request identity fields")
        if ({k:row[k] for k in expected}!=expected or type(row["capture_index"]) is not int
                or type(row["window_start"]) is not int):raise ValueError("fixed window/order")
        for key in (("past_sha256","future_sha256","image_sha256") if terminal else ("past_sha256","image_sha256")):
            if not contract.hex64(row[key]):raise ValueError("current-capture raw identity")
        for key in (("past_frame_sha256","future_frame_sha256") if terminal else ("past_frame_sha256",)):
            if type(row[key]) is not list or len(row[key])!=4 or not all(contract.hex64(v) for v in row[key]):
                raise ValueError("four ordered same-capture frame identities")
        if (type(row["input_tensor_digests"]) is not dict or
                set(row["input_tensor_digests"])!=set(contract.KINDS)
                or not all(contract.hex64(v) for v in row["input_tensor_digests"].values())):
            raise ValueError("both actual normalized current-input identities")
        validate_features(row["features"])
    return rows

def validate_file_map(files,labels):
    expected={label+"."+split+".u8":len(contract.BANK["splits"][split])*(784 if label=="IMAGE" else 12288)
        for split in contract.SPLITS for label in labels}
    if type(files) is not dict or set(files)!=set(expected):raise ValueError("separate exact raw-file whitelist")
    for name,row in files.items():
        pin(row)
        if row["bytes"]!=expected[name]:raise ValueError("fixed per-capture raw byte count")

class PolicyInputs:
    def __init__(self,root,manifest_sha256,source_freeze_sha256):
        self.root=Path(root).resolve();self.observed={};self.read_log=[]
        self.feature_verification_seconds=0.0;self.feature_verifications=0
        raw=read_exact(self.root/"POLICY_MANIFEST.json",observed=self.observed)
        self.manifest_identity=identity(raw)
        if self.manifest_identity["sha256"]!=manifest_sha256:raise ValueError("external policy manifest pin")
        m=decoded(raw)
        if (set(m)!=COMMON_KEYS|{"schema","files","model_assets","model_asset_manifest",
                "current_raw_views_are_separate_from_model_asset_provenance","future_values_allowed"}
                or m["schema"]!="hepta.shared-conditional-policy-inputs.v1" or m["future_values_allowed"] is not False
                or m["model_asset_manifest"]!=contract.MODEL_INPUT_MANIFEST
                or m["current_raw_views_are_separate_from_model_asset_provenance"] is not True):
            raise ValueError("past-only policy input profile")
        rows=validate_common(m,source_freeze_sha256)
        validate_file_map(m["files"],("PAST","IMAGE"))
        if set(m["model_assets"])!=set(contract.MODEL_ASSET_NAMES):raise ValueError("only exact selected model assets")
        self.model_assets_root=self.root/"model_assets"
        if (set(p.name for p in self.root.iterdir())!=set(m["files"])|{"POLICY_MANIFEST.json","model_assets"}
                or set(p.name for p in self.model_assets_root.iterdir())!=set(contract.MODEL_ASSET_NAMES)):
            raise ValueError("no future, historical raw, or unlisted inputs in policy package")
        for name,row in m["model_assets"].items():
            pin(row);read_exact(self.model_assets_root/name,row,observed=self.observed)
        for name,row in m["files"].items():
            path=self.root/name
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=row["bytes"]:
                raise ValueError("bounded exact prepared past-only file")
        self.manifest=m;self.rows={r["request_id"]:r for r in rows}
        self.source_digest=m["source_digest"];self.feature_schema_digest=m["feature_schema_digest"]

    def request(self,request_id):
        if request_id not in self.rows:raise ValueError("fixed request unavailable")
        return copy.deepcopy(self.rows[request_id])

    def raw(self,request_id,kind):
        row=self.request(request_id)
        if kind not in contract.KINDS:raise ValueError("two real views only")
        label="IMAGE" if kind=="image" else "PAST";width=784 if kind=="image" else 12288
        name=label+"."+row["split"]+".u8"
        raw=read_exact(self.root/name,self.manifest["files"][name],observed=self.observed)
        start=row["capture_index"]*width;selected=raw[start:start+width]
        expected=row["image_sha256" if kind=="image" else "past_sha256"]
        if identity(selected)["sha256"]!=expected:raise ValueError("exact current-capture past slice")
        if typed_digest(selected,kind)!=row["input_tensor_digests"][kind]:
            raise ValueError("prepared typed current-capture normalization changed")
        if kind=="video":
            if [identity(selected[t*3072:(t+1)*3072])["sha256"] for t in range(4)]!=row["past_frame_sha256"]:
                raise ValueError("past frame order differs")
            started=time.perf_counter();feature=features_from_past(selected)
            self.feature_verification_seconds+=time.perf_counter()-started
            self.feature_verifications+=1
            if feature!=row["features"]:raise ValueError("current feature is not derived from current past")
            if identity(contract.derive_image(selected))["sha256"]!=row["image_sha256"]:
                raise ValueError("image is not the fixed same-capture known-past view")
        self.read_log.append(dict(request_id=request_id,kind=kind,file=name,
            verified_container_bytes=len(raw),returned_bytes=len(selected),returned_sha256=expected))
        return selected

    def verify_unchanged(self):
        after=verify_after(self.observed)
        if any("FUTURE" in Path(p).name for p in after):raise ValueError("future payload crossed policy reader")
        return after
