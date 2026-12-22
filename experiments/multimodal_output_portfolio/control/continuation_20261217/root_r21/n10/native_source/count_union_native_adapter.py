"""Source-only one-candidate original native gate library.
No entrypoint, optimizer, cloud/native dispatch or baseline rerun.
ROOT must freeze real private return bindings and provide the original bounded
NativeRuntime envelope before calling run_single_warm(). Pending requests fail
before Torch import or bank decode. Warm eligibility never claims independent cold.
"""
import gc,hashlib,json,math,struct,sys,types
from pathlib import Path
from fractions import Fraction as F

LABEL="necessary_screened_common_catalogue_winner_v1"
BASE="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
CALLER_SHA="9a01de6b988a4948cd4be0b3f9d038a8685e36210179d8380820a5908930aef2"
SOLVER_SHA="76ef32f5a39d14a3eba23f777610cf5f5ac47c4b8e44e9351495e919e707bfb5"
OLD_OUTPUT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-policy-family-v1/actual_one")
KNOWN={
    "n8_input": (23302,"e2c4ac6f5bb44ac9e0995234b43ec2e40b1c25cf626e7996f0f2e3abea102c1d"),
    "n8_result": (10223,"533ff6219c36878499d79708f595f7acec1cc536684ddcebf473ee5560884f7e"),
    "n8_manifest": (16262,"674b09b38d5d67d89047529402b857d81362af91f789414920695257a2f9e3bc"),
    "n8_runner": (45649,"0a17997807e60adec5aca8b0a275646e29ff225061004ba155fb9fad765dd053"),
    "core": (28275,"6ae7c4acf611cb07c0042fc02e143035b063e71257d60b943192d31c1ad45419"),
    "path_api": (10586,"978c9bdccda8f2c63d926663b2adb5460f37392c172c0e0603cb6c39d15e581a"),
    "original_runtime": (36914,"1ba7eb6d194f7dda8b81bb7234ab5c4f4e6d960c3e68cd89ee0f4dc5836b0a22"),
    "private_protocol": (15695,"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae"),
    "material": (55519,"64a67587b841437fff644365943534b186b78437e7a88010bcd895aafebc6e9b"),
    "target": (292301,"8d8d4e065830de7727abbcb07a5777ba5a3460a3cd8d9a9301d833cc88e333b6"),
}
PRIVATE_FILES={
 "private_policy_material.json":(55519,"64a67587b841437fff644365943534b186b78437e7a88010bcd895aafebc6e9b"),
 "guarded_count_union_target.json":(292301,"8d8d4e065830de7727abbcb07a5777ba5a3460a3cd8d9a9301d833cc88e333b6"),
 "original_exact_geometry.py":(6580,"c02dadbcbcc76e91e649518966f304070fa0199fc12436c5f50f634bc6bdf27e"),
 "projected_count_union.py":(31441,SOLVER_SHA),
}
FULL_CAPS=dict(model_initial=8,model_advance=64,model_policy=144,model_head=608,
 codec_emit=608,codec_decode=608,codec_feedback=608,codec_quality=608)
PATH_CAPS=dict(model_initial=72,model_advance=64,model_policy=136,model_head=384,
 codec_emit=384,codec_decode=384,codec_feedback=384,codec_quality=0)

def need(value,why):
    if not value: raise ValueError(why)

def sha(raw): return hashlib.sha256(raw).hexdigest()
def pair(x): return [str(x.numerator),str(x.denominator)]
def fraction(x): return F(int(x[0]),int(x[1]))

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def parse(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"duplicate JSON key")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON constant")))

def read_known(runtime,pin,key):
    size,digest=KNOWN[key]
    need((pin["bytes"],pin["sha256"])==(size,digest),"frozen whole "+key)
    raw=runtime.read_pin(pin)
    need(len(raw)==size and sha(raw)==digest,"whole "+key+" readback")
    return raw

def module(name,raw,path):
    need(name not in sys.modules,"fresh one-candidate module")
    value=types.ModuleType(name)
    value.__file__=str(path)
    sys.modules[name]=value
    exec(compile(raw,str(path),"exec"),value.__dict__)
    return value

def load_closure(request,runtime):
    need(request["schema"]=="N10.original-native-single-candidate-request.v1" and
         request["phase"]=="warm" and request["binding_state"]=="frozen_actual_positive_private_return" and
         request["independent_cold_requested"] is False and
         request["new_solver_calls"]==request["extra_zero_model_calls"]==0,
         "ROOT-frozen positive private return; no pending plan or extra numerical work")
    names=("n8_runner","core","path_api","original_runtime","private_protocol")
    need(set(request["source_closure"])==set(names),"whole five-source adapter closure")
    loaded={}
    for name in names:
        pin=request["source_closure"][name]
        raw=read_known(runtime,pin,name)
        loaded[name]=module("dynamic_policy_event_core" if name=="core" else "N10_native_"+name,raw,pin["path"])
    original_spec=parse(read_known(runtime,request["n8_original_input"],"n8_input"))
    need(original_spec["cpu_affinity"]==[5] and
         original_spec["task_root"]==str(OLD_OUTPUT.parent),
         "same qualified original desktop and task evidence")
    return loaded,original_spec


def admit_private_return(request,runtime,protocol):
    """Recheck complete actual bytes; ROOT owns provider-terminal semantics."""
    pins=request["private_return"]
    roles={"result","attestation","resources","payload","router","manifest",
           "provider_terminal","root_admission"}
    need(set(pins)==roles,"whole actual private return, not only a numerical fragment")
    raw={name:runtime.read_pin(pin) for name,pin in pins.items()}
    obj={name:parse(body) for name,body in raw.items() if name!="provider_terminal"}
    payload,att,receipt,root=obj["payload"],obj["attestation"],obj["resources"],obj["root_admission"]
    expected={name:dict(bytes=len(raw[name]),sha256=sha(raw[name]))
              for name in roles if name!="root_admission"}
    need(root["schema"]=="N10.ROOT-complete-private-return-admission.v1" and
         root["status"]=="actual_positive_private_return_frozen" and
         root["whole_received_artifacts"]==expected and
         root["actual_provider_terminal_success"] is True and
         root["provider_terminal_semantics_validated_by_ROOT"] is True and
         root["payload_identity"]==protocol.identity(payload),
         "real provider completion and complete ROOT reception bound to these exact bytes")
    contract,_,_=protocol.contract(payload)
    need(payload["code_sha256"]==CALLER_SHA and
         set(payload["artifacts"])=={"N10_RESULT.json",protocol.ATTESTATION,protocol.RESOURCE_ATTESTATION} and
         contract["protocol_sha256"]==KNOWN["private_protocol"][1] and
         protocol.router_contract_matches(obj["router"],contract),
         "actual same caller, private v17 protocol and router binding")
    declared,inventory=protocol.declaration(raw["manifest"],contract["router_binding"]["task_id"])
    need(sha(raw["manifest"])==contract["manifest_sha256"] and
         inventory==contract["files"] and declared["total_bytes"]==contract["total_bytes"]==385841 and
         {r["name"]:(r["bytes"],r["sha256"]) for r in inventory}==PRIVATE_FILES,
         "whole original four private input pins")
    need(type(att["input_root"]) is str and att["input_root"].startswith("/content/") and
         ".." not in Path(att["input_root"]).parts and
         att==protocol.attestation(payload,att["input_root"],after=True),
         "actual before and after whole-file private input attestation")
    protocol.verify_resource_receipt(receipt,payload)
    result=obj["result"]
    need(result["schema"]=="N10.private-v17-caller-result.v1" and
         result["status"]=="F64_proposal_pending_original_native_gate" and result["success"] is True and
         result["private_inputs"] is True and result["provider_flag"]=="--colab-private-inputs-v1" and
         result["solver_calls"]==1 and result["model_calls"]==result["actual_F32_actor_calls"]==
         result["raw_encoder_forwards"]==result["dependency_installations"]==0 and
         result["provider_limits_modified"] is False and result["final_phase"]=="numerical_returned" and
         result["actual_F32_model_acceptance_claimed"] is False,
         "actual positive one-invocation private result; no inferred model success")
    need({name:(p["bytes"],p["sha256"]) for name,p in result["verified_whole_input_pins"].items()}==
         PRIVATE_FILES,"caller whole input identities agree with protocol and source")
    for key in ("resource_entry","prepublication_resources"):
        observed=result[key]
        need(observed["limits"]==receipt["actual_rlimits"] and
             observed["affinity"]==receipt["affinity"] and observed["nice"]==receipt["nice"] and
             math.isfinite(observed["total_process_CPU_seconds"]) and
             0<=observed["total_process_CPU_seconds"]<45 and
             math.isfinite(observed["caller_wall_seconds"]) and 0<=observed["caller_wall_seconds"]<60,
             "actual caller resource observations under unchanged private ceiling")


    numeric=result["numerical_result"]
    need(numeric["schema"]=="N10.projected-private-count-union-proposal.v1" and
         numeric["label"]==LABEL and numeric["status"]=="F64_proposal_pending_original_native_gate" and
         numeric["success"] is True and numeric["model_calls"]==numeric["actual_F32_actor_calls"]==0 and
         numeric["every_evaluated_chart_point_exact_original_ball_pass"] is True and
         numeric["mask_journal_covers_every_entered_chart"] is True and
         numeric["native_F32_requires_all_legal_mask_union"] is True and
         numeric["original_margin"]==["1","4096"] and numeric["global_optimum_or_infeasibility_claimed"] is False,
         "whole successful analytic union proposal with original sphere and guard")
    need(len(numeric["complete_mask_journal"])==numeric["counters"]["chart_calls"] and
         0<numeric["counters"]["chart_calls"]<=4096 and
         numeric["counters"]["derivative_comparisons"]==8 and numeric["feature_groups"]==59,
         "complete bounded actual numerical journal and derivative checks")
    policy=numeric["policy"]
    need(type(policy) is list and len(policy)==5 and
         all(type(row) is list and len(row)==23 for row in policy) and
         all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=4 for row in policy for x in row),
         "complete finite original115 F64 policy, never an effective90 substitute")
    guard=numeric["final_parameter_guard"]
    need(guard["success"] is True and guard["policy"]==policy and
         guard["original_F64_guarded_count_union_pass"] is True and
         guard["exact_quantized_policy_ball_pass"] is True and guard["nonzero_parameter_proposal"] is True,
         "actual whole final parameter guard")
    packed=struct.pack("<115f",*([x for row in policy for x in row[:22]]+[row[22] for row in policy]))
    need(packed.hex()==guard["diagnostic_policy_F32_hex"] and
         sha(packed)==guard["diagnostic_policy_F32_sha256"],"independent one-rounding F32 parameter bytes")
    material=parse(read_known(runtime,request["material"],"material"))
    target=parse(read_known(runtime,request["target"],"target"))
    origin=struct.unpack("<115f",bytes.fromhex(material["origin_policy_f32_hex"]))
    original_rows=[origin[22*a:22*a+22]+(origin[110+a],) for a in range(5)]
    B=fraction(material["remaining_policy_ball_squared"])
    f64_distance=sum(((F.from_float(float(x))-F.from_float(y))**2
        for row,old in zip(policy,original_rows) for x,y in zip(row,old)),F(0))
    rounded=struct.unpack("<115f",packed)
    f32_distance=sum(((F.from_float(x)-F.from_float(y))**2 for x,y in zip(rounded,origin)),F(0))
    need(f64_distance<=B and f32_distance<=B and packed.hex()!=material["current_policy_f32_hex"],
         "independent exact F64 and rounded115 original-ball admission")
    need(target["label"]==LABEL and target["catalogue_id"]=="root_8_child_4" and
         target["root_event"]==[1,4] and target["child_event"]==[0,4] and
         target["margin"]==["1","4096"] and len(target["cells"])==72 and
         target["native_F32_guarded_union_uses_all_legal_masks"] is True,
         "same whole count union, with all30 masks for native words")
    evidence=dict(schema="N10.native-private-return-admission.v1",whole_received_artifacts=expected,
        root_admission=pins["root_admission"],payload_identity=protocol.identity(payload),
        exact_F64_policy_distance_squared=pair(f64_distance),exact_F32_policy_distance_squared=pair(f32_distance),
        source_caller_sha256=CALLER_SHA,source_solver_sha256=SOLVER_SHA,
        no_private_analytic_success_substituted_for_native_success=True)
    pin=runtime.json("PRIVATE_RETURN_ADMISSION.json",evidence)
    return dict(policy=policy,packed=packed,material=material,target=target,
                actual_result=pins["result"],admission=pin)


def admit_completed_N8_zero(request,runtime,seed,core,n8,private):
    pins=request["completed_N8_zero"]
    need(set(pins)=={"result","manifest"} and
         Path(pins["result"]["path"])==OLD_OUTPUT/"RESULT.json" and
         Path(pins["manifest"]["path"])==OLD_OUTPUT/"MANIFEST.json",
         "original completed N8 zero evidence location")
    result=parse(read_known(runtime,pins["result"],"n8_result"))
    manifest=parse(read_known(runtime,pins["manifest"],"n8_manifest"))
    need(result["status"]=="complete" and result["exit_code"]==0 and result["error"] is None and
         result["input_sha256"]==KNOWN["n8_input"][1] and
         manifest["functional_complete"] is True and manifest["original_exit_code"]==0,
         "completed actual N8 job, not a proposed or incomplete baseline")
    index={row["name"]:row for row in manifest["files"]}
    need(len(index)==len(manifest["files"]) and
         (manifest["result"]["bytes"],manifest["result"]["sha256"])==KNOWN["n8_result"],
         "complete original N8 manifest and result identity")
    zero=result["result"]["candidates"][0]
    need(zero["label"]=="zero" and zero["status"]=="evaluated" and
         zero["known_current_control"] is True,"original own-zero endpoint")
    endpoint=zero["actual"]["endpoint"]
    need(endpoint["label"]=="zero" and endpoint["actual_wrapper"]=="I100" and
         endpoint["gate"]["scientific_eligible"] is True and endpoint["gate"]["original96_pass"] is True and
         endpoint["assessment_counters"]["exact_quality_rows"]==96 and len(endpoint["archives"])==8,
         "already executed original96 and all8 zero trees")
    def old_read(pin):
        need(pin["name"] in index and index[pin["name"]]==pin,"every old artifact bound to whole N8 manifest")
        return runtime.read_pin(dict(pin,path=str(OLD_OUTPUT/pin["name"])))
    need(parse(old_read(zero["actual"]["pin"]))==endpoint,"whole original zero endpoint file")
    raw=old_read(endpoint["checkpoint"])
    layout=parse(old_read(endpoint["layout"]))
    assessment_raw=old_read(endpoint["assessment"])
    guard=parse(old_read(endpoint["guard"]))
    need(sha(raw)==BASE and layout["sha256"]==BASE and
         guard["passed"] is True and guard["all8_archives_byte_equal"] is True and
         guard["all608_raw_payloads_byte_equal"] is True and guard["all584_Q32_exact"] is True,
         "full completed zero checkpoint and invariance guard")
    assessment=parse(assessment_raw)
    need(all(assessment["laws"][law]["all_original32_quality_floors_pass"] for law in
         ("continuous_q","fine64_q","legacy_hamilton16")) and
         not assessment["domain_failures"] and not assessment["incomplete_paths"] and
         n8.expected_fees(assessment)==endpoint["gate"]["expected_fees"],
         "whole original zero96 assessment and original three fee caps")
    remaining,squared=core.admit_origin_budget(raw,seed["origin_raw"],layout,runtime.check)
    records,media=[],[]
    for c,pin in enumerate(endpoint["archives"]):
        record,bodies=n8.unpack_archive(old_read(pin))
        need(record["checkpoint_sha256"]==BASE and record["video_id"]==seed["packets"][c]["video_id"],
             "same ordered original eight contexts")
        records.append(record)
        media.append({record["payload_storage"][i]["name"]:body for i,body in bodies.items()})
    nodes=core.frozen_nodes(records)
    material,target=private["material"],private["target"]
    need(remaining==fraction(material["remaining_policy_ball_squared"]) and
         squared==fraction(material["actual_current_full_distance_squared"]) and
         raw[57088:57548].hex()==material["current_policy_f32_hex"] and
         seed["origin_raw"][57088:57548].hex()==material["origin_policy_f32_hex"],
         "actual compact matches complete native checkpoint and original radius")
    target_cells=[]
    for i,(node,compact,cell) in enumerate(zip(nodes,material["nodes"],target["cells"])):
        need((node["context"],node["node"],node["remaining"],node["public_history_sha256"])==
             (compact["context"],compact["node"],compact["remaining"],compact["public_history_sha256"]) and
             struct.pack("<23f",*node["features"]).hex()==compact["features_23_f32_hex"] and
             node["anchor_words"].hex()==compact["anchor_policy_f32_hex"] and
             list(node["anchor_counts"])==compact["anchor_counts"],"every whole actual state/actor matches private compact")
        event=(1,4) if node["node"]==0 else (0,4)
        wanted=core.count_transfer(node["anchor_counts"],event)
        need(list(wanted)==cell["counts"] and cell["index"]==i and
             cell["all_legal_masks"]==list(range(1,31)),"all72 target counts and full native30-mask menu")
        target_cells.append(dict(counts=wanted))
    admission=runtime.json("COMPLETED_N8_ZERO_ADMISSION.json",dict(
        schema="N10.completed-N8-zero-admission.v1",result=pins["result"],manifest=pins["manifest"],
        all8_old_archives_wholly_read_and_CRC_verified=True,all72_actual_compact_states_equal=True,
        prior_zero_is_completed_evidence_not_a_new_model_run=True,extra_zero_model_calls=0,
        remaining_policy_ball_squared=pair(remaining),original_full_distance_squared=pair(squared),
        original96_and_original_three_fee_caps_retained=True))
    anchor=dict(raw=raw,layout=layout,records=records,media=media,nodes=nodes,
        radius=remaining,squared=squared,assessment_raw=assessment_raw,summary=endpoint["gate"],
        tree_pins=endpoint["archives"],admission=admission)
    return anchor,dict(label=LABEL,cells=target_cells)


def all30_native_guard(core,target,proof,private_target,check):
    need(len(proof["rows"])==len(target["cells"])==len(private_target["cells"])==72,
         "whole72 actual native rows")
    rows,aliases=[],{}
    total_rows=0
    for i,(observed,wanted,declared) in enumerate(zip(proof["rows"],target["cells"],private_target["cells"])):
        check()
        raw=bytes.fromhex(observed["policy_f32_hex"])
        p=core.probabilities(raw)
        need([pair(x) for x in p]==observed["normalized_probability"] and
             list(core.hamilton16(p))==observed["Hamilton16_counts"],
             "exact actual native F32 words, normalization and deterministic counts")
        counts=tuple(wanted["counts"])
        need(list(counts)==declared["counts"] and declared["all_legal_masks"]==list(range(1,31)),
             "whole30 original native count-cell union")
        cells,passing=[],[]
        for mask in range(1,31):
            floor=[counts[a]-1-int(bool(mask&(1<<a))) for a in range(5)]
            need(min(floor)>=0 and sum(floor)==11-mask.bit_count(),"exact full native mask floor law")
            remainder=[11*p[a]-floor[a] for a in range(5)]
            residual=[value for r in remainder for value in (r-F(1,4096),1-F(1,4096)-r)]
            residual.extend(remainder[a]-remainder[b]-F(1,4096)
                for a in range(5) if mask&(1<<a) for b in range(5) if not mask&(1<<b))
            need(len(residual)==10+mask.bit_count()*(5-mask.bit_count()),"every original guard row")
            total_rows+=len(residual)
            minimum=min(residual)
            ok=minimum>=0
            cells.append(dict(mask=mask,minimum_exact_residual=pair(minimum),passed=ok))
            if ok: passing.append(mask)
        signature=(raw,counts,tuple(passing))
        need(aliases.setdefault(declared["feature_group"],signature)==signature,
             "native identical-feature actors have the same full guarded union membership")
        actual_count_pass=tuple(observed["Hamilton16_counts"])==counts
        rows.append(dict(index=i,context=observed["context"],node=observed["node"],
            actual_policy_f32_hex=raw.hex(),target_counts=list(counts),actual_count_pass=actual_count_pass,
            all30_mask_minima=cells,passing_masks=passing,
            selected_mask=min(passing) if passing else None,passed=actual_count_pass and bool(passing)))
    need(total_rows==33120 and len(aliases)==59,"all72 x full30 exact original guard rows and aliases")
    return dict(schema="N10.actual-native-all30-guarded-count-union.v1",
        passed=proof["passed"] and all(row["passed"] for row in rows),rows=rows,
        exact_original_guard_rows_checked=total_rows,actual_nodes=72,actual_feature_groups=59,
        original_margin=["1","4096"],all30_legal_masks_recomputed=True,
        cloud_real_only_three_mask_pruning_applied_to_native=False,
        independent_F32_roundoff_bridge_assumed=False,model_calls_performed_by_this_guard=0,
        original96_full_media_fee_and_cold_still_required=True)

def configure_single_candidate_caps(family,n8,runtime):
    need(family.RUNTIME is None and not family.COUNTS and not n8.PATH_COUNTS and not n8.PATH_RECORDS,
         "one warm candidate in a clean native process")
    family.configure(runtime)
    Original=family.Capture
    class OneCandidateCapture(Original):
        def enter(self,kind,method):
            runtime.check()
            key=kind+"_"+method
            next_count=family.COUNTS.get(key+"_entered",0)+1
            if next_count>FULL_CAPS[key]:
                runtime.progress["N10_refused_extra_operation"]=dict(
                    key=key,scope="full_or_cache",attempted_ordinal=next_count,model_or_codec_body_entered=False)
                need(False,"one candidate full/cache cap:"+key)
            self.counts[key+"_entered"]=self.counts.get(key+"_entered",0)+1
            family.COUNTS[key+"_entered"]=next_count
            family.PROGRESS["operation"]=key
            family.PROGRESS["current_tree_counts"]=self.counts
            runtime.progress["N10_full_and_cache_counts"]=family.COUNTS
    family.Capture=OneCandidateCapture
    n8.PATH_CAPS=dict(PATH_CAPS)
    runtime.progress["N10_full_and_cache_counts"]=family.COUNTS
    runtime.progress["N10_path_counts"]=n8.PATH_COUNTS
    runtime.progress["N10_model_work_caps"]=dict(full_and_cache=FULL_CAPS,paths=PATH_CAPS)
    OriginalPath=n8.path_capture_class(family,runtime)
    class OneCandidatePathCapture(OriginalPath):
        def enter(self,kind,method):
            key=kind+"_"+method
            next_count=n8.PATH_COUNTS.get(key+"_entered",0)+1
            if next_count>PATH_CAPS[key]:
                runtime.progress["N10_refused_extra_operation"]=dict(
                    key=key,scope="path",attempted_ordinal=next_count,model_or_codec_body_entered=False)
                need(False,"one candidate path cap:"+key)
            super().enter(kind,method)
    return OneCandidatePathCapture

def operation_snapshot(family,n8,runtime,complete=False):
    full,path=family.COUNTS,n8.PATH_COUNTS
    bank=runtime.progress.get("bank_admission_decode_counts",{})
    for seen,caps in ((full,FULL_CAPS),(path,PATH_CAPS)):
        for key,cap in caps.items():
            entered,returned=seen.get(key+"_entered",0),seen.get(key+"_returned",0)
            need(0<=returned<=entered<=cap,"bounded entered/returned native prefix:"+key)
            if complete: need(entered==returned==cap,"one complete native candidate:"+key)
    need(0<=bank.get("returned",0)<=bank.get("entered",0)<=64,"actual bank decode prefix")
    if complete: need(bank["entered"]==bank["returned"]==64 and len(n8.PATH_RECORDS)==72,
                      "all64 bank decodes and72 target-free paths")
    model_total=sum(seen.get(key+"_entered",0) for seen in (full,path)
                    for key in ("model_initial","model_advance","model_policy","model_head"))
    decodes=bank.get("entered",0)+full.get("codec_decode_entered",0)+path.get("codec_decode_entered",0)
    need(model_total<=1480 and decodes<=1056,"complete single-candidate model/codec budget")
    return dict(schema="N10.single-candidate-native-operation-counts.v1",
        full_tree_and_cached_actor=dict(full),target_free_paths=dict(path),bank_admission_decode=bank,
        total_actual_model_calls_entered=model_total,total_codec_decode_entered=decodes,
        completed_target_free_paths=len(n8.PATH_RECORDS),full_candidate_completed=complete,
        failed_entered_prefix_included=True,raw_encoder_forwards=0,new_solver_calls=0,new_VJP=0,
        extra_zero_model_calls=0,maximum_complete_model_calls=1480,maximum_complete_codec_calls=3648)


def run_single_warm(request,runtime):
    """Called once by ROOT's source-pinned original bounded native driver."""
    need("torch" not in sys.modules,"positive private admission before Torch import")
    loaded,original_spec=load_closure(request,runtime)
    n8,core,path_api,R,protocol=(loaded[key] for key in
        ("n8_runner","core","path_api","original_runtime","private_protocol"))
    need(runtime.spec["phase"]=="warm" and runtime.budget==R.BUDGETS["warm"],
         "unchanged original native warm envelope")
    private=admit_private_return(request,runtime,protocol)
    R.admit_private_tmp(runtime)
    runtime.progress["private_tmp"]["inherited_by_solver_child"]=False
    runtime.progress["N10_solver_children"]=0
    modules=n8.load_originals(original_spec,runtime,R)
    seed,bank_pin=R.admit_with_decode_cost(original_spec,runtime,modules)
    need(seed["rho_numerator"]==84,"same original qualified seed, bank and floors")
    anchor,target=admit_completed_N8_zero(request,runtime,seed,core,n8,private)
    family,media=(modules[key] for key in ("common_actual_family","neural_media_model"))
    PathCapture=configure_single_candidate_caps(family,n8,runtime)
    attempt=dict(schema="N10.original-native-one-candidate-warm.v1",label=LABEL,status="not_evaluated",
        private_return_admission=private["admission"],actual_private_result=private["actual_result"],
        completed_original_zero=anchor["admission"],bank_admission=bank_pin,
        original_N8_generator_and_gate_sources_retained=True,original_gamma=["1","4096"],
        actual_wrapper="I100",new_solver_calls=0,new_raw_encoder_forward=0,new_VJP=0,
        extra_zero_model_calls=0,training_contexts=8,heldout_contexts=0,
        global_optimum_claimed=False,automatic_adoption=False,independent_cold_pass_claimed=False)
    runtime.progress["N10_attempt"]=attempt
    model=None
    try:
        with runtime.phase("one_F32_policy_write","original115 allowed words; entire827123 checkpoint exact sphere check"):
            candidate_raw,edit=core.write_policy_checkpoint(anchor["raw"],seed["origin_raw"],
                anchor["layout"],private["policy"],runtime.check)
            need(candidate_raw[57088:57548]==private["packed"],
                 "native once-rounded policy bytes equal the whole private diagnostic")
            layout=dict(anchor["layout"],sha256=sha(candidate_raw))
            checkpoint_pin=runtime.write("checkpoints/"+LABEL+".f32le",candidate_raw)
            layout_pin=runtime.json("checkpoints/"+LABEL+".layout.json",layout)
            edit_pin=runtime.json("checkpoints/"+LABEL+".edit.json",edit)
            attempt.update(checkpoint=checkpoint_pin,layout=layout_pin,edit=edit_pin)
            model=media.from_checkpoint(candidate_raw,layout)
        with runtime.phase("actual72_and_all30_cells","original F32 actor words and exact complete native guard union"):
            policy_proof,actor_pin=n8.cached_actor(model,anchor,target,modules,runtime,core,LABEL)
            attempt["cached_actual_actor"]=actor_pin
            union=all30_native_guard(core,target,policy_proof,private["target"],runtime.check)
            union_pin=runtime.json("cached_actor/"+LABEL+".all30-guard.json",union)
            attempt["all30_guard"]=union_pin
            combined=dict(policy_proof,count_only_pass=policy_proof["passed"],
                passed=policy_proof["passed"] and union["passed"],all30_guard=union_pin,
                full_native_count_union_checked=True,real_three_mask_pruning_used=False)
            combined_pin=runtime.json("cached_actor/"+LABEL+".combined-proof.json",combined)
            attempt["combined_actual_actor"]=combined_pin
        if not combined["passed"]:
            attempt.update(status="actual_F32_count_union_rejected",scientific_eligible=False,
                actual_original96_pass_claimed=False,full_endpoint=None,
                reason="once-rounded actual native actor failed the original guarded count union")
            complete=False
        else:
            with runtime.phase("one_actual_endpoint","all8 full trees,96 qualities,608 media and72 target-free paths"):
                actual=n8.actual_endpoint(LABEL,model,checkpoint_pin,layout_pin,edit,seed,anchor,
                    modules,core,path_api,runtime,PathCapture,combined)
            gate=actual["endpoint"]["gate"]
            comparisons={}
            for profile in ("mean","recursive_mean_variance","implicit_cubic_q8over9"):
                before=anchor["summary"]["objectives"][profile]
                after=gate["objectives"][profile]
                lower_gain=fraction(after[0])-fraction(before[1])
                comparisons[profile]=dict(zero_interval=before,candidate_interval=after,
                    certified_lower_gain=pair(lower_gain),strict_gain=lower_gain>0)
            attempt["actual_original_objective_comparisons"]=comparisons
            attempt.update(status="warm_evaluated_pending_independent_cold",
                full_endpoint=actual,scientific_eligible=gate["scientific_eligible"],
                actual_original96_pass_claimed=gate["original96_pass"],
                actual_original_three_fee_caps_pass=gate["three_law_common_anchor_fee_cap_pass"])
            complete=True
        counts=operation_snapshot(family,n8,runtime,complete)
        attempt["actual_operation_counts"]=runtime.json("ACTUAL_OPERATION_COUNTS.json",counts)
        attempt["result"]=runtime.json("WARM_CANDIDATE.json",{k:v for k,v in attempt.items() if k!="result"})
        return attempt
    finally:
        runtime.progress["N10_final_prefix_counts"]=operation_snapshot(family,n8,runtime,False)
        if model is not None: del model
        gc.collect()
