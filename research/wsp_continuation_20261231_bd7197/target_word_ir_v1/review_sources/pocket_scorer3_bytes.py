# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Saved Pocket scorer3 A plans; source draft, no import-time experiment."""
from dataclasses import dataclass, field
from hashlib import sha256
import json
import struct

A_NAME="model.scorer.3.A"
B_NAME="model.scorer.3.B"
FACTOR_NAMES=("model.scorer.1.A","model.scorer.1.B",A_NAME,B_NAME,
              "model.act_head.2.A","model.act_head.2.B")
CHILD_SHA="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
PARENT_SHA="52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"
BASE_SHA="9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
SNAPSHOT_SHA="1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac"
PARENT_SCORER3_SHA="e24759b2dfe6a7ebe00455aee6d4a81f533ebf517aa8aec2010ad312c343e929"
SELECTED={
 "DIRECT_RIDGE":"02c7c02a25a8326ebc491ac0e3d96f202359c561bee89feec25ad152e4132d86",
 "BP_FIXED_BRIER":"9b2b4be00825c0767f614de6eb310839bd8605f10d63eeb6309b119152f40ceb"}
PARSER_SHA="c0c274e9552edfb15e48c8c25bbd7d92529c2b8bf8ad896a0db73842d73fad1a"
MODEL_SOURCE_SHA="64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d"
ORACLE_SOURCE_SHA="dcbb60e8ed90e3e255ac8a362251d0c561770b479b50e3741037cbf31b77d42f"
EXPONENT=0x7f800000

class BindingError(ValueError):
    pass

def need(ok, code):
    if not ok: raise BindingError(code)

def digest(raw):
    return sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def finite_words(raw):
    need(type(raw) is bytes and len(raw)%4==0,"F32_BYTE_EXTENT")
    values=tuple(x[0] for x in struct.iter_unpack("<I",raw))
    need(all(w&EXPONENT!=EXPONENT for w in values),"NONFINITE_F32_WORD")
    return values

def exact_descriptor(raw):
    return {"bytes":len(raw),"sha256":digest(raw)}

@dataclass(frozen=True)
class FixedPlan:
    name: str
    before_adapter: bytes = field(repr=False)
    selected_adapter: bytes = field(repr=False)
    before_a: bytes = field(repr=False)
    selected_a: bytes = field(repr=False)
    a_start: int
    a_end: int
    edits: tuple
    snapshot_manifest_raw: bytes = field(repr=False)
    binding_json: bytes

    def __post_init__(self):
        need(self.name in SELECTED and type(self.before_adapter) is bytes
             and type(self.selected_adapter) is bytes
             and len(self.before_adapter)==len(self.selected_adapter)==9988
             and digest(self.before_adapter)==CHILD_SHA
             and digest(self.selected_adapter)==SELECTED[self.name],
             "FIXED_PLAN_FULL_RAW_IDENTITIES")
        need(type(self.snapshot_manifest_raw) is bytes
             and digest(self.snapshot_manifest_raw)==SNAPSHOT_SHA,"FIXED_PLAN_SNAPSHOT")
        hsize=struct.unpack_from("<Q",self.before_adapter)[0]
        need(8<=8+hsize<=len(self.before_adapter),"FIXED_PLAN_HEADER_SIZE")
        header=json.loads(self.before_adapter[8:8+hsize])
        d=header[A_NAME];lo,hi=d["data_offsets"]
        need(d["dtype"]=="F32" and d["shape"]==[1,768]
             and type(self.a_start) is int and type(self.a_end) is int
             and (self.a_start,self.a_end)==(8+hsize+lo,8+hsize+hi)
             and self.a_end-self.a_start==3072,"FIXED_PLAN_REAL_A_SPAN")
        need(self.before_adapter[self.a_start:self.a_end]==self.before_a
             and self.selected_adapter[self.a_start:self.a_end]==self.selected_a
             and self.before_adapter[:self.a_start]==self.selected_adapter[:self.a_start]
             and self.before_adapter[self.a_end:]==self.selected_adapter[self.a_end:],
             "FIXED_PLAN_UNCHANGED_NON_A_BYTES")
        expected=tuple((i,a,b) for i,(a,b) in enumerate(
            zip(finite_words(self.before_a),finite_words(self.selected_a))) if a!=b)
        need(type(self.edits) is tuple and self.edits==expected
             and 1<=len(expected)<=768,"FIXED_PLAN_EXACT_WRITE_SET")
        b=json.loads(self.binding_json)
        need(self.binding_json==canonical(b)
             and b["initial_sha256"]==digest(self.before_a)
             and b["selected_a_sha256"]==digest(self.selected_a)
             and b["selected_adapter_sha256"]==SELECTED[self.name]
             and b["a_span"]==[self.a_start,self.a_end],"FIXED_PLAN_DATA_BINDING")
        snapshot=json.loads(self.snapshot_manifest_raw)
        entries={x["name"]:x for x in snapshot["tensors"]}
        for layer,key in (("scorer.1","parent_scorer_1"),("scorer.3","parent_scorer_3"),
                          ("act_head.2","parent_act_head_2")):
            item=entries[key]
            need(b["parent_effective_anchors"][layer]==
                 {k:item[k] for k in ("sha256","bytes","shape")},"FIXED_PLAN_PARENT_ANCHORS")
        for key,anchor in b["base_and_bias_anchors"].items():
            need(anchor=={k:entries[key][k] for k in ("sha256","bytes","shape")},
                 "FIXED_PLAN_BASE_BIAS_ANCHORS")

    @property
    def binding(self):
        return json.loads(self.binding_json)

    def assemble_native_output(self, native_a, *, restoring=False):
        expected=self.before_a if restoring else self.selected_a
        need(type(native_a) is bytes and len(native_a)==3072 and native_a==expected,
             "NATIVE_A_OUTPUT_NOT_FROZEN_FULL_WORDS")
        raw=bytearray(self.before_adapter)
        raw[self.a_start:self.a_end]=native_a
        result=bytes(raw)
        target=self.before_adapter if restoring else self.selected_adapter
        need(result==target,"FULL_SAFETENSORS_NATIVE_OUTPUT_IDENTITY")
        return result

    def inverse_edits(self):
        return [[i,new,old] for i,old,new in self.edits]

def make_fixed_plan(adapter_parser, child_raw, selected_raw, selection_name,
                    snapshot_manifest_raw, *, parser_source_sha256):
    """Root binds the real parser before import; digest is only a redundant check."""
    need(parser_source_sha256==PARSER_SHA,"ORIGINAL_PARSER_SOURCE")
    need(selection_name in SELECTED,"ONLY_TWO_ALREADY_SELECTED_CANDIDATES")
    need(type(child_raw) is bytes and len(child_raw)==9988 and digest(child_raw)==CHILD_SHA,
         "STARTING_CHILD_FULL_ADAPTER")
    need(type(selected_raw) is bytes and len(selected_raw)==9988
         and digest(selected_raw)==SELECTED[selection_name],"SELECTED_FULL_ADAPTER")
    need(type(snapshot_manifest_raw) is bytes and digest(snapshot_manifest_raw)==SNAPSHOT_SHA,
         "ORIGINAL_PARENT_SNAPSHOT_MANIFEST")
    child=adapter_parser.parse(child_raw)
    candidate=adapter_parser.parse(selected_raw)
    need(set(child.tensors)==set(candidate.tensors)==set(FACTOR_NAMES),"EXACT_SIX_FACTOR_DOMAIN")
    need(child.header_bytes==candidate.header_bytes
         and child_raw[:child.header_bytes]==selected_raw[:candidate.header_bytes],
         "ORIGINAL_SAFETENSORS_HEADER_UNCHANGED")
    for name in FACTOR_NAMES:
        x,y=child.tensors[name],candidate.tensors[name]
        need((x.shape,x.start,x.end)==(y.shape,y.start,y.end),"ORIGINAL_TENSOR_SPANS")
        finite_words(x.raw);finite_words(y.raw)
        if name!=A_NAME:need(x.raw==y.raw,"OTHER_FIVE_FACTORS_UNCHANGED")
    a,b=child.tensors[A_NAME],child.tensors[B_NAME]
    ca=candidate.tensors[A_NAME]
    need(a.shape==(1,768) and b.shape==(1,1) and len(a.raw)==3072 and len(b.raw)==4,
         "SCORER3_RANK_ONE_FIXED_FACTOR_SHAPES")
    need(finite_words(b.raw)[0]&0x7fffffff!=0,"FIXED_B_NONZERO_INCLUDING_NEGATIVE_ZERO")
    edits=tuple((i,x,y) for i,(x,y) in enumerate(zip(finite_words(a.raw),finite_words(ca.raw))) if x!=y)
    need(1<=len(edits)<=768,"REAL_NONIDENTITY_A_WRITE_SET")
    rebuilt=bytearray(child_raw);rebuilt[a.start:a.end]=ca.raw
    need(bytes(rebuilt)==selected_raw,"NO_CONTAINER_OR_NON_A_CHANGE")
    snapshot=json.loads(snapshot_manifest_raw)
    need(snapshot["schema"]=="wsp.laya.readonly-head-snapshot.v1"
         and snapshot["parent_adapter_sha256"]==PARENT_SHA
         and snapshot["latest_adapter_sha256"]==CHILD_SHA
         and snapshot["parent_anchor_is_actual_F32_norm_reference"] is True,
         "ORIGINAL_PARENT_NOT_CHILD_REBASE")
    entries={x["name"]:x for x in snapshot["tensors"]}
    need(len(entries)==len(snapshot["tensors"]),"UNIQUE_SNAPSHOT_TENSORS")
    anchors={}
    for layer,key,shape in (
        ("scorer.1","parent_scorer_1",[768,768]),
        ("scorer.3","parent_scorer_3",[1,768]),
        ("act_head.2","parent_act_head_2",[2,256])):
        item=entries[key]
        need(item["shape"]==shape and item["dtype"]=="float32"
             and item["layout"]=="C_CONTIGUOUS_LITTLE_ENDIAN_RAW_WORDS",
             "FULL_F32_PARENT_ANCHOR_DOMAIN")
        anchors[layer]={"sha256":item["sha256"],"bytes":item["bytes"],"shape":shape}
    need(anchors["scorer.3"]=={"sha256":PARENT_SCORER3_SHA,"bytes":3072,"shape":[1,768]},
         "SCORER3_PARENT_MATRIX_IS_NOT_A")
    fixed_base={}
    for key,shape,size in (
        ("base_scorer_1_rows",[4,768],12288),("base_scorer_3_rows",[1,768],3072),
        ("base_act_head_2",[2,256],2048),("bias_scorer_1",[768],3072),
        ("bias_scorer_3",[1],4),("bias_act_head_2",[2],8)):
        item=entries[key]
        need(item["shape"]==shape and item["bytes"]==size
             and item["dtype"]=="float32"
             and item["layout"]=="C_CONTIGUOUS_LITTLE_ENDIAN_RAW_WORDS",
             "ORIGINAL_BASE_AND_BIAS_DOMAIN")
        fixed_base[key]={"sha256":item["sha256"],"bytes":size,"shape":shape}
    binding={
      "schema":"hepta.pocket.scorer3.factor-binding.v1",
      "tensor_name":A_NAME,"dtype":"f32le","shape":[1,768],
      "initial_sha256":digest(a.raw),"factor_bytes":3072,
      "inference_representation":"nested_factor",
      "inference_equivalence_attested":False,
      "base_model_sha256":BASE_SHA,
      "original_parent_adapter_sha256":PARENT_SHA,
      "starting_child_adapter_sha256":CHILD_SHA,
      "selected_adapter_name":selection_name,
      "selected_adapter_sha256":SELECTED[selection_name],
      "selected_a_sha256":digest(ca.raw),
      "safetensors_header":exact_descriptor(child_raw[:child.header_bytes]),
      "a_span":[a.start,a.end],
      "fixed_factor_name":B_NAME,
      "fixed_factor":exact_descriptor(b.raw),
      "other_five_factors":{n:{"shape":list(child.tensors[n].shape),
            **exact_descriptor(child.tensors[n].raw)} for n in FACTOR_NAMES if n!=A_NAME},
      "parent_snapshot_manifest_sha256":SNAPSHOT_SHA,
      "parent_effective_anchor_sha256":PARENT_SCORER3_SHA,
      "parent_effective_anchors":anchors,"base_and_bias_anchors":fixed_base,
      "numeric_contract_id":None,"numeric_contract_sha256":None,
      "budget":{"per_layer_relative_l2":0.005,"global_relative_l2":0.0025,
        "source_sha256":MODEL_SOURCE_SHA,"method":"TradingDecisionCell.norm_report",
        "basis":"ORIGINAL_PARENT_FULL_EFFECTIVE_F32_MATRICES_NOT_A_FACTOR"},
      "write_set_sha256":digest(canonical([list(x) for x in edits])),
      "page_words":768,"changed_words":len(edits),
      "wire_bytes":64+8*768+16*len(edits),
      "production_applied":False}
    return FixedPlan(selection_name,child_raw,selected_raw,a.raw,ca.raw,a.start,a.end,
                     edits,snapshot_manifest_raw,canonical(binding))

def bind_reviewed_contract(plan, numeric_contract_raw, independent_admission,
                           *, expected_admission_sha256):
    """A root-authenticated independent admission is required; never auto-created."""
    need(type(plan) is FixedPlan,"EXACT_FIXED_PLAN")
    need(type(independent_admission) is bytes
         and digest(independent_admission)==expected_admission_sha256,
         "EXPECTED_INDEPENDENT_ADMISSION_BYTES")
    admission=json.loads(independent_admission)
    contract=json.loads(numeric_contract_raw)
    need(admission["schema"]=="hepta.pocket.scorer3.native-binding-admission.v1"
         and admission["review_pass"] is True
         and admission["scientific_execution_admitted"] is True
         and admission["candidate_adapter_sha256"]==SELECTED[plan.name]
         and admission["starting_child_adapter_sha256"]==CHILD_SHA
         and admission["numeric_contract_sha256"]==digest(numeric_contract_raw)
         and admission["production_adoption_admitted"] is False,"INDEPENDENT_SCOPE")
    need(contract["schema"]=="hepta.pocket.scorer3.numeric-contract.v1"
         and contract["original_model_source_sha256"]==MODEL_SOURCE_SHA
         and contract["original_parser_source_sha256"]==PARSER_SHA
         and contract["parent_snapshot_manifest_sha256"]==SNAPSHOT_SHA
         and contract["per_layer_relative_l2"]==0.005
         and contract["global_relative_l2"]==0.0025
         and contract["quality_adoption_authorized"] is False,
         "ORIGINAL_BUDGET_AND_NEGATIVE_ONLY_QUALIFICATION")
    binding=plan.binding
    binding["numeric_contract_id"]=contract["contract_id"]
    binding["numeric_contract_sha256"]=digest(numeric_contract_raw)
    binding["independent_admission_sha256"]=expected_admission_sha256
    need(type(binding["numeric_contract_id"]) is str and binding["numeric_contract_id"],
         "NUMERIC_CONTRACT_ID")
    return binding
