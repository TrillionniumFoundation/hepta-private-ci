"""Admit an actual successful encoder and copy its observed/F32 outputs only."""
from hashlib import sha1,sha256
import importlib.metadata
from pathlib import Path
import platform
import sys
from fresh_io import parse,stable,relative
from range_stage_common import (need,pin,identity,path_root,member_map,Reader,ORDER,SELECTED_SHA,
                                OWNER,PYTHON,PYTHON_SHA,COMMIT,SHA)

ENCODER_FILES={
    "RESULT.json","PROCESS.json","OUTPUT_INDEX.json","RECEIPT.json","FULL_PREFIX_MANIFEST.json",
    "SOURCE_AFTER.json","ADMISSION.json","ENCODER_RETURN.original.json","SAVED_RETURN_READBACK.json",
    "ALL_PUBLIC_INPUTS_READY.json","COHORT_SOURCE_MANIFEST.json","OBSERVED_MANIFEST.json",
    "EMBEDDING_MANIFEST.json","ENVIRONMENT_ADMISSION.json","MODEL_ADMISSION.json",
    "ROOT_ACTUAL_PUBLICATION.original.json","INPUT_BINDING.original.json"}
NUMERIC_FILES=("fresh_encode.py","fresh_encode_calls.py","fresh_model_admission.py",
               "fresh_tensor_words.py","fresh_observed.py","prior_encode_epic64.py",
               "neural_media_codecs.py")

def environment(source,output):
    raw=source["RUNTIME_LOCK.original.json"]
    need(identity(raw)["sha256"]=="d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623",
         "Original complete 39-package lock")
    lock=parse(raw)
    need(platform.system()=="Linux" and platform.python_version()==lock["python"]=="3.12.3"
         and sys.executable==PYTHON and identity(stable(Path(sys.executable).resolve(),16*1024**2))["sha256"]==PYTHON_SHA,
         "Actual restored desktop interpreter, independently bound")
    packages={}
    for d in importlib.metadata.distributions():
        name=d.metadata.get("Name")
        if name:
            key=name.lower().replace("_","-").replace(".","-")
            need(key not in packages,"Unique installed package name")
            packages[key]=d.version
    need(packages==lock["packages"] and len(packages)==39,"All and only original fixed versions")
    tfroot=Path(importlib.metadata.distribution("transformers").locate_file("transformers"))
    sources={}
    for name,record in lock["transformers_sources"].items():
        data=stable(relative(tfroot,name),262144)
        output.put("environment/transformers/"+name,data)
        got={**identity(data),"git":sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
        need(got==record,"Actual original transformer source identity")
        sources[name]=got
    need(len(sources)==10,"All ten original transformer implementation files")
    value={"python":platform.python_version(),"executable":sys.executable,"executable_sha256":PYTHON_SHA,
           "packages":packages,"transformers_sources":sources,"new_model_imports":0,
           "foundation_forwards":0,"scope":"Generation uses NumPy and the frozen hard codecs; no new model loading."}
    output.json("CURRENT_ENVIRONMENT.json",value)
    return value

def encoder(entry,source,reader,output):
    required={"root","source_commit","source_manifest_sha256","source_members","files","normal",
              "root_success_authority"}
    need(type(entry) is dict and set(entry)==required,"Complete root-frozen actual encoder binding")
    root=path_root(entry["root"])
    need(COMMIT.fullmatch(entry["source_commit"]) and SHA.fullmatch(entry["source_manifest_sha256"]),
         "Actual encoder source identity")
    need(type(entry["files"]) is dict and set(entry["files"])==ENCODER_FILES,
         "All successful encoder controls, never a partial/template result")
    loaded={}
    for name in sorted(ENCODER_FILES):
        loaded[name]=parse(reader.read(root,name,entry["files"][name],"encoder_"+name,32*1024**2))
    normal=reader.normal(entry["normal"],"encoder")
    authority=entry["root_success_authority"]
    need(type(authority) is dict and set(authority)=={
        "job_id","archive","complete_original_archive_verified","all_source_bytes_verified",
        "original_saved_returns_verified","encoder_profile_explicitly_reviewed",
        "all_sixteen_producers_independently_accepted","model_and_environment_independently_accepted"},
        "Explicit reviewed predecessor authority")
    pin(authority["archive"])
    need(authority["job_id"]==normal["job_id"]
         and all(authority[k] is True for k in authority if k not in ("job_id","archive")),
         "Root independently accepts the actual successful encoder and complete upstream closures")
    result,process,receipt=(loaded[n] for n in ("RESULT.json","PROCESS.json","RECEIPT.json"))
    need(result.get("schema")=="natural400.ranged-encoder.result.v2" and result.get("status")=="PASSED"
         and result.get("actual_source_commit")==entry["source_commit"]
         and result.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and result.get("normal_job")==normal["job_id"] and result.get("saved_readback_complete") is True
         and result.get("all_public_source_rows")==16 and result.get("public_payloads")==64
         and result.get("target_reads")==0 and result.get("new_model_training") is False
         and result.get("old_failed_producers_relabelled") is False,
         "Actual complete sixteen-row encoder return")
    need(process.get("status")=="PASSED" and process.get("error") is None
         and process.get("pending") is None and process.get("finalization_errors")==[]
         and loaded["OUTPUT_INDEX.json"].get("finalization_errors")==[]
         and loaded["OUTPUT_INDEX.json"].get("process")==entry["files"]["PROCESS.json"],
         "Encoder inner finalization completed")
    need(receipt.get("schema")=="natural400.ranged-encoder.receipt.v2"
         and receipt.get("status")=="PASSED" and receipt.get("primary_error") is None
         and receipt.get("finalization_errors")==[] and receipt.get("automatic_retry") is False
         and receipt.get("normal_job_before")==receipt.get("normal_job_after")==normal["job_id"]
         and receipt.get("actual_source_commit")==entry["source_commit"]
         and receipt.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and receipt.get("target_reads")==0,
         "Actual complete encoder outer receipt")
    archive=receipt["original_archive"]
    need({k:archive[k] for k in ("bytes","sha256")}==authority["archive"]
         and archive.get("all_member_SHA_CRC_EOF") is True
         and archive.get("private_target_payloads_in_archive") is False,
         "Root-confirmed complete original public encoder archive")
    full=loaded["FULL_PREFIX_MANIFEST.json"]
    need(full.get("primary_error") is None and full.get("finalization_errors")==[],"No archive prefix error")
    members=member_map(full)
    for name,p in entry["files"].items():
        if name not in ("RECEIPT.json","FULL_PREFIX_MANIFEST.json"):
            need(members.get(name)==p,"Encoder control membership: "+name)
    for name in ("FAILURE.json","FINALIZATION_FAILURE.json","returns/STORAGE_FAILURE.json"):
        need(name not in members and not (root/name).exists(),"No failed current encoder prefix")
    expected=entry["source_members"]
    need(type(expected) is dict and 20<=len(expected)<=64
         and expected.get("SOURCE_MANIFEST.json",{}).get("sha256")==entry["source_manifest_sha256"],
         "Full actual reviewed encoder source closure")
    for name,p in expected.items():
        pin(p)
        need("/" not in name and name not in ("",".",".."),"Flat source member")
        need(members.get("source/"+name)==p,"Archived encoder source membership")
    after=loaded["SOURCE_AFTER.json"]
    need(after.get("same") is True and after.get("files")==expected,"Actual encoder source-after equality")
    scientific=parse(source["ENCODER_NUMERIC_WORDS.json"])
    need(set(scientific)==set(NUMERIC_FILES),"Unchanged encoder numerical closure is explicit")
    for name,p in scientific.items():
        need(expected.get(name)==p,"Original 64-call/processor/pooling/F32 semantics must remain byte-identical")
    # Source interfaces may be revised only in a separately reviewed upstream publication.
    # The current input/publication bind every actual source word, not just the numerical subset.
    mf=parse(reader.read(root,"source/SOURCE_MANIFEST.json",expected["SOURCE_MANIFEST.json"],
                         "encoder_SOURCE_MANIFEST.json"))
    declared=member_map(mf)
    need(declared=={k:v for k,v in expected.items() if k!="SOURCE_MANIFEST.json"},
         "Original full source manifest, not a caller summary")
    pub=loaded["ROOT_ACTUAL_PUBLICATION.original.json"]
    need(pub.get("actual_source_commit")==entry["source_commit"]
         and pub.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and pub.get("all_source_bytes_verified") is True and pub.get("execution_authorized") is True
         and pub.get("all_sixteen_producers_accepted_by_root") is True
         and pub.get("model_complete_success_accepted_by_root") is True
         and pub.get("environment_complete_success_accepted_by_root") is True
         and pub.get("input_binding_sha256")==entry["files"]["INPUT_BINDING.original.json"]["sha256"],
         "Actual original source/input authorization")
    proof=loaded["SAVED_RETURN_READBACK.json"]
    answer=loaded["ENCODER_RETURN.original.json"]
    need(result["result"]==answer and answer.get("completed_rows")==16
         and answer.get("actual_foundation_forwards")==64
         and answer.get("whole_processor_and_model_returns_retained") is True
         and answer.get("target_reads")==0 and proof.get("passed") is True
         and proof.get("complete_rows")==16 and proof.get("raw_and_unit_pairs")==64
         and proof.get("named_actual_returns")==192 and len(proof["saved_returns_verified"])==257
         and proof.get("model_replays")==proof.get("target_reads")==0,
         "Prior original full-return readback was complete; it is not rerun")
    env=loaded["ENVIRONMENT_ADMISSION.json"]
    model=loaded["MODEL_ADMISSION.json"]
    need(env.get("package_count")==39 and env.get("transformers_source_count")==10
         and env.get("actual_executable")==PYTHON and env.get("executable_sha256")==PYTHON_SHA,
         "Actual original environment admission")
    need(type(model.get("assets")) is dict and len(model["assets"])==15
         and model.get("model_downloads_in_encoder")==0 and model.get("old_failed_recoveries_relabelled") is False
         and model.get("normal",{}).get("exit_code")==0 and model["normal"].get("complete") is True,
         "Prior complete fifteen-asset model gate, independently recorded")
    api=parse(source["MODEL_API.original.json"])
    need(set(model["assets"])=={r["rfilename"] for r in api["siblings"]},"Exact model asset set")
    for row in api["siblings"]:
        a=model["assets"][row["rfilename"]]
        need(a["bytes"]==row["size"],"Original asset size")
        if "lfs" in row:need(a["sha256"]==row["lfs"]["sha256"],"Original model LFS SHA")
    observed=loaded["OBSERVED_MANIFEST.json"]
    embedding=loaded["EMBEDDING_MANIFEST.json"]
    cohort=loaded["COHORT_SOURCE_MANIFEST.json"]
    inputs=loaded["INPUT_BINDING.original.json"]
    selected=parse(source["SELECTED_METADATA.original.json"])
    need(identity(source["SELECTED_METADATA.original.json"])["sha256"]==SELECTED_SHA
         and observed.get("schema")=="natural400.fresh-observed-media.v2"
         and observed.get("selected_manifest_sha256")==SELECTED_SHA
         and observed.get("target_path_or_annotation_in_manifest") is False
         and len(observed["rows"])==16 and len(cohort["rows"])==16 and len(inputs["rows"])==16,
         "Complete original public cohort")
    need(cohort.get("schema")=="natural400.ranged-public-cohort.v2"
         and cohort.get("selected_manifest_sha256")==SELECTED_SHA and cohort.get("complete_rows")==16
         and cohort.get("complete_public_payloads")==64 and cohort.get("public_payload_bytes_copied_exactly") is True
         and cohort.get("target_body_reads")==0 and cohort.get("private_archive_read_by_encoder") is False
         and cohort.get("no_window_or_codec_replay") is True and cohort.get("old_prepare_profile_executed") is False
         and observed["preparation_identity"]["cohort_source_manifest_sha256"]==
             entry["files"]["COHORT_SOURCE_MANIFEST.json"]["sha256"],
         "Original new-Range producer aggregate, not the old prepare gate")
    need(embedding.get("schema")=="natural400.fresh-embeddings.v2"
         and embedding["observed_manifest_sha256"]==entry["files"]["OBSERVED_MANIFEST.json"]["sha256"]
         and embedding["selected_manifest_sha256"]==SELECTED_SHA and len(embedding["rows"])==16
         and embedding.get("actual_foundation_forwards")==64 and embedding.get("target_reads")==0,
         "All sixty-four saved original embeddings")
    counts={r:{"attempted":64,"returned":64,"retained":64} for r in ("processor","model_forward","pooling")}
    finish=embedding["full_forward_result"]
    need(finish.get("complete") is True and finish.get("calls")==counts
         and finish.get("towers")=={"language":64,"vision":32,"audio":16}
         and finish.get("target_accesses")==0,"Original encoder/tower counts")
    for i,(obs,evidence,original,metadata,emb) in enumerate(zip(
            observed["rows"],cohort["rows"],inputs["rows"],selected["selected"],embedding["rows"])):
        need(obs["ordinal"]==evidence["ordinal"]==original["ordinal"]==emb["ordinal"]==i
             and obs["episode_id"]==evidence["episode_id"]==metadata["episode_id"]==emb["episode_id"]==ORDER[i]
             and obs["group_id"]==metadata["group_id"]==emb["group_id"]
             and metadata["group_id"]=="participant:"+metadata["participant_id"],
             "Frozen order, publisher split and distinct participant mapping")
        need(evidence["producer_root"]==original["producer_root"]
             and evidence["preparation_identity"]==original["preparation_identity"]
             and evidence["private_target_commitment"]==obs["private_target_commitment"]
             and evidence["copied_inputs"]==obs["inputs"] and evidence["target_body_reads"]==0,
             "Original public payload and private commitment chain")
        need(evidence["metadata_mapping"]=={**{k:metadata[k] for k in
             ("episode_id","participant_id","group_id","public_split")},
             "source_selected_manifest_sha256":SELECTED_SHA},"Public-only fixed source metadata")
        need(len(obs["inputs"])==len(emb["modalities"])==4,"All four modes")
        for m,(item,words) in enumerate(zip(obs["inputs"],emb["modalities"])):
            need(item["name"]=="observed/%02d/%d.raw"%(i,m)
                 and words["mode"]==m and words["index"]==4*i+m
                 and words["input_sha256"]==item["sha256"],"Encoder actual input binding")
            p={k:item[k] for k in ("bytes","sha256")}
            need(members.get(item["name"])==p,"Observed payload archived")
            body=reader.read(root,item["name"],p,"observed_%02d_%d.raw"%(i,m),32768)
            output.put("inputs/"+item["name"],body)
            f=words["file"];name="embeddings/%02d_%d.f32"%(i,m)
            need(f["name"]==name and f["bytes"]==6144,"Canonical complete F32 pair")
            p={k:f[k] for k in ("bytes","sha256")}
            need(members.get(name)==p,"Embedding payload archived")
            body=reader.read(root,name,p,"embedding_%02d_%d.f32"%(i,m),6144)
            need(identity(body[:3072])["sha256"]==words["raw_f32_sha256"]
                 and identity(body[3072:])["sha256"]==words["unit_f32_sha256"],
                 "Actual raw and normalized F32 word identities")
            output.put("inputs/"+name,body)
    for name in ("OBSERVED_MANIFEST.json","EMBEDDING_MANIFEST.json"):
        raw=stable(root/name,2*1024**2)
        need(identity(raw)==entry["files"][name],"Copied manifest remains the original")
        output.put("inputs/"+name,raw)
    report={"normal":normal,"source_commit":entry["source_commit"],
            "source_manifest_sha256":entry["source_manifest_sha256"],"archive_authority":authority,
            "rows":16,"observed_payloads":64,"original_embedding_pairs":64,"new_foundation_calls":0,
            "target_reads":0,"source_interfaces_explicitly_accepted_by_root":True}
    output.json("ENCODER_INPUT_ADMISSION.json",report)
    return observed,embedding,cohort,inputs,report

def owner(entry,reader,output):
    need(type(entry) is dict and set(entry)=={"root","manifest","root_capture_authority"},
         "Original accepted-owner export binding")
    root=path_root(entry["root"])
    descriptor=entry["manifest"]
    need(type(descriptor) is dict and set(descriptor)=={"name","bytes","sha256"}
         and descriptor["name"]=="OWNER_EXPORT_MANIFEST.json","Canonical accepted-owner manifest")
    raw=reader.read(root,descriptor["name"],{k:descriptor[k] for k in ("bytes","sha256")},"OWNER_EXPORT_MANIFEST.original.json")
    value=parse(raw)
    authority=entry["root_capture_authority"]
    need(type(authority) is dict and set(authority)=={"owner_identity","result_commit","capture_name",
         "original_frame_sha256","all_original_parameters_verified"}
         and authority["owner_identity"]==OWNER
         and authority["result_commit"]=="e7106124bdf9aa75a50d07619d4819e454976270"
         and authority["capture_name"]=="snapshot_001114_selected_complete_owner_after_cohort_gate"
         and SHA.fullmatch(authority["original_frame_sha256"])
         and authority["all_original_parameters_verified"] is True,"Authenticated original accepted owner")
    need(value.get("schema")=="natural400.frozen-accepted-owner-export.v1"
         and value.get("owner_identity")==OWNER and value.get("original_F64_values_preserved") is True
         and value.get("initializer_or_model_replayed") is False
         and all(value["origin"][k]==authority[k] for k in ("result_commit","capture_name","original_frame_sha256"))
         and len(value["parameters"])==17,"Original full accepted owner, never reconstructed from edit codes")
    output.put("owner/OWNER_EXPORT_MANIFEST.json",raw)
    seen=set()
    for record in value["parameters"]:
        name=record["parameter_id"]
        need(type(name) is str and name not in seen and record["file"]["name"]=="parameters/"+name+".npy",
             "Canonical unique original parameter file")
        seen.add(name)
        item=record["file"]
        data=reader.read(root,item["name"],{k:item[k] for k in ("bytes","sha256")},"owner_"+name+".npy",8*1024**2)
        output.put("owner/"+item["name"],data)
    output.json("OWNER_INPUT_ADMISSION.json",{"manifest":identity(raw),"authority":authority,
                                            "parameter_blocks":17,"new_initializer_calls":0})
    return raw
