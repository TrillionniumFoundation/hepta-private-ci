"""Fixed repaired-family final-F32 to exact-real shared-head certification.
ROOT is the sole launcher. No solver, Torch, or original project import.
All nonlinear interval arithmetic remains in the original pinned kernel.
"""

import sys
sys.dont_write_bytecode = True
import dataclasses
import io
import zipfile
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import time

START = time.monotonic()
SCHEMA = "hepta.shared90-endpoint-repair-strict-real.v1"
EXPECTED = {
    "head_evaluations": 3, "head_nodes": 216, "softmax_nodes": 216,
    "tanh_calls": 1080, "exp_menus": 3240, "taylor_terms": 103680,
    "squarings": 10800, "physical_contexts": 24, "physical_leaves": 1752,
    "quality_rows": 96, "guard_rows": 72, "recursive_contexts": 72,
    "profile_cohorts": 9, "local_aggregates": 576, "implicit_aggregates": 192,
    "inverse_endpoints": 384, "inverse_midpoints": 30720,
    "inverse_bracket_checks": 768,
}
AUX_EXPECTED = {
    "catalogue_feature_words": 1152, "seed_binary64_words": 90,
    "selected_endpoint_coefficients": 270, "parameter_words": 345,
    "rounding_cells": 345, "lift_actions": 15, "affine_values": 1080,
    "selected_roles": 3, "public_alias_checks": 24,
    "old_candidate_comparisons": 27, "control_comparisons": 3,
    "duplicate_role_profile_checks": 3, "profile_gap_updates": 3,
}
AUX = {name: 0 for name in AUX_EXPECTED}
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
MODES = ("text", "image", "audio", "video")
TAU = F(1938986559566621754088633198175341815775730015029,
        593964737841224689782756287764842759987217091788800)
DELTA = F(7737125245533627, 77371252455336267181195264)
GAMMA = TAU / 16
ORIGINAL_ROLES = (
    ("A", "A_mean_recommendation", 2, 920, "50a39d1f0b7b0027041b435026a26abb3e0d8f0270db1a810b9811dbc6c0dbda"),
    ("B", "B_best_NDU_among_mean_full_menu", 2, 920, "50a39d1f0b7b0027041b435026a26abb3e0d8f0270db1a810b9811dbc6c0dbda"),
    ("C", "C_NDU_recommendation", 15, 6900, "b2bf17cd52a8b8485a992f4dd801e64cfdde25cd020ac933c1aee6962091cb08"),
)
ROLES = (
    ("A", "A_mean_recommendation", 3, 1380, "940257de0136ed147af3959d99518aef3b72c14eb39627803a3eda7751036c31"),
    ("B", "B_best_NDU_among_mean_full_menu", 3, 1380, "940257de0136ed147af3959d99518aef3b72c14eb39627803a3eda7751036c31"),
    ("C", "C_NDU_recommendation", 21, 9660, "e74b9c8637ea55f527c4a56596e6f2db00a2a13315009fdb386757bb7f8afde0"),
)
ROLE_ORIGINS = {"A":"repair_v1", "B":"repair_v1", "C":"repair_v1"}
ROLE_DEFINITIONS = {
    "A":"mean objective maximum in complete mean family",
    "B":"primary NDU maximum in complete mean family",
    "C":"primary NDU maximum in complete NDU family",
}
PROVENANCE_EXPECTED = {
    "inherited_family_records":27, "repair_head_chunks":42,
    "complete_family_candidates":70, "repaired_trial_coefficients":3780,
    "correction_binary64_words":540, "current_binary64_words":540,
    "cached_F32_words":5060, "cached_final_projections":44,
    "repair_selected_followup_roles":3, "current_strict_profile_bindings":3,
    "current_certificate_comparisons":3,
}
PROVENANCE = {name:0 for name in PROVENANCE_EXPECTED}

PROPOSAL_OUTPUTS = ("ADMISSION.json", "GRADIENT_CHECK.json", "TRACE.json",
    "CANDIDATES.json", "HEADS.f32le", "NODE_LAWS.json", "LIFT_CHECK.json",
    "RESULT.json", "RECEIPT.json", "MANIFEST.json")
FUNCTIONAL_OUTPUTS = ("FUNCTION_CASES.json", "COUNTS.json", "RESULT.json",
    "RECEIPT.json", "MANIFEST.json")

ROLE_RECORDS = []
FILES = []
READS = {}
CHECKS = 0
BYTES = 0


class Rejected(ValueError):
    pass


class Limited(RuntimeError):
    pass


def require(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise Rejected(label)


def work(seal=False):
    if time.process_time() > (28 if seal else 25):
        raise Limited("whole-process CPU")
    if time.monotonic() - START > (43 if seal else 40):
        raise Limited("whole-run wall")


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(Rejected(x)))


def read_pin(role, pin):
    require(set(pin) == {"path", "bytes", "sha256", "git_blob"},
            "exact input pin fields")
    require(type(pin["path"]) is str and type(pin["bytes"]) is int and
            0 < pin["bytes"] <= 1048576 and type(pin["sha256"]) is str and
            len(pin["sha256"]) == 64 and type(pin["git_blob"]) is str and
            len(pin["git_blob"]) == 40, "input pin types and bounds")
    path = Path(pin["path"])
    info = path.stat()
    require(path.is_absolute() and not path.is_symlink() and
            stat.S_ISREG(info.st_mode) and info.st_size == pin["bytes"],
            "regular absolute bounded source")
    raw = path.read_bytes()
    require(len(raw) <= 1048576 and len(raw) == pin["bytes"] and
            hashlib.sha256(raw).hexdigest() == pin["sha256"], "whole input SHA")
    git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(git_blob == pin["git_blob"], "whole immutable Git object")
    READS[role] = {"pin": pin, "raw": raw}
    return raw


def encoded(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if dataclasses.is_dataclass(value):
        return {field.name: encoded(getattr(value, field.name))
                for field in dataclasses.fields(value)}
    if type(value) is dict:
        return {key: encoded(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [encoded(item) for item in value]
    if value is None or type(value) in (str, int, bool, float):
        return value
    raise Rejected("unserializable functional evidence")


def save(directory, name, value):
    global BYTES
    work(True)
    raw = canonical(encoded(value))
    require(len(raw) <= 1 << 20 and BYTES + len(raw) <= 4 << 20,
            "original output allowances")
    path = directory / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "whole output readback")
    BYTES += len(raw)
    FILES.append({"name": name, "bytes": len(raw),
                  "sha256": hashlib.sha256(raw).hexdigest()})




def rational(value):
    require(type(value) is list and len(value) == 2 and
            all(type(item) is str and len(item) <= 2500 for item in value),
            "bounded canonical rational pair")
    numerator, denominator = map(int, value)
    require(denominator > 0, "positive rational denominator")
    answer = F(numerator, denominator)
    require(max(abs(answer.numerator).bit_length(),
                answer.denominator.bit_length()) <= 8192 and
            [str(answer.numerator), str(answer.denominator)] == value,
            "canonical rational")
    return answer


def decode_word(word):
    require(type(word) is int and 0 <= word < (1 << 32), "F32 word")
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23) - 1)
    require(exponent != 255, "finite F32")
    if exponent == 0:
        value = F(fraction, 1 << 149)
    else:
        value = F((1 << 23) + fraction)
        shift = exponent - 150
        value = value * (1 << shift) if shift >= 0 else value / (1 << -shift)
    return -value if word >> 31 else value


def finite_words(text, length):
    require(type(text) is str and len(text) == 8 * length, "packed F32 hex length")
    raw = bytes.fromhex(text)
    require(raw.hex() == text, "canonical packed F32 hex")
    require(all(((int.from_bytes(raw[4*j:4*j+4], "little") >> 23) & 255) != 255
                for j in range(length)), "finite packed F32 words")
    return raw


def nearest_cell(value, word):
    require(type(value) is F and abs(value) <= 4, "pre-RNE box4 coefficient")
    if value == 0:
        require(word == 0, "exact zero has producer positive-zero word")
    else:
        require((word >> 31) == int(value < 0), "RNE sign including signed zero")
        magnitude = word & ((1 << 31) - 1)
        center = abs(decode_word(word))
        previous = F(0) if magnitude == 0 else decode_word(magnitude - 1)
        following = decode_word(magnitude + 1)
        low = F(0) if magnitude == 0 else (previous + center) / 2
        high = (center + following) / 2
        require(low <= abs(value) <= high, "nearest F32 rounding cell")
        if abs(value) == low or abs(value) == high:
            require(magnitude % 2 == 0, "nearest-even midpoint tie")
    AUX["rounding_cells"] += 1


Q = 1 << 32
OBSERVED = {}
rat = rational
def catalogue(raw):
 expected={"INPUT_CONTRACT.json","audit.json","controller.json","mapping.json","policy_original.f32le","checkpoint.layout.json",
           "neural_media_model.original.py","neural_media_tree.original.py"}|{"tree_%02d.json"%c for c in range(8)}
 with zipfile.ZipFile(io.BytesIO(raw)) as archive:
  entries=archive.infolist()
  require(len(entries)==16 and {r.filename for r in entries}==expected and sum(r.file_size for r in entries)==2903455,
       "complete original archive")
  require(all(not r.is_dir() and not r.flag_bits&1 and r.file_size<=2<<20 and stat.S_IFMT(r.external_attr>>16)==stat.S_IFREG
           for r in entries),"bounded original members")
  members={r.filename:archive.read(r) for r in entries}
 require(b"torch.softmax(1.5 * torch.tanh" in members["neural_media_model.original.py"],"original latent logit multiplier is 1.5")
 contract=parse(members["INPUT_CONTRACT.json"])
 require(contract["current_checkpoint"]==CHECKPOINT and contract["floor_checkpoint"]==FLOOR and contract["training_only"] is True and
      contract["development_used"] is False and set(contract["original_files"])==expected-{"INPUT_CONTRACT.json"},"original contract")
 for name,pin in contract["original_files"].items():
  require(len(members[name])==pin["bytes"] and hashlib.sha256(members[name]).hexdigest()==pin["sha256"],"whole member "+name)
 mapping=parse(members["mapping.json"]);control=parse(members["controller.json"])
 require(mapping["Q"]==Q and rat(mapping["global_context_probability"])==F(1,8) and len(mapping["leaves"])==584,
      "fixed Q32 and context prior")
 require(control["generator_checkpoint_sha256"]==CHECKPOINT and control["original_floor_checkpoint_sha256"]==FLOOR,"original checkpoints")
 floors={};seen={};problems=[];one=bytes.fromhex("0000803f");zero=bytes(4);half=bytes.fromhex("0000003f")
 for r in mapping["greater_equal_inequalities"]:
  if r["kind"]=="quality":
   key=(r["context"],r["modality"]);require(key not in floors,"unique original floor");floors[key]=rat(r["rhs"])
 require(set(floors)=={(c,m) for c in range(8) for m in range(4)},"all original32 floors")
 for c in range(8):
  work();tree=parse(members["tree_%02d.json"%c]);nodes=tree["policy_nodes"]
  require(len(nodes)==9 and len(tree["leaves"])==73 and len(tree["payloads"])==76 and len(tree["first_branches"])==8 and
       tree["all_canonical_paths_constructed"] is True and tree["integer_total"]==1024 and tree["failure_probability_count"]==0,"whole physical tree")
  root=finite_words(nodes[0]["state_f32_hex"],16);key=(len(root).to_bytes(8,"big")+root+(16).to_bytes(8,"big")+one*4).hex()
  public=control["domains"]["public_history"][key]["observations"];feature=control["domains"]["actor_feature"][key]["observations"]
  require(len(public)==len(feature)==9 and public[0]==key,"fixed public observation list")
  states=[];feature_rows=[]
  for n,node in enumerate(nodes):
   state=finite_words(node["state_f32_hex"],16);budget=one+zero if n==0 else half+half
   packed=state+budget+one*4
   h=tuple(decode_word(int.from_bytes(state[4*j:4*j+4],"little")) for j in range(16));AUX["catalogue_feature_words"]+=16;require(all(abs(x)<=1 for x in h),"exact bounded saved h")
   states.append(h);feature_rows.append(h+((F(1),F(0)) if n==0 else (F(1,2),F(1,2)))+(F(1),)*4)
   require(node["remaining_refines"]==(2 if n==0 else 1) and node["legal_actions"]==list(range(5)) and
        node["completed_modalities"]==[True]*4 and feature[n]==packed.hex(),"exact node features without float math")
   require(hashlib.sha256(bytes.fromhex(public[n])).hexdigest()==node["public_history_sha256"],"public hash")
   signature=(state.hex(),2 if n==0 else 1,feature[n]);require(seen.setdefault(public[n],signature)==signature,"public alias binding")
  grouped={}
  for n,branch in enumerate(tree["first_branches"],1):
   require(branch["first_action"]==(n-1)//2 and branch["stop_leaf"]==1+9*(n-1) and
        branch["refine_leaves"]==[[2+9*(n-1)+2*a,3+9*(n-1)+2*a] for a in range(4)] and
        branch["public_key"]==nodes[n]["public_history_sha256"],"original branch partition")
   grouped.setdefault(public[n],[]).extend(range(1+9*(n-1),1+9*n))
  groups=list(grouped.values());require(len(groups)==7 and sorted(i for g in groups for i in g)==list(range(1,73)),"original seven public groups")
  phi=[];quality=[];leaf_maps=[];integer_total=0
  for i,leaf in enumerate(tree["leaves"]):
   if i==0:path,depth,column,chance=["STOP"],0,45*c+4,F(1)
   else:
    n,j=1+(i-1)//9,(i-1)%9;a=(n-1)//2;sgn=-1 if (n-1)%2==0 else 1
    action=4 if j==0 else (j-1)//2
    path=[a,sgn,"STOP"] if j==0 else [a,sgn,action,(-1 if (j-1)%2==0 else 1)]
    depth=1 if j==0 else 2;column=45*c+5*n+action;chance=F(1) if j==0 else F(1,2)
   require(leaf["path"]==path and leaf["depth"]==depth and leaf["structural_complete"] is True and
        leaf["terminal_status"]=="complete" and type(leaf["count"])is int and leaf["count"]>0,"physical leaf")
   integer_total+=leaf["count"];ids=leaf["payload_ids"]
   require(len(ids)==4 and all(type(j)is int and 0<=j<76 for j in ids),"four physical payloads")
   payloads=[tree["payloads"][j] for j in ids];values=[rat(p["quality"]) for p in payloads]
   require([p["mode"] for p in payloads]==list(MODES) and all(p["structural_complete"] is True for p in payloads) and
        all(0<=q<=1 for q in values),"physical quality support")
   record=mapping["leaves"][73*c+i];payoff=leaf["reward_q32_raw"];reward=sum(values)/8+min(values)/2-F((10,15,19)[depth],64)
   require(type(payoff)is int and 0<=payoff<=Q and rat(leaf["reward"])==reward and abs(F(payoff,Q)-reward)<=F(1,2*Q),"original Q32 payoff")
   require(record["context"]==c and record["leaf"]==i and record["path"]==path and record["variable"]==column and
        rat(record["chance"])==chance and [rat(x) for x in record["quality"]]==values and record["reward_q32_raw"]==payoff,"original mapped leaf")
   phi.append(F(payoff,Q));quality.append(values);leaf_maps.append((column,chance))
  require(integer_total==1024,"complete saved law count")
  scales=[max(q[m] for q in quality)-min(q[m] for q in quality) for m in range(4)]
  kappa=[floors[c,m] for m in range(4)]
  require(scales[0]==0 and all(s>0 for s in scales[1:]) and quality[0][0]==kappa[0],"text constant and active supports")
  problems.append({"context":c,"phi":phi,"quality":quality,"groups":groups,"leaves":leaf_maps,"kappa":kappa,"scales":scales,"states":states,"feature_rows":feature_rows,"public_keys":public})
 require(len(seen)==64,"same public alias count")
 OBSERVED["catalogue"]={"contexts":8,"leaves":584,"public_groups":56,"original_quality_rows":32,"binary64_model_calls":0,"exact_state_words":AUX["catalogue_feature_words"]}
 layout=parse(members["checkpoint.layout.json"])
 require(layout["sha256"]==CHECKPOINT and layout["parameters"]==827123,"checkpoint layout identity")
 policy=[r for r in layout["layout"] if r["name"] in ("policy_w","policy_b")]
 require(policy==[{"bytes":440,"name":"policy_w","offset":57088,"shape":[5,22]},
               {"bytes":20,"name":"policy_b","offset":57528,"shape":[5]}],"original 115 word layout")
 return problems,mapping,policy




ORIGINAL_INPUT_ROLES = (
    "kernel", "original_bundle", "shared90_theory", "strict_theory", "error_details",
    "proposal_source", "proposal_input", "proposal_root_normal",
    "proposal_admission", "proposal_gradient", "proposal_trace", "proposal_candidates",
    "proposal_heads", "proposal_node_laws", "proposal_lift", "proposal_result",
    "proposal_receipt", "proposal_manifest", "functional_source",
    "functional_root_normal", "functional_cases", "functional_counts",
    "functional_result", "functional_receipt", "functional_manifest",
    "prior_root_normal", "prior_result",
)
PROPOSAL_ROLES = ("proposal_admission", "proposal_gradient", "proposal_trace",
    "proposal_candidates", "proposal_heads", "proposal_node_laws", "proposal_lift",
    "proposal_result", "proposal_receipt", "proposal_manifest")
FUNCTIONAL_ROLES = ("functional_cases", "functional_counts", "functional_result",
    "functional_receipt", "functional_manifest")

REPAIR_OUTPUTS = PROPOSAL_OUTPUTS[:-1] + ("STRICT_FOLLOWUP.json", "MANIFEST.json")
REPAIR_ROLES = ("repair_admission", "repair_gradient", "repair_trace",
    "repair_candidates", "repair_heads", "repair_node_laws", "repair_lift",
    "repair_result", "repair_receipt", "repair_followup", "repair_manifest")
INPUT_ROLES = ORIGINAL_INPUT_ROLES + (
    "repair_source", "repair_input", "repair_root_normal") + REPAIR_ROLES + (
    "current_strict_source", "current_strict_input", "current_strict_normal",
    "current_strict_result", "original_seed", "original_seed_constructor",
    "original_independent_report", "original_independent_final")
BASE_REPAIR_INPUT_KEYS = ("bundle","seed","independent_report","independent_final",
                         "seed_constructor","accepted_root_normal","accepted_root_result","shared90_theory")
ORIGINAL_FAMILY_INPUT_KEYS = ("prior_admission","prior_gradient","prior_trace","prior_candidates",
    "prior_heads","prior_nodes","prior_lift","prior_result","prior_receipt","prior_manifest")
REPAIR_INPUT_MAP = {
    "bundle":"original_bundle", "seed":"original_seed",
    "independent_report":"original_independent_report",
    "independent_final":"original_independent_final",
    "seed_constructor":"original_seed_constructor",
    "accepted_root_normal":"prior_root_normal", "accepted_root_result":"prior_result",
    "shared90_theory":"shared90_theory", "prior_source":"proposal_source",
    "prior_input":"proposal_input", "prior_normal":"proposal_root_normal",
    "prior_admission":"proposal_admission", "prior_gradient":"proposal_gradient",
    "prior_trace":"proposal_trace", "prior_candidates":"proposal_candidates",
    "prior_heads":"proposal_heads", "prior_nodes":"proposal_node_laws",
    "prior_lift":"proposal_lift", "prior_result":"proposal_result",
    "prior_receipt":"proposal_receipt", "prior_manifest":"proposal_manifest",
    "strict_normal":"current_strict_normal", "strict_result":"current_strict_result",
}


def normal_files(document, field, names, roles):
    entries = document[field]
    require(len(entries) == len(names) and
            {entry["name"] for entry in entries} == set(names),
            "normal receipt whole namespace")
    by_name = {entry["name"]: entry for entry in entries}
    for name, role in zip(names, roles):
        pin = READS[role]["pin"]
        entry = by_name[name]
        require(entry["bytes"] == pin["bytes"] and entry["sha256"] == pin["sha256"]
                and entry.get("git_blob", pin["git_blob"]) == pin["git_blob"],
                "normal whole artifact binding " + role)


def manifest_bytes(role, names, roles):
    manifest = parse(READS[role]["raw"])
    require(manifest["manifest_excludes_itself"] is True and
            len(manifest["files"]) == len(names) - 1, "complete manifest shape")
    rows = {row["name"]: row for row in manifest["files"]}
    require(set(rows) == set(names) - {"MANIFEST.json"}, "manifest exact names")
    for name, source_role in zip(names, roles):
        if name != "MANIFEST.json":
            pin = READS[source_role]["pin"]
            require(rows[name]["bytes"] == pin["bytes"] and
                    rows[name]["sha256"] == pin["sha256"], "manifest bytes " + name)


def saved_score(candidate, profile):
    value = candidate["numeric_scores"]["profiles"][profile]["global_mean"]
    require(type(value) in (int, float) and math.isfinite(value),
            "finite saved numeric proposal score")
    return F.from_float(value) if type(value) is float else F(value)


def saved_feasible(candidate):
    numeric = candidate["numeric_scores"]
    require(len(numeric["all32_original_margins"]) == 8 and
            all(len(row) == 4 for row in numeric["all32_original_margins"]) and
            len(numeric["all24_guard_margins"]) == 8 and
            all(len(row) == 3 for row in numeric["all24_guard_margins"]),
            "whole saved quality score menu")
    raw = [value for row in numeric["all32_original_margins"] for value in row]
    guard = [value for row in numeric["all24_guard_margins"] for value in row]
    require(all(type(value) in (int, float) and math.isfinite(value)
                for value in raw + guard), "finite saved quality margins")
    passed_raw, passed_guard = all(value >= 0 for value in raw), all(value >= 0 for value in guard)
    require(numeric["numeric_all32_pass"] is passed_raw and
            numeric["numeric_all24_guard_pass"] is passed_guard,
            "saved quality flags checked from saved margins")
    return passed_raw and passed_guard


def admit_original_history(spec):
    require(set(spec["inputs"]) == set(INPUT_ROLES), "complete fixed input roles")
    raw = {}
    for role in INPUT_ROLES:
        work()
        raw[role] = read_pin(role, spec["inputs"][role])
    require(spec["expected_counts"] == EXPECTED and
            spec["auxiliary_expected_counts"] == AUX_EXPECTED,
            "unchanged nonlinear interval and selected affine rounding counts")

    functional = parse(raw["functional_root_normal"])
    require(functional["complete"] is True and functional["normal_original_chunk"] == "4ac811"
            and functional["functional_cases"] == 45 and functional["actual_policy_cases"] == 0
            and functional["source_inputs_before_after_equal"] is True,
            "ROOT actual normal functional receipt")
    normal_files(functional, "files", FUNCTIONAL_OUTPUTS, FUNCTIONAL_ROLES)
    manifest_bytes("functional_manifest", FUNCTIONAL_OUTPUTS, FUNCTIONAL_ROLES)
    fr = parse(raw["functional_result"])
    require(fr["exit_code"] == 0 and fr["status"] == "COMPLETE_FIXED_FUNCTIONAL_VERIFICATION"
            and fr["all45_fixed_cases_completed"] is True
            and fr["candidate_HEADS_bound"] is False,
            "actual complete functional terminal")
    require(fr["input_pins"]["source"] == spec["inputs"]["functional_source"] and
            fr["input_pins"]["kernel"] == spec["inputs"]["kernel"],
            "functionally checked exact kernel source identity")
    fc = parse(raw["functional_counts"])
    require(fc["fixed_menu_complete"] is True and
            fc["observed"]["counts"] == fc["expected"] == functional["counts"]
            and len(parse(raw["functional_cases"])["records"]) == 45,
            "normal complete functional counts and cases")

    normal = parse(raw["proposal_root_normal"])
    require(normal["complete"] is True and normal["input_postimages_equal"] is True
            and normal["original_session"] == 29963 and normal["normal_terminal_chunk"] == "92d0bd"
            and normal["total_bytes"] == 1420097, "ROOT actual shared90 complete receipt")
    normal_files(normal, "files", PROPOSAL_OUTPUTS, PROPOSAL_ROLES)
    manifest_bytes("proposal_manifest", PROPOSAL_OUTPUTS, PROPOSAL_ROLES)
    producer_input = parse(raw["proposal_input"])
    require(producer_input["source"]["path"] == spec["inputs"]["proposal_source"]["path"]
            and producer_input["source"]["bytes"] == spec["inputs"]["proposal_source"]["bytes"]
            and producer_input["source"]["sha256"] == spec["inputs"]["proposal_source"]["sha256"],
            "exact proposal source from its original INPUT")
    producer_result = parse(raw["proposal_result"])
    require(producer_result["exit_code"] == 0 and
            producer_result["status"] == "COMPLETE_FULL_SHARED90_BATCHED_NUMERIC_PROPOSALS_PENDING_STRICT_CERTIFICATION"
            and producer_result["finite_menu_complete"] is True and
            producer_result["accepted_as_new_strict_lower"] is False,
            "proposal normal terminal remains numeric-only")
    for row in normal["solver_results"]:
        require(row["nit"] == 80 and row["status"] == 9 and row["success_flag"] is False,
                "iteration-limited optimizer is not called converged")
    require(len(normal["solver_results"]) == 2 and
            [row["profile"] for row in normal["solver_results"]] == [PROFILES[0], PROFILES[2]],
            "fair two-objective fixed budget")
    admission = parse(raw["proposal_admission"])
    require(rational(admission["tau"]) == TAU and rational(admission["gamma"]) == GAMMA
            and rational(admission["delta_binary64_exact"]) == DELTA
            and admission["checkpoint"] == CHECKPOINT and
            admission["all_original_32_kappa_unchanged"] is True and
            admission["all24_delta_gamma_unchanged"] is True,
            "original exact tau delta gamma")
    require(admission["seed_label"] == "index3_exact_real" and
            admission["selected_original_index"] == 3 and
            admission["these_three_reference_policies_are_distinct"] is True,
            "same actual index3 seed is distinct from previous v3 and Hamilton16")
    for original_role, fixed_role in (("bundle", "original_bundle"),
        ("shared90_theory", "shared90_theory"), ("accepted_root_normal", "prior_root_normal"),
        ("accepted_root_result", "prior_result")):
        old_pin = admission["input_pins"][original_role]
        pin = spec["inputs"][fixed_role]
        require(old_pin["bytes"] == pin["bytes"] and old_pin["sha256"] == pin["sha256"],
                "original proposal input identity " + original_role)

    candidates_document = parse(raw["proposal_candidates"])
    require(candidates_document["partial_records"] == [], "no incomplete candidate prefix")
    candidates = candidates_document["result"]["all27_exported_heads"]
    menu = candidates_document["result"]["records"]
    require(len(candidates) == 27 and [row["head_index"] for row in candidates] == list(range(27))
            and len(raw["proposal_heads"]) == 12420 and len(menu) == 2,
            "all27 final candidate words retained")
    feasible = []
    for index, candidate in enumerate(candidates):
        require(candidate["offset"] == 460*index and candidate["bytes"] == 460 and
                hashlib.sha256(raw["proposal_heads"][460*index:460*(index+1)]).hexdigest()
                == candidate["policy_f32le_sha256"], "all27 word chunk identity")
        feasible.append(saved_feasible(candidate))
    for row, profile, indices in zip(menu, (PROFILES[0], PROFILES[2]),
                                     (list(range(1,14)), list(range(14,27)))):
        require(row["training_profile"] == profile and row["same_seed_head_index"] == 0
                and row["all13_head_indices"] == indices,
                "full symmetric original endpoint menus")
        choices = [index for index in [0] + indices if feasible[index]]
        require(bool(choices), "saved recommendation exists")
        selected = max(choices, key=lambda index: saved_score(candidates[index], profile))
        require(row["numerically_selected_head_index"] == selected,
                "saved objective recommendation from full old menu")
    best_mean_NDU = max([index for index in [0] + list(range(1,14)) if feasible[index]],
                        key=lambda index: saved_score(candidates[index], PROFILES[2]))
    require(menu[0]["numerically_selected_head_index"] == 2 and best_mean_NDU == 2 and
            menu[1]["numerically_selected_head_index"] == 15,
            "historical original27 A2 B2 C15 selection retained")
    require(len(normal["fixed_strict_followup_roles"]) == 3, "ROOT three role binding")
    for saved, (_, meaning, index, offset, sha) in zip(normal["fixed_strict_followup_roles"], ORIGINAL_ROLES):
        require(saved["role"] == meaning and saved["head_index"] == index and
                saved["offset"] == offset and saved["bytes"] == 460 and saved["sha256"] == sha,
                "exact ROOT role pin")
    lifts = parse(raw["proposal_lift"])["records"]
    require(len(lifts) == 27 and [row["head_index"] for row in lifts] == list(range(27)),
            "complete original lift records")

    prior_normal, prior = parse(raw["prior_root_normal"]), parse(raw["prior_result"])
    require(prior_normal["state"] == "NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED"
            and prior_normal["terminal"]["exit_code"] == 0 and
            prior_normal["all_manifest_bytes_verified"] is True,
            "previous accepted upper and lower provenance")
    prior_row = [row for row in prior_normal["artifacts"] if row["name"] == "RESULT.json"]
    require(len(prior_row) == 1 and prior_row[0]["bytes"] == len(raw["prior_result"]) and
            prior_row[0]["sha256"] == spec["inputs"]["prior_result"]["sha256"],
            "old result exact normal binding")
    require(prior["exit_code"] == 0 and prior["original_NDU_global_optimum_proved"] is False
            and [row["profile"] for row in prior["profile_gaps"]] == list(PROFILES),
            "all three old certified profile bounds retained")
    seed_bytes = bytes.fromhex(admission["same_initial_binary64_le_hex"])
    require(len(seed_bytes) == 720 and
            seed_bytes.hex() == admission["same_initial_binary64_le_hex"], "complete original common seed")
    seed90 = [decode64(int.from_bytes(seed_bytes[8*j:8*j+8], "little")) for j in range(90)]
    AUX["seed_binary64_words"] += 90
    domain90(seed90)
    endpoints = {row["training_profile"]:
                 [rational(value) for value in row["raw_repaired_endpoint90"]] for row in menu}
    for theta in endpoints.values():
        domain90(theta)
    problems, mapping, layout = catalogue(raw["original_bundle"])
    require(AUX["catalogue_feature_words"] == 1152, "all original exact feature words")
    return {"raw": raw, "problems": problems, "mapping": mapping, "layout": layout,
            "candidates": candidates, "lifts": lifts, "prior": prior,
            "solver_results": normal["solver_results"], "proposal_root": normal,
            "functional_root": functional, "seed90":seed90, "endpoints":endpoints}


def pin3(value):
    require(type(value) is dict and {"path", "bytes", "sha256"} <= set(value),
            "complete source identity")
    return {key:value[key] for key in ("path", "bytes", "sha256")}


def same_pin(value, role):
    require(pin3(value) == pin3(READS[role]["pin"]), "linked original pin " + role)
    if "git_blob" in value:
        require(value["git_blob"] == READS[role]["pin"]["git_blob"],
                "linked original Git object " + role)


def point_ref(candidate):
    return {"origin":candidate["origin"], "head_index":candidate["head_index"]}


def packed90(text, count_key):
    require(type(text) is str and len(text) == 1440, "complete ninety binary64 words")
    raw = bytes.fromhex(text)
    require(raw.hex() == text and len(raw) == 720, "canonical ninety binary64 words")
    values = [decode64(int.from_bytes(raw[8*j:8*j+8], "little")) for j in range(90)]
    PROVENANCE[count_key] += 90
    return values


def actual_point(data, identity):
    require(type(identity) is dict and set(identity) == {"origin", "head_index"},
            "whole candidate origin and index")
    origin, index = identity["origin"], identity["head_index"]
    require(origin in ("v2", "repair_v1") and type(index) is int and
            0 <= index < (27 if origin == "v2" else 42), "candidate identity domain")
    key = (origin, index)
    if key in data["point_cache"]:
        return data["point_cache"][key]
    role, records, lifts = (
        ("proposal_heads", data["candidates"], data["lifts"]) if origin == "v2" else
        ("repair_heads", data["repair_candidates"], data["repair_lifts"]))
    body = data["raw"][role][460*index:460*(index+1)]
    candidate = records[index]
    require(len(body) == 460 and hashlib.sha256(body).hexdigest() ==
            candidate["policy_f32le_sha256"], "actual point whole final bytes")
    final = [decode_word(int.from_bytes(body[4*j:4*j+4], "little")) for j in range(115)]
    require(all(abs(value) <= 4 for value in final), "provenance final115 original box4")
    theta = projected115(final)
    domain90(theta)
    require(theta == [rational(value) for value in lifts[index]["theta90_exact_from_final_F32"]],
            "provenance ninety coordinates projected from all final115 words")
    PROVENANCE["cached_F32_words"] += 115
    PROVENANCE["cached_final_projections"] += 1
    data["point_cache"][key] = theta
    return theta


def admit(spec):
    data = admit_original_history(spec)
    raw = data["raw"]
    require(spec["roles"] == [
        {"role":r, "meaning":meaning, "origin":ROLE_ORIGINS[r],
         "head_index":index, "offset":offset, "bytes":460, "sha256":sha}
        for r,meaning,index,offset,sha in ROLES] and
        spec["provenance_expected_counts"] == PROVENANCE_EXPECTED,
        "new repaired family admission and fixed three-role identities")

    normal = parse(raw["repair_root_normal"])
    require(normal["complete"] is True and normal["normal_exit_code"] == 0 and
            normal["original_session"] == 46215 and
            normal["original_launch_chunk"] == "aac26f" and
            normal["normal_terminal_chunk"] == "142ecd" and
            normal["total_bytes"] == 2051100 and
            normal["all_source_and_input_postimages_equal"] is True and
            normal["all69_candidates_retained"] is True and
            normal["all42_lifts_and_RNE_independently_checked"] is True and
            normal["all_three_roles_selected_from_full_correct_families"] is True and
            normal["new_strict_lower_accepted"] is False and
            normal["actual_Torch_law_checked"] is False,
            "actual complete ROOT repaired producer normal, still numeric only")
    same_pin(normal["source"], "repair_source")
    same_pin(normal["input"], "repair_input")
    normal_files(normal, "files", REPAIR_OUTPUTS, REPAIR_ROLES)
    manifest_bytes("repair_manifest", REPAIR_OUTPUTS, REPAIR_ROLES)
    repair_input, admission, result, receipt, follow = [
        parse(raw[role]) for role in
        ("repair_input", "repair_admission", "repair_result", "repair_receipt", "repair_followup")]
    same_pin(repair_input["source"], "repair_source")
    require(repair_input["selected_index"] == 3 and
            repair_input["input_path"] == READS["repair_input"]["pin"]["path"] and
            set(repair_input["files"]) == set(REPAIR_INPUT_MAP),
            "actual repaired producer complete input namespace")
    for old_role, current_role in REPAIR_INPUT_MAP.items():
        same_pin(repair_input["files"][old_role], current_role)
        same_pin(admission["input_pins"][old_role], current_role)
    same_pin(admission["input_pins"]["source"], "repair_source")
    same_pin(admission["input_pins"]["own_input"], "repair_input")
    require(result["exit_code"] == receipt["exit_code"] == 0 and
            result["status"] == receipt["status"] ==
                "COMPLETE_EQUAL_BUDGET_ENDPOINT_REPAIR_NUMERIC_MENU_PENDING_STRICT" and
            result["finite_menu_complete"] is True and
            result["accepted_as_new_strict_lower"] is False and
            result["whole_parameter_segment_certified"] is False and
            result["original_shared_NDU_global_optimum_proved"] is False and
            receipt["inputs_before_after_verified"] is True,
            "complete numeric producer never pre-certifies real or Torch law")
    require(result["counts"] == receipt["counts"] and
            receipt["counts"]["SLSQP_entered"] == receipt["counts"]["SLSQP_returned"] == 6 and
            receipt["counts"]["repair_rounds"] == 6 and
            receipt["counts"]["repair_trial_slots"] == receipt["counts"]["exported_heads"] == 42 and
            receipt["counts"]["cohorts"] == 168 and
            receipt["counts"]["RNE32_calls"] == 4830 and
            receipt["new_training_optimizations"] == 0 and receipt["new_exact_R_calls"] == 0 and
            receipt["new_encoder_decoder_backbone_Torch_or_sampling_calls"] == 0,
            "actual complete equal-budget repair counts and no backbone or Torch execution")
    require(admission["all_original_32_kappa_unchanged"] is True and
            admission["all24_delta_gamma_unchanged"] is True and
            admission["checkpoint"] == CHECKPOINT and
            rational(admission["tau"]) == TAU and
            rational(admission["gamma"]) == GAMMA and
            rational(admission["delta_binary64_exact"]) == DELTA and
            admission["new_original_training_solver_calls"] == 0 and
            admission["original_two_objectives_same_80_iteration_cap_and_80_actual_iterations"] is True and
            admission["original_two_objectives_identical_training_seed_binary64_le_hex"] ==
                parse(raw["proposal_admission"])["same_initial_binary64_le_hex"] and
            admission["original_policy_layout"] == data["layout"],
            "same original constraints, common training seed, layout and equal prior training")

    current_normal, current_result, current_input = [
        parse(raw[role]) for role in
        ("current_strict_normal", "current_strict_result", "current_strict_input")]
    require(current_normal["complete"] is True and current_normal["normal_exit_code"] == 0 and
            current_normal["original_session"] == 32288 and
            current_normal["normal_terminal_chunk"] == "de8dc1" and
            current_normal["file_count"] == 8 and current_normal["total_bytes"] == 2349932 and
            current_normal["all_source_and_input_postimages_equal"] is True and
            current_normal["all_three_roles_pass_original32_kappa_and24_guard"] is True and
            current_normal["all3_profiles_preserved"] is True and
            current_normal["global_optimality_proved"] is False,
            "latest already accepted strict three-profile certificate")
    current_rows = [row for row in current_normal["files"] if row["name"] == "RESULT.json"]
    require(len(current_rows) == 1 and
            all(current_rows[0][key] == READS["current_strict_result"]["pin"][key]
                for key in ("bytes", "sha256", "git_blob")),
            "latest strict result complete normal byte binding")
    same_pin(current_input["source"], "current_strict_source")
    require(set(current_input["inputs"]) == set(ORIGINAL_INPUT_ROLES),
            "unchanged full original strict input namespace")
    for role in ORIGINAL_INPUT_ROLES:
        require(current_input["inputs"][role] == spec["inputs"][role],
                "latest strict input retains original source and catalogue " + role)
    require(current_result["exit_code"] == 0 and
            current_result["status"] == "COMPLETE_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT" and
            current_result["all_three_roles_evaluated"] is True and
            current_result["eligible_roles"] == ["A", "B", "C"] and
            current_result["all_roles_original_quality_pass"] is True and
            current_result["actual_Torch_execution_law_certified"] is False and
            current_result["optimizer_convergence_or_global_optimality_proved"] is False and
            [row["profile"] for row in current_result["profile_bounds"]] == list(PROFILES),
            "latest accepted strict scope and all profile bounds")
    require(normal["existing_profile_bounds_preserved"] ==
            admission["current_accepted_bounds_unchanged"] ==
            result["current_accepted_bounds_unchanged"] ==
            follow["existing_profile_bounds_preserved"] == current_result["profile_bounds"],
            "every current certified profile survives producer unchanged")
    for saved, accepted in zip(current_result["profile_bounds"], current_normal["profiles"]):
        require(saved["profile"] == accepted["profile"] and
                saved["new_strongest_rigorous_lower"] == accepted["new_lower"] and
                saved["previous_global_upper_unchanged"] == accepted["upper"] and
                saved["certified_optimality_gap_interval"] == accepted["gap"] and
                saved["strongest_lower_label"] == "C",
                "latest accepted lower and upper linked to full normal result")
        PROVENANCE["current_strict_profile_bindings"] += 1

    document = parse(raw["repair_candidates"])
    require(document["partial_records"] == [] and
            document["all27_originals_inherited_by_whole_files"] == follow["all_original_family_files"],
            "complete producer candidate document")
    family = document["result"]
    inherited, candidates = family["all27_inherited_heads"], family["all42_new_heads"]
    require(len(inherited) == 27 and len(candidates) == 42 and
            [row["head_index"] for row in candidates] == list(range(42)) and
            len(raw["repair_heads"]) == 19320 and
            family["all69_heads_retained"] is True and family["numerical_proposal_only"] is True and
            family["new_strict_lower"] is None, "all original and repaired candidate bytes")
    for original, entry in zip(data["candidates"], inherited):
        require(entry == dict(original, origin="v2", inherited_saved_numeric_scores=True),
                "all inherited numeric and family records unchanged")
        PROVENANCE["inherited_family_records"] += 1
    lifts = parse(raw["repair_lift"])["records"]
    require(len(lifts) == 42 and [row["head_index"] for row in lifts] == list(range(42)),
            "complete repaired lift witnesses")
    data.update({"repair_candidates":candidates, "repair_lifts":lifts, "point_cache":{}})
    for index, entry in enumerate(candidates):
        work()
        profile = PROFILES[0] if index < 21 else PROFILES[2]
        round_index, trial = (index % 21) // 7, index % 7
        require(entry["origin"] == "repair_v1" and entry["training_profile"] == profile and
                entry["repair_round"] == round_index and entry["repair_trial"] == trial and
                entry["QP_trace_index"] == index // 7 and entry["offset"] == index*460 and
                entry["bytes"] == 460 and entry["ray_index"] is None and entry["lambda"] is None and
                rational(entry["local_step_fraction"]) == F(1,1<<trial) and
                entry["not_an_interpolation_from_original_seed"] is True and
                entry["accepted_as_new_lower"] is False and
                entry["whole_parameter_ray_feasibility_certified"] is False and
                hashlib.sha256(raw["repair_heads"][460*index:460*(index+1)]).hexdigest() ==
                    entry["policy_f32le_sha256"],
                "every fixed repaired head identity and original local parameter menu")
        require(entry["numeric_original_feasible"] is saved_feasible(entry),
                "repaired saved feasibility flags independently checked")
        require(lifts[index]["policy_offset_in_HEADS_f32le"] == 460*index and
                lifts[index]["policy_bytes"] == 460 and
                lifts[index]["policy_f32le_sha256"] == entry["policy_f32le_sha256"],
                "every repaired lift bound to whole origin HEADS")
        PROVENANCE["repair_head_chunks"] += 1

    families = {}
    for profile, indices in ((PROFILES[0],range(1,14)), (PROFILES[2],range(14,27))):
        entries = [inherited[i] for i in [0]+list(indices)] + [
            row for row in candidates if row["training_profile"] == profile]
        require(len(entries) == 35 and len([row for row in entries
                if row["origin"] == "repair_v1"]) == 21, "complete symmetric families including shared seed")
        PROVENANCE["complete_family_candidates"] += len(entries)
        for row in entries:
            require(set(row["numeric_scores"]["profiles"]) == set(PROFILES),
                    "all three saved profiles retained for every family member")
            for objective in PROFILES:
                saved_score(row, objective)
                context_values = row["numeric_scores"]["profiles"][objective]["contexts"]
                require(len(context_values) == 8 and
                        all(type(v) in (int,float) and math.isfinite(v) for v in context_values),
                        "all eight saved contexts for every family profile")
        families[profile] = [row for row in entries if saved_feasible(row)]
        require(bool(families[profile]), "complete feasible family contains original seed")
    selected = {
        "A":max(families[PROFILES[0]],key=lambda row:saved_score(row,PROFILES[0])),
        "B":max(families[PROFILES[0]],key=lambda row:saved_score(row,PROFILES[2])),
        "C":max(families[PROFILES[2]],key=lambda row:saved_score(row,PROFILES[2]))}
    require(selected == family["roles"], "A/B/C independently selected from complete correct families")

    trace = parse(raw["repair_trace"])
    menu = repair_input["repair_menu"]
    require(trace["fixed_menu"] == admission["equal_additional_repair_menu"] == menu and
            menu["origin_full_head_indices"] == [1,14] and
            menu["rounds_each"] == 3 and menu["order"] == [PROFILES[0],PROFILES[2]] and
            menu["trial_step_fractions"] == [[1,1<<j] for j in range(7)] and
            menu["QP_each"]["maxiter"] == 64 and menu["QP_each"]["initial"] == "zero_correction90" and
            menu["each_objective_CPU_seconds"] == 8 and menu["each_objective_wall_seconds"] == 12 and
            rational(menu["eta"]) == F(1,1<<20) and
            rational(menu["domain_reserve"]) == F(1,1<<36) and
            rational(menu["step_inf"]) == F(1,8) and
            rational(menu["origin_radius_inf"]) == F(1,4) and
            rational(menu["origin_inner_radius_inf"]) == F(16383,65536),
            "complete identical local repair menus and budgets for both objectives")
    qps, phases = trace["QP_records"], trace["campaigns"]
    require(len(qps) == 6 and len(phases) == 2 and
            trace["each_QP_starts_zero_correction"] is True and
            trace["all_raw_solver_results_and_unusable_primal_reasons_retained"] is True and
            trace["postprocessor_does_not_claim_optimizer_convergence"] is True,
            "all six raw QP results retained without convergence inference")
    for objective_index, (phase, profile, origin_index) in enumerate(
            zip(phases,(PROFILES[0],PROFILES[2]),(1,14))):
        require(phase["profile"] == profile and phase["entered"] is True and
                phase["complete"] is True and phase["origin_head_index"] == origin_index and
                phase["CPU_cap"] == 8 and phase["wall_cap"] == 12 and
                0 <= phase["CPU_seconds"] <= 8 and 0 <= phase["wall_seconds"] <= 12 and
                len(phase["rounds"]) == 3, "both actual bounded repair phases complete")
        origin = {"origin":"v2", "head_index":origin_index}
        center = actual_point(data, origin)
        carried = origin
        for round_index in range(3):
            work()
            qi = 3*objective_index+round_index
            q = qps[qi]
            require(q["profile"] == profile and q["round"] == round_index and
                    q["origin"] == origin and q["current"] == carried and
                    q["entered"] is True and q["returned"] is True and
                    0 <= q["nit"] <= 64 and q["zero_initial90_binary64_le_hex"] == bytes(720).hex() and
                    q["same_quality_derivative_profile_for_both_objectives"] == "mean" and
                    q["strict_linear_or_nonlinear_feasibility_certificate"] is False and
                    q["success_flag_is_not_feasibility"] is True and
                    q["all7_evaluated_without_early_break"] is True and len(q["all7_trials"]) == 7,
                    "actual complete QP source, zero initial correction and seven retained trials")
            require(len(q["quality_Jacobian24x90"]) == 24 and
                    all(len(row) == 90 and all(type(v) in (int,float) and math.isfinite(v) for v in row)
                        for row in q["quality_Jacobian24x90"]) and
                    len(q["all24_current_guards"]) == 24 and
                    len(q["all30_current_hexagon_rows"]) == 30 and len(q["bounds90"]) == 90 and
                    q["wrapper_counts"]["objective"] <= 256 and
                    q["wrapper_counts"]["constraint"] <= 512 and
                    q["wrapper_counts"]["callbacks"] <= 64,
                    "complete fixed derivative metadata and unchanged callback allowances")
            current = actual_point(data, carried)
            require(current == [rational(value) for value in q["current90_exact"]] ==
                    packed90(q["current90_binary64_le_hex"], "current_binary64_words"),
                    "actual current F32 projection equals exact binary64 QP input")
            correction = packed90(q["raw_correction90_binary64_le_hex"], "correction_binary64_words")
            target = [a+b for a,b in zip(current,correction)]
            require(target == [rational(value) for value in q["raw_exact_target90"]],
                    "returned finite QP target retained exactly")
            require(type(q["raw_primal_accepted"]) is bool and
                    q["fallback_zero_correction"] is (not q["raw_primal_accepted"]) and
                    (not q["rejection_reasons"]) is q["raw_primal_accepted"],
                    "accepted primal or explicit zero fallback provenance")
            used = correction if q["raw_primal_accepted"] else [F(0)]*90
            require(used == [rational(value) for value in q["used_correction90_exact"]],
                    "actual used correction equals retained raw finite words or declared zero fallback")
            if q["raw_primal_accepted"]:
                domain90(target)
                require(max(abs(value) for value in correction) <= F(1,8) and
                        max(abs(a-b) for a,b in zip(target,center)) <= F(16383,65536),
                        "accepted local proposal remains in exact original domain and local radii")
            for trial in range(7):
                index = 21*objective_index+7*round_index+trial
                entry, lift, saved_trial = candidates[index], lifts[index], q["all7_trials"][trial]
                fraction = F(1,1<<trial)
                require(entry["carried_point"] == carried and entry["origin_full_endpoint"] == origin and
                        saved_trial["candidate"] == point_ref(entry) and
                        rational(saved_trial["lambda"]) == fraction and
                        saved_trial["policy_sha256"] == entry["policy_f32le_sha256"] and
                        saved_trial["deficit"] == entry["internal_guard_deficit"] and
                        saved_trial["eligible"] is entry["carry_Armijo_eligible"],
                        "trial record linked to actual current point, origin and QP")
                theta = [rational(value) for value in lift["theta90_exact_before_lift"]]
                require(len(theta) == 90, "whole exact pre-RNE trial")
                domain90(theta)
                for value, now, delta in zip(theta,current,used):
                    require(value == now+fraction*delta, "exact local parameter-space trial equation")
                    PROVENANCE["repaired_trial_coefficients"] += 1
                final_theta = actual_point(data, point_ref(entry))
                origin_distance = max(abs(a-b) for a,b in zip(final_theta,center))
                require(origin_distance == rational(entry["post_F32_distance_from_full_endpoint_inf"]) and
                        origin_distance <= F(1,4) and
                        max(abs(a-b) for a,b in zip(theta,current)) ==
                            rational(entry["pre_RNE_step_distance_from_carry_inf"]) and
                        max(abs(a-b) for a,b in zip(final_theta,current)) ==
                            rational(entry["post_F32_step_distance_from_carry_inf"]),
                        "three distinct exact parameter distances and final original local radius")
            allowed = [carried] + [row["candidate"] for row in q["all7_trials"] if row["eligible"]]
            require(q["chosen_carry"] in allowed and phase["rounds"][round_index] ==
                    {"round":round_index,"trace_index":qi,"before":carried,"after":q["chosen_carry"]},
                    "declared carry belongs to current or eligible trials and next phase link")
            carried = q["chosen_carry"]
        require(phase["final_carry"] == carried, "complete phase final carry link")

    same_pin(follow["producer_source"], "repair_source")
    same_pin(follow["producer_input"], "repair_input")
    require(len(follow["producer_first9_output_pins"]) == 9, "whole strict-followup first nine artifacts")
    for pin, role in zip(follow["producer_first9_output_pins"],REPAIR_ROLES[:9]):
        same_pin(pin, role)
    for old_role, pin in follow["all_original_family_files"].items():
        same_pin(pin, REPAIR_INPUT_MAP[old_role])
    require(set(follow["all_original_family_files"]) == set(ORIGINAL_FAMILY_INPUT_KEYS),
            "all original family files retained in strict-followup")
    for old_role, pin in follow["original_source_input_normal"].items():
        same_pin(pin, REPAIR_INPUT_MAP[old_role])
    require(set(follow["original_source_input_normal"]) == {"prior_source","prior_input","prior_normal"},
            "complete original source/input/normal provenance")
    for old_role, pin in follow["fixed_catalogue_inputs"].items():
        same_pin(pin, REPAIR_INPUT_MAP[old_role])
    require(set(follow["fixed_catalogue_inputs"]) == set(BASE_REPAIR_INPUT_KEYS),
            "complete original fixed catalogue and feature sources")
    same_pin(follow["existing_accepted_strict_normal"], "current_strict_normal")
    same_pin(follow["existing_accepted_strict_result"], "current_strict_result")
    require(follow["checkpoint"] == CHECKPOINT and follow["selected_original_index"] == 3 and
            rational(follow["tau"]) == TAU and rational(follow["gamma"]) == GAMMA and
            rational(follow["delta_binary64_exact"]) == DELTA and
            follow["original_layout"] == data["layout"] and
            follow["all32_original_kappa_and24_guard_unchanged"] is True and
            follow["whole_nonlinear_path_feasibility"] is False and
            follow["q_quadratic_prefix_used"] is False and follow["new_accepted_lower"] is None and
            set(follow["three_roles_no_deduplication"]) == {"A","B","C"},
            "new strict-followup finite scope, original constraints and three separate roles")
    for short, meaning, index, offset, digest in ROLES:
        entry, linked = selected[short], follow["three_roles_no_deduplication"][short]
        identity = {"origin":ROLE_ORIGINS[short],"head_index":index}
        require(point_ref(entry) == identity and entry["offset"] == offset and
                entry["policy_f32le_sha256"] == digest and linked["candidate_identity"] == identity and
                linked["offset"] == offset and linked["bytes"] == 460 and
                linked["policy_sha256"] == digest and
                linked["role_definition"] == ROLE_DEFINITIONS[short],
                "new role fixed to actual full-family selection")
        head_role = "proposal_heads" if identity["origin"] == "v2" else "repair_heads"
        lift_role = "proposal_lift" if identity["origin"] == "v2" else "repair_lift"
        role_lift = data["lifts"][index] if identity["origin"] == "v2" else lifts[index]
        same_pin(linked["whole_HEADS"], head_role)
        same_pin(linked["lift_whole_file"], lift_role)
        require(linked["lift_record_index"] == index and linked["final115_f32le_hex"] ==
                raw[head_role][offset:offset+460].hex(), "role entire original HEADS slice and lift index")
        for key in ("theta90_exact_before_lift","theta90_exact_from_final_F32",
                    "exact115_before_RNE","action_lift"):
            require(linked[key] == role_lift[key], "whole selected lift interface " + key)
        selected_summary = {"origin":identity["origin"],"head_index":index,
                            "policy_sha256":digest,"numeric_scores":entry["numeric_scores"]}
        require(linked["all_numeric_profiles_and_quality"] == entry["numeric_scores"] and
                result["numerically_selected_roles"][short] ==
                    normal["numeric_roles"][short] == selected_summary,
                "all numeric role evidence linked, never used as strict enclosures")
        PROVENANCE["repair_selected_followup_roles"] += 1
    data.update({"role_candidates":selected, "repair_root":normal, "repair_trace":trace,
                 "repair_menu":menu, "all69_candidates":inherited+candidates,
                 "complete_family_identities":{profile:[point_ref(row) for row in
                     ([inherited[i] for i in [0]+list(indices)] +
                      [r for r in candidates if r["training_profile"] == profile])]
                     for profile,indices in ((PROFILES[0],range(1,14)),(PROFILES[2],range(14,27)))},
                 "current_strict_result":current_result, "current_strict_normal":current_normal})
    return data


def decode64(word):
    require(type(word) is int and 0 <= word < (1 << 64), "binary64 word")
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(exponent != 2047, "finite saved binary64 seed")
    if exponent == 0:
        value = F(fraction, 1 << 1074)
    else:
        value = F((1 << 52) + fraction)
        shift = exponent - 1075
        value = value * (1 << shift) if shift >= 0 else value / (1 << -shift)
    return -value if word >> 63 else value


def projected115(full):
    require(len(full) == 115, "full original head projection")
    result = []
    for action in range(5):
        row = full[22*action:22*action+22]
        total = sum(row[18:22], F(0)) + full[110+action]
        result.extend(row[:16] + [total+row[16], total+(row[16]+row[17])/2])
    return result


def domain90(theta):
    require(len(theta) == 90 and all(type(value) is F for value in theta),
            "exact ninety coefficients")
    for action in range(5):
        row = theta[18*action:18*action+18]
        a, b = row[16:]
        require(all(abs(value) <= 4 for value in row[:16]) and
                abs(a) <= 24 and abs(2*b-a) <= 24 and abs(a-b) <= 4,
                "original ninety projection hexagon")


def selected_parameters(data, role):
    short, meaning, index, offset, digest = role
    origin = ROLE_ORIGINS[short]
    head_role = "proposal_heads" if origin == "v2" else "repair_heads"
    raw = data["raw"][head_role][offset:offset+460]
    require(len(raw) == 460 and hashlib.sha256(raw).hexdigest() == digest,
            "selected final head whole bytes")
    words = [int.from_bytes(raw[4*j:4*j+4], "little") for j in range(115)]
    final = []
    for word in words:
        value = decode_word(word)
        require(abs(value) <= 4, "every final F32 coefficient in original box4")
        final.append(value)
        AUX["parameter_words"] += 1
    candidate = data["role_candidates"][short]
    profile = PROFILES[0] if short in ("A", "B") else PROFILES[2]
    require(candidate["training_profile"] == profile and origin == "repair_v1" and
            candidate["head_index"] == index and candidate["origin"] == origin and
            candidate["policy_f32le_sha256"] == digest,
            "new selected complete-family endpoint provenance")
    lift = data["repair_lifts"][index]
    require(lift["policy_offset_in_HEADS_f32le"] == offset and
            lift["policy_bytes"] == 460 and lift["policy_f32le_sha256"] == digest,
            "selected lift exact word binding")
    theta = [rational(value) for value in lift["theta90_exact_before_lift"]]
    original = [rational(value) for value in lift["exact115_before_RNE"]]
    require(len(theta) == 90 and len(original) == 115 and
            all(abs(value) <= 4 for value in original), "whole pre-rounding head domain")
    domain90(theta)
    trace = data["repair_trace"]["QP_records"][candidate["QP_trace_index"]]
    current = actual_point(data, candidate["carried_point"])
    correction = [rational(value) for value in trace["used_correction90_exact"]]
    fraction = rational(candidate["local_step_fraction"])
    require(trace["current"] == candidate["carried_point"] and len(correction) == 90,
            "selected exact local repair origin")
    for value, now, delta in zip(theta, current, correction):
        require(value == now+fraction*delta, "selected exact local parameter correction")
        AUX["selected_endpoint_coefficients"] += 1
    require(projected115(original) == theta, "pre-rounding lift exact algebra")
    require(len(lift["action_lift"]) == 5, "all five lift action witnesses")
    for action in range(5):
        row = theta[18*action:18*action+18]
        a, b = row[16:]
        low, high = max(F(-20),a-4,2*b-a-4), min(F(20),a+4,2*b-a+4)
        require(low <= high, "three common lift intervals")
        total = (low+high)/2
        expected_row = row[:16] + [a-total,2*b-a-total] + [total/5]*4
        require(original[22*action:22*action+22] == expected_row and
                original[110+action] == total/5, "exact original115 midpoint lift")
        witness = lift["action_lift"][action]
        require(witness["action"] == action and
                [rational(value) for value in witness["S_interval"]] == [low,high] and
                rational(witness["S"]) == total and rational(witness["u"]) == a-total and
                rational(witness["v"]) == 2*b-a-total and
                rational(witness["bias_and_four_masks"]) == total/5,
                "complete saved lift witness")
        AUX["lift_actions"] += 1
    for value, word in zip(original, words):
        nearest_cell(value, word)
    projection = projected115(final)
    domain90(projection)
    require(projection == [rational(value) for value in lift["theta90_exact_from_final_F32"]],
            "project from actual final words, not old theta")
    error = max(abs(a-b) for a,b in zip(original,final))
    require(error == rational(lift["max_absolute_parameter_rounding_error"]),
            "saved rounding distance independently checked")
    preactivations = []
    for problem in data["problems"]:
        context = []
        for features in problem["feature_rows"]:
            require(len(features) == 22, "all exact original head features")
            values = []
            for action in range(5):
                row = final[22*action:22*action+22]
                value = sum((w*h for w,h in zip(row,features)), F(0)) + final[110+action]
                require(abs(value) <= 88, "all exact shared affine values")
                values.append(value)
                AUX["affine_values"] += 1
            context.append(tuple(values))
        preactivations.append(tuple(context))
    state_count = sum(value != 0 for action in range(5)
                      for value in final[22*action:22*action+16])
    require(state_count == candidate["nonzero_final_state_weight_count"],
            "actual full state-weight capacity recorded")
    AUX["selected_roles"] += 1
    return {"role":short, "meaning":meaning, "origin":origin,
            "origin_HEADS":READS[head_role]["pin"], "head_index":index, "offset":offset,
            "sha256":digest, "final_f32le_hex":raw.hex(), "final115_exact":final,
            "final90_projection":projection, "preactivation72":tuple(preactivations),
            "max_rounding_error":error, "nonzero_state_weights":state_count,
            "exact_shared_affine_from_final115_proved":True,
            "RNE_cell_verification_complete":True, "Torch_bitwise_equivalence_claimed":False}


def assess_role(data, parameters, kernel, ledger):
    problems = data["problems"]
    bounds = kernel.head_bounds(
        parameters["preactivation72"],
        tuple(problem["phi"] for problem in problems),
        tuple(problem["groups"] for problem in problems),
        tuple(problem["quality"] for problem in problems),
        tuple(problem["kappa"] for problem in problems), DELTA, GAMMA, ledger)
    aliases = {}
    for context, problem in enumerate(problems):
        for node, public in enumerate(problem["public_keys"]):
            actual = (parameters["preactivation72"][context][node], bounds.nodes[context][node])
            if public in aliases:
                require(aliases[public] == actual, "same public feature has same exact law enclosure")
                AUX["public_alias_checks"] += 1
            else:
                aliases[public] = actual
    require(len(aliases) == 64, "complete shared public-key identities")
    original_pass = all(status == "pass" for row in bounds.quality for status in row.raw_status)
    guards_pass = all(status == "pass" for row in bounds.quality for status in row.guard_status)
    saved = data["role_candidates"][parameters["role"]]
    saved_differences = {}
    for profile in PROFILES:
        value = bounds.global_values[profile]
        numerical = saved_score(saved, profile)
        saved_differences[profile] = kernel.Interval(numerical-value.hi, numerical-value.lo)
    return {
        "role":parameters["role"], "parameters":parameters, "enclosures":bounds,
        "all32_original_quality_strict_pass":original_pass,
        "all24_original_guard_strict_pass":guards_pass,
        "eligible_exact_real_head":original_pass and guards_pass,
        "saved_numeric_minus_strict_value_intervals":saved_differences,
        "numeric_predictions_are_not_proof_inputs":True,
        "actual_Torch_or_Hamilton16_or_fine64_law_certified":False,
        "whole_parameter_segment_certified":False,
    }


def difference(left, right, kernel):
    return kernel.Interval(left.lo-right.hi, left.hi-right.lo)


def ordering(value):
    if value.lo > 0:
        return "strictly_positive"
    if value.hi < 0:
        return "strictly_negative"
    if value.lo == value.hi == 0:
        return "exactly_zero"
    return "overlap_or_zero_not_separated"


def compare_results(data, records, kernel):
    require([row["role"] for row in records] == ["A","B","C"], "all three roles retained")
    require(records[0]["parameters"]["final_f32le_hex"] ==
            records[1]["parameters"]["final_f32le_hex"], "A and B same exact selected bytes")
    profiles = []
    labels = ("index3_exact_real", "mean:exact_prefix_boundary",
              "implicit_cubic_q8over9:exact_prefix_boundary")
    latest = {row["profile"]:row for row in data["current_strict_result"]["profile_bounds"]}
    for old in data["prior"]["profile_gaps"]:
        profile = old["profile"]
        upper = rational(old["selected_global_upper"])
        require(old["Hamilton16_reference_used_as_class_lower"] is False and
                old["original_shared_NDU_global_optimum_proved"] is False,
                "original real-class scope retained")
        previous = old["all_three_real_lower_choices"]
        require(tuple(row["label"] for row in previous) == labels, "all three ancestral real references")
        old_intervals = []
        for row in previous:
            require(len(row["value_interval"]) == 2, "ancestral interval endpoint pair")
            value = kernel.Interval(*(rational(endpoint) for endpoint in row["value_interval"]))
            require(0 <= value.lo <= value.hi <= 1, "ancestral exact interval domain")
            old_intervals.append((row["label"], value))
        ancestral_lower = rational(old["largest_proven_lower"])
        require(ancestral_lower == max(value.lo for label,value in old_intervals) and
                ancestral_lower <= upper <= 1, "ancestral largest rigorous lower and upper")
        accepted = latest[profile]
        require(rational(accepted["previous_global_lower"]) == ancestral_lower and
                rational(accepted["previous_global_upper_unchanged"]) == upper and
                [row["role"] for row in accepted["new_role_intervals"]] == ["A","B","C"],
                "current certificate extends exactly the same ancestral problem")
        current_intervals = []
        for row in accepted["new_role_intervals"]:
            pair = row["value_interval"]
            value = kernel.Interval(rational(pair["lo"]),rational(pair["hi"]))
            require(row["eligible_exact_real_head"] is True and 0 <= value.lo <= value.hi <= 1,
                    "already accepted feasible original role enclosure")
            current_intervals.append((row["role"],value))
        old_lower = rational(accepted["new_strongest_rigorous_lower"])
        require(old_lower == max([ancestral_lower]+[value.lo for label,value in current_intervals]) and
                old_lower <= upper and accepted["strongest_lower_label"] == "C",
                "latest accepted lower, never reset to older ancestral lower")
        previous_best = dict(current_intervals)["C"]
        require(previous_best.lo == old_lower, "latest selected certified interval attains lower")

        comparisons = []
        candidates = []
        best_label, best_lower = "previous_strict:C", old_lower
        for record in records:
            value = record["enclosures"].global_values[profile]
            for label, previous_value in old_intervals:
                delta = difference(value, previous_value, kernel)
                comparisons.append({"role":record["role"], "old_label":label,
                                    "difference_interval":delta, "ordering":ordering(delta),
                                    "new_head_feasible":record["eligible_exact_real_head"]})
                AUX["old_candidate_comparisons"] += 1
            admissible = record["eligible_exact_real_head"]
            if admissible:
                require(value.lo <= upper, "feasible new lower compatible with existing proved upper")
                if value.lo > best_lower:
                    best_label, best_lower = record["role"], value.lo
            candidates.append({
                "role":record["role"], "value_interval":value,
                "eligible_exact_real_head":admissible,
                "upper_minus_candidate_value_interval":kernel.Interval(upper-value.hi, upper-value.lo),
                "difference_interval_is_not_an_optimality_gap_lower_bound":True})
        a = records[0]["enclosures"].global_values[profile]
        b = records[1]["enclosures"].global_values[profile]
        c = records[2]["enclosures"].global_values[profile]
        require(a == b, "same A/B bytes independently yield identical profile interval")
        AUX["duplicate_role_profile_checks"] += 1
        control_delta = difference(c, a, kernel)
        AUX["control_comparisons"] += 1
        previous_delta = difference(c, previous_best, kernel)
        PROVENANCE["current_certificate_comparisons"] += 1
        require(0 <= best_lower <= upper, "nonnegative certified gap upper")
        profiles.append({
            "profile":profile, "previous_global_lower":old_lower,
            "ancestral_global_lower_retained":ancestral_lower,
            "previous_global_upper_unchanged":upper,
            "previous_accepted_profile_bounds_unchanged":accepted,
            "new_role_intervals":candidates, "all9_role_vs_old_reference_comparisons":comparisons,
            "C_minus_A_control_interval":control_delta, "C_minus_A_ordering":ordering(control_delta),
            "C_minus_B_control_interval":control_delta, "C_minus_B_ordering":ordering(control_delta),
            "C_minus_B_equals_C_minus_A_by_independently_checked_A_B_identity":True,
            "C_minus_previous_strict_C_interval":previous_delta,
            "C_minus_previous_strict_C_ordering":ordering(previous_delta),
            "mean_control_strictly_stronger":control_delta.hi < 0,
            "new_strongest_rigorous_lower":best_lower, "strongest_lower_label":best_label,
            "lower_improved":best_lower > old_lower,
            "certified_optimality_gap_interval":kernel.Interval(F(0),upper-best_lower),
            "new_LP_or_upper_recomputation":False,
            "original_global_optimality_proved":False,
            "Hamilton16_class_inclusion_claimed":False})
        AUX["profile_gap_updates"] += 1
    return {"profiles":profiles, "all_three_profiles_separate":True,
            "all_prior_bounds_preserved":True, "duplicate_A_B_not_skipped":True,
            "all69_saved_candidates_and_both35_families_preserved":True,
            "original_SLSQP_status9_iteration_limit_not_convergence":data["solver_results"],
            "repair_QP_statuses_are_not_optimality_or_nonlinear_feasibility_proofs":[
                {"profile":row["profile"],"round":row["round"],"status":row["status"],
                 "success_flag":row["success_flag"],"nit":row["nit"]}
                for row in data["repair_trace"]["QP_records"]],
            "normal_exit0_complete_artifact_acceptance_required":True,
            "actual_Torch_execution_law_closed":False}

def limits():
    require(sys.implementation.name == "cpython" and
            sys.version_info[:3] == (3, 12, 16), "pinned functional runtime")
    require(os.name == "posix" and hasattr(os, "sched_getaffinity"),
            "Linux resource interface")
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "available CPU")
    chosen = min(allowed)
    os.sched_setaffinity(0, {chosen})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    def timeout(signum, frame):
        raise Limited("hard wall alarm")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(45)
    require(os.sched_getaffinity(0) == {chosen} and
            os.getpriority(os.PRIO_PROCESS, 0) >= 15, "single CPU and nice15")
    return {"python": sys.version, "affinity": [chosen],
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "work_cpu_seconds": 25, "work_wall_seconds": 40,
            "seal_cpu_seconds": 28, "seal_wall_seconds": 43,
            "hard_cpu_seconds": [30, 31], "hard_wall_seconds": 45,
            "address_space_bytes": 512 << 20, "single_file_bytes": 1 << 20,
            "total_output_bytes": 4 << 20, "bytecode_writes_disabled": True}



def main():
    module = ledger = directory = runtime = data = comparison = None
    owned = False
    status, reason, exit_code = "UNKNOWN_PREFIX", None, 1
    publication_complete = False
    try:
        runtime = limits()
        request = sys.stdin.buffer.read(16385)
        require(len(request) <= 16384, "bounded strict three-role request")
        spec = parse(request)
        require(set(spec) == {"schema","source","input_path","input_index","roles","expected_counts",
                              "auxiliary_expected_counts","provenance_expected_counts","output"} and
                spec["schema"] == SCHEMA, "exact repaired strict request")
        require(spec["source"]["path"] == str(Path(__file__).resolve()), "own source path")
        read_pin("source", spec["source"])
        require(spec["input_path"] == str(Path(spec["source"]["path"]).parent / "INPUT.json"),
                "own fixed INPUT path")
        own_input = {"path":spec["input_path"],"bytes":len(request),
                     "sha256":hashlib.sha256(request).hexdigest(),
                     "git_blob":hashlib.sha1(b"blob "+str(len(request)).encode()+b"\0"+request).hexdigest()}
        require(read_pin("own_input",own_input) == request, "stdin equals complete pinned INPUT bytes")
        directory = Path(spec["output"])
        require(directory.is_absolute() and not directory.exists() and not directory.is_symlink(),
                "fresh strict output namespace")
        directory.mkdir(mode=0o700)
        owned = True
        index = parse(read_pin("input_index",spec["input_index"]))
        require(set(index) == {"schema","inputs"} and index["schema"] == SCHEMA+".input-files",
                "complete separately pinned input index, unchanged stdin cap")
        spec["inputs"] = index["inputs"]
        data = admit(spec)
        name = "hepta_rational_interval_kernel_endpoint_repair_strict_v1"
        require(name not in sys.modules, "unloaded exact kernel")
        descriptor = importlib.util.spec_from_file_location(name, spec["inputs"]["kernel"]["path"])
        require(descriptor is not None and descriptor.loader is not None, "normal exact kernel loader")
        module = importlib.util.module_from_spec(descriptor)
        sys.modules[name] = module
        descriptor.loader.exec_module(module)
        require(module.PROFILES == PROFILES and module.S128 == (1<<128)
                and module.Q80 == (1<<80), "unchanged fixed rational kernel")
        ledger = module.Accounting()
        save(directory, "ADMISSION.json", {
            "schema":SCHEMA+".admission",
            "input_pins":{key:entry["pin"] for key,entry in READS.items()},
            "catalogue":OBSERVED["catalogue"], "checkpoint":CHECKPOINT, "floor_checkpoint":FLOOR,
            "roles":spec["roles"], "tau":TAU, "delta_binary64_exact":DELTA, "gamma":GAMMA,
            "all_original32_kappa_and24_guards_unchanged":True,
            "original_public_groups_and_full_leaf_support_retained":True,
            "same_actual_seed90":data["seed90"], "same_seed_is_original_index3_not_prior_v3":True,
            "solver_results":data["solver_results"], "optimizer_convergence_claimed":False,
            "repair_actual_normal_session":46215, "repair_actual_normal_terminal":"142ecd",
            "repair_original_launch_chunk":"aac26f",
            "repair_whole_producer_normal":READS["repair_root_normal"]["pin"],
            "current_accepted_strict_normal":READS["current_strict_normal"]["pin"],
            "current_accepted_strict_result":READS["current_strict_result"]["pin"],
            "all69_saved_numeric_records":data["all69_candidates"],
            "both_complete35_family_identities":data["complete_family_identities"],
            "repair_equal_menu":data["repair_menu"],
            "all_repair_QP_outcomes":[{"profile":row["profile"],"round":row["round"],
                "status":row["status"],"success_flag":row["success_flag"],"nit":row["nit"],
                "raw_primal_accepted":row["raw_primal_accepted"],
                "rejection_reasons":row["rejection_reasons"],
                "current":row["current"],"chosen_carry":row["chosen_carry"]}
                for row in data["repair_trace"]["QP_records"]],
            "full42_trial_provenance_checked_without_new_nonlinear_candidate_evaluation":True,
            "saved_numeric_values_select_roles_but_never_certify_strict_feasibility":True,
            "old_fixed_A2_B2_C15_admission_reused_for_new_roles":False,
            "functionally_verified_kernel_normal_chunk":"4ac811",
            "proposal_actual_normal_session":29963, "proposal_actual_normal_terminal":"92d0bd",
            "prior_proofs_reused_by_exact_normal_pins_not_reexecuted":True,
            "actual_Torch_or_quantized_law_proof_is_separate":True})
        for role in ROLES:
            work()
            parameters = selected_parameters(data, role)
            result = assess_role(data, parameters, module, ledger)
            ROLE_RECORDS.append(result)
            save(directory, "ROLE_"+role[0]+".json", {
                "schema":SCHEMA+".role", "result":result,
                "all_profiles_evaluated_even_if_quality_gate_fails":True,
                "normal_complete_three_role_acceptance_required":True})
        comparison = compare_results(data, ROLE_RECORDS, module)
        work()
        require(len(ROLE_RECORDS) == 3 and
                {key:ledger.counts[key] for key in EXPECTED} == EXPECTED and
                set(ledger.counts) == set(EXPECTED) | {"negative_reciprocals"} and
                0 <= ledger.counts["negative_reciprocals"] <= 2160,
                "complete three-role fixed nonlinear menu")
        require(AUX == AUX_EXPECTED, "complete fixed affine rounding and comparison menu")
        require(PROVENANCE == PROVENANCE_EXPECTED, "complete fixed repaired provenance metadata menu")
        for entry in READS.values():
            require(Path(entry["pin"]["path"]).read_bytes() == entry["raw"],
                    "every fixed input full bytes unchanged")
        status, exit_code = "COMPLETE_ENDPOINT_REPAIR_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT", 0
    except Exception as error:
        if isinstance(error, (Limited, MemoryError, TimeoutError)) or (
                module is not None and isinstance(error, getattr(module, "KernelLimit", ()))):
            status = "UNKNOWN_RESOURCE_LIMIT"
        elif isinstance(error, Rejected) or (
                module is not None and isinstance(error, getattr(module, "KernelRejected", ()))):
            status = "REJECTED_INPUT_OR_INVARIANT"
        else:
            status = "UNKNOWN_IMPLEMENTATION_OR_IO"
        reason = type(error).__name__ + ":" + str(error)
    primary = {"status":status, "reason":reason, "exit_code":exit_code}
    try:
        require(owned and directory is not None, "owned strict output required")
        save(directory, "COMPARISONS.json", {
            "schema":SCHEMA+".comparisons", "complete":exit_code==0, "comparison":comparison})
        save(directory, "RESULT.json", {
            "schema":SCHEMA+".result", **primary,
            "all_three_roles_evaluated":exit_code==0,
            "eligible_roles":[row["role"] for row in ROLE_RECORDS
                              if row["eligible_exact_real_head"]] if exit_code==0 else [],
            "all_roles_original_quality_pass":exit_code==0 and
                all(row["eligible_exact_real_head"] for row in ROLE_RECORDS),
            "profile_bounds":None if exit_code!=0 else comparison["profiles"],
            "normal_exit0_and_all8_outputs_required":True,
            "new_bound_acceptance_requires_ROOT_full_normal_receipt":True,
            "partial_output_does_not_update_any_prior_lower":True,
            "law":"exact real tanh/softmax from final115 F32 coefficients and original features",
            "actual_Torch_execution_law_certified":False, "F32_deployment_closed":False,
            "Hamilton16_or_fine64_class_covered":False, "whole_parameter_ray_proved":False,
            "optimizer_convergence_or_global_optimality_proved":False})
        save(directory, "RECEIPT.json", {
            "schema":SCHEMA+".receipt", **primary, "runtime":runtime,
            "kernel":None if ledger is None else ledger.snapshot(),
            "auxiliary_counts":dict(AUX), "auxiliary_expected":AUX_EXPECTED,
            "provenance_counts":dict(PROVENANCE), "provenance_expected":PROVENANCE_EXPECTED,
            "runner_checks":CHECKS, "CPU_seconds":time.process_time(),
            "wall_seconds":time.monotonic()-START,
            "maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "new_solver_Torch_backbone_original_project_import_calls":0,
            "fixed_physical_preactivation_nodes":216,
            "observed_node_enclosures":None if ledger is None else ledger.counts["head_nodes"],
            "negative_reciprocals_count_is_observed_not_a_frozen_sign_prediction":True,
            "same_A_B_roles_never_deduplicated":True,
            "all_three_roles_completed":exit_code==0 and len(ROLE_RECORDS)==3,
            "source_and_all_inputs_before_after_equal":exit_code==0})
        save(directory, "MANIFEST.json", {
            "schema":SCHEMA+".manifest", "files":list(FILES), "manifest_excludes_itself":True})
        require({row["name"] for row in FILES} == {path.name for path in directory.iterdir()},
                "exact strict output namespace")
        require(exit_code!=0 or len(FILES)==8, "eight normal strict outputs")
        publication_complete = True
    except Exception as error:
        status, reason, exit_code = ("UNKNOWN_PUBLICATION_PREFIX",
                                    type(error).__name__+":"+str(error),1)
    signal.alarm(0)
    print(json.dumps({"status":status, "reason":reason, "exit_code":exit_code,
                      "primary":primary, "publication_complete":publication_complete,
                      "files":len(FILES), "bytes":BYTES},sort_keys=True),flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
