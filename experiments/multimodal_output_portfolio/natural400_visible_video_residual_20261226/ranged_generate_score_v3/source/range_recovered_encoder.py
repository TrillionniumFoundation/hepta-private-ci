"""Explicit recovered-encoder producer; the failed first run stays FAILED."""
from fresh_io import parse,stable
from range_stage_common import need,pin,identity,path_root,member_map,ORDER,SELECTED_SHA,PYTHON,PYTHON_SHA,COMMIT,SHA
from range_stage_archive import file_identity
from range_recovered_prior import admit_prior
from range_recovered_returns import check_returns

ENCODER_FILES={
    "RESULT.json","PROCESS.json","OUTPUT_INDEX.json","RECEIPT.json","FULL_PREFIX_MANIFEST.json",
    "SOURCE_AFTER.json","INPUT_AFTER.json","ADMISSION.json","ENCODER_RETURN.original.json",
    "SAVED_RETURN_READBACK.json","ALL_PUBLIC_INPUTS_READY.json","OBSERVED_MANIFEST.json",
    "EMBEDDING_MANIFEST.json","ENVIRONMENT_ADMISSION.json","MODEL_ADMISSION.json",
    "ROOT_ACTUAL_PUBLICATION.original.json","INPUT_BINDING.original.json",
    "PRIOR_PREFIX_ACCEPTANCE.json","PRIOR_ARCHIVE_READBACK.json",
    "STORAGE_QUALIFICATION_ADMISSION.json","GROUP_CLOSE_RETURN.original.json",
    "returns/GROUP_CLOSE.json","ACTUAL_STORAGE_PREFIX.json","ENCODER_ACTUAL_PREFIX.json",
    "ACTUAL_RESOURCE_USAGE.json","prior/INPUT_BINDING.original.json"}

def encoder(entry,source,reader,output):
    required={"root","source_commit","source_manifest_sha256","source_members","files","normal","root_success_authority"}
    need(type(entry) is dict and set(entry)==required,"Complete actual recovered-producer binding")
    root=path_root(entry["root"])
    need(COMMIT.fullmatch(entry["source_commit"]) and SHA.fullmatch(entry["source_manifest_sha256"]),
         "Actual separately reviewed recovery source")
    need(type(entry["files"]) is dict and set(entry["files"])==ENCODER_FILES,"All complete recovery controls")
    loaded={}
    for name in sorted(ENCODER_FILES):
        loaded[name]=parse(reader.read(root,name,entry["files"][name],"recovered_"+name.replace("/","_"),32*1024**2))
    normal=reader.normal(entry["normal"],"recovered_encoder")
    authority=entry["root_success_authority"]
    need(type(authority) is dict and set(authority)=={"job_id","archive","complete_original_archive_verified",
         "all_source_bytes_verified","original_saved_returns_verified","encoder_profile_explicitly_reviewed",
         "all_sixteen_producers_independently_accepted","model_and_environment_independently_accepted",
         "old_failed_prefix_and_readonly_audit_accepted","actual_new_storage_qualification_accepted"},
         "Explicit actual recovery and failed-predecessor authority")
    pin(authority["archive"])
    need(authority["job_id"]==normal["job_id"]
         and all(authority[k] is True for k in authority if k not in ("job_id","archive")),
         "Root accepts the actual complete original archives and readbacks")
    result,process,receipt=(loaded[n] for n in ("RESULT.json","PROCESS.json","RECEIPT.json"))
    need(result.get("schema")=="natural400.encoder-prefix-recovery.result.v1" and result.get("status")=="PASSED"
         and result.get("actual_source_commit")==entry["source_commit"]
         and result.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and result.get("normal_job")==normal["job_id"] and result.get("saved_readback_complete") is True
         and result.get("old_original_status")=="FAILED" and result.get("new_processor_calls")==34
         and result.get("new_model_forward_calls")==34 and result.get("new_pooling_calls")==35
         and result.get("old_pairs_copied_exactly")==29 and result.get("combined_actual_foundation_forwards")==64
         and result.get("cross_producer_named_returns")==257
         and result.get("whole_dataset_hook_counts_fully_observed") is False
         and result.get("target_reads")==0 and result.get("model_parameters_trained") is False
         and result.get("old_failed_success_relabelled") is False,"Actual separately complete recovery")
    need(process.get("status")=="PASSED" and process.get("error") is None and process.get("pending") is None
         and process.get("finalization_errors")==[]
         and loaded["OUTPUT_INDEX.json"].get("finalization_errors")==[]
         and loaded["OUTPUT_INDEX.json"].get("process")==entry["files"]["PROCESS.json"],
         "Recovery inner finalization completed")
    need(receipt.get("schema")=="natural400.encoder-prefix-recovery.receipt.v1"
         and receipt.get("status")=="PASSED" and receipt.get("primary_error") is None
         and receipt.get("finalization_errors")==[] and receipt.get("automatic_retry") is False
         and receipt.get("normal_job_before")==receipt.get("normal_job_after")==normal["job_id"]
         and receipt.get("actual_source_commit")==entry["source_commit"]
         and receipt.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and receipt.get("input_binding_sha256")==result["input_binding_sha256"]
             ==entry["files"]["INPUT_BINDING.original.json"]["sha256"]
         and receipt.get("target_reads")==0 and receipt.get("original_encoder_status")=="FAILED",
         "Actual independent recovery receipt")
    archive=receipt["original_archive"]
    need(archive.get("record")==authority["archive"] and archive.get("preservation_passed") is True
         and archive.get("errors")==[] and archive.get("all_member_SHA_CRC_EOF") is True
         and archive.get("private_target_payloads_in_archive") is False
         and archive.get("path")==str(root.parent/(root.name+".original.zip")),"Complete original public archive")
    output.check();observed_zip=file_identity(archive["path"],3*1024**3)
    output.json("RECOVERED_ENCODER_ARCHIVE_IDENTITY.json",observed_zip)
    need(observed_zip==authority["archive"],"Actual complete recovery ZIP bytes")
    full=loaded["FULL_PREFIX_MANIFEST.json"]
    need(full.get("primary_error") is None and full.get("finalization_errors")==[]
         and full.get("inventory_errors")==[],"No finalization or inventory failure")
    members=member_map(full)
    need(archive["members"]==len(members)+1,"Actual full original archive member count")
    for name,p in entry["files"].items():
        if name not in ("RECEIPT.json","FULL_PREFIX_MANIFEST.json"):
            need(members.get(name)==p,"Recovery control archive membership: "+name)
    for name in ("FAILURE.json","FINALIZATION_FAILURE.json","returns/STORAGE_FAILURE.json"):
        need(name not in members and not (root/name).exists(),"No failed current recovery prefix")
    expected=entry["source_members"];contract=parse(source["ENCODER_RECOVERY_CONTRACT.json"])
    need(type(expected) is dict and set(expected)==set(contract["source_members"])
         and expected.get("SOURCE_MANIFEST.json",{}).get("sha256")==entry["source_manifest_sha256"],
         "Complete independently reviewed recovery source closure")
    for name,p in expected.items():
        pin(p)
        need(all(part not in ("",".","..") for part in name.split("/")) and not name.startswith("/")
             and members.get("source/"+name)==p,"Archived nested recovery source identity")
    need(loaded["SOURCE_AFTER.json"].get("same") is True
         and loaded["SOURCE_AFTER.json"].get("files")==expected,"Actual recovery source unchanged")
    mf=parse(reader.read(root,"source/SOURCE_MANIFEST.json",expected["SOURCE_MANIFEST.json"],"recovery_SOURCE_MANIFEST.json"))
    need(mf.get("schema")=="natural400.encoder-prefix-recovery.source.v1"
         and member_map(mf)=={k:v for k,v in expected.items() if k!="SOURCE_MANIFEST.json"},
         "Complete original reviewed source manifest")
    for group in ("vendor_encoder_members","shared_storage_modules"):
        for name,p in contract[group].items():need(expected.get(name)==p,"Exact inherited numerical/storage member")
    for name,p in parse(source["ENCODER_NUMERIC_WORDS.json"]).items():
        need(expected.get("vendor_encoder_v3/"+name)==p,"Original processor/model/pooling/F32 formulas")
    prior=admit_prior(source,reader,output);fixed=prior["fixed"]
    need(expected["PRIOR_FIXED.json"]==identity(source["ENCODER_FAILED_PRIOR_FIXED.json"])
         and loaded["prior/INPUT_BINDING.original.json"]==prior["values"]["INPUT_BINDING.original.json"]
         and entry["files"]["prior/INPUT_BINDING.original.json"]==prior["members"]["INPUT_BINDING.original.json"]
         and entry["files"]["OBSERVED_MANIFEST.json"]==prior["members"]["OBSERVED_MANIFEST.json"]
         and loaded["OBSERVED_MANIFEST.json"]==prior["values"]["OBSERVED_MANIFEST.json"],
         "Same original cohort and failed-prefix identity, without relabelling")
    original_source={name.split("/",1)[1]:p for name,p in contract["vendor_encoder_members"].items()}
    need(prior["controls"]["SOURCE_AFTER.json"]["files"]==original_source,"The full actually executed vendor closure")
    inputs=loaded["INPUT_BINDING.original.json"];pub=loaded["ROOT_ACTUAL_PUBLICATION.original.json"]
    need(type(inputs) is dict and set(inputs)=={"schema","prior_fixed_sha256","original_input_binding_sha256","group_qualification"}
         and inputs["schema"]=="natural400.encoder-prefix-recovery.inputs.v1"
         and inputs["prior_fixed_sha256"]==expected["PRIOR_FIXED.json"]["sha256"]
         and inputs["original_input_binding_sha256"]==prior["members"]["INPUT_BINDING.original.json"]["sha256"],
         "Only the frozen old cohort and actual shared-recorder success may be supplied")
    need(pub.get("schema")=="natural400.encoder-prefix-recovery.root-publication.v1"
         and pub.get("host")=="desktop" and pub.get("role")=="recover_encoder_saved_prefix"
         and pub.get("output")==str(root) and pub.get("actual_source_commit")==entry["source_commit"]
         and pub.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and pub.get("input_binding_sha256")==entry["files"]["INPUT_BINDING.original.json"]["sha256"]
         and pub.get("all_source_bytes_verified") is True and pub.get("execution_authorized") is True
         and pub.get("same_original_cohort_accepted_by_root") is True
         and pub.get("model_and_environment_complete_accepted_by_root") is True
         and pub.get("actual_group_qualification_complete_accepted_by_root") is True
         and pub.get("original_failed_normal_job_id")==fixed["normal_job"]
         and pub.get("new_operation_counts")=={"processor":34,"model_forward":34,"pooling":35}
         and pub.get("source_only_template",False) is False,"Actual recovery authorization")
    need(loaded["INPUT_AFTER.json"]=={"same":True,"files":{
        "publication":entry["files"]["ROOT_ACTUAL_PUBLICATION.original.json"],
        "inputs":entry["files"]["INPUT_BINDING.original.json"]}},"Source authority and input immutable through finalization")
    admission=loaded["ADMISSION.json"]
    need(admission.get("role")=="recover_encoder_saved_prefix" and admission.get("normal_job")==normal["job_id"]
         and admission.get("actual_source_commit")==entry["source_commit"]
         and admission.get("source_manifest_sha256")==entry["source_manifest_sha256"]
         and admission.get("input_binding_sha256")==result["input_binding_sha256"]
         and admission.get("publication_sha256")==entry["files"]["ROOT_ACTUAL_PUBLICATION.original.json"]["sha256"],
         "Original execution admission is bound to the actual current source and job")
    for k,v in (("original_failed_source_commit",fixed["source_commit"]),
                ("original_failed_source_manifest_sha256",fixed["source_manifest_sha256"]),
                ("original_failed_normal_job",fixed["normal_job"])):
        need(result.get(k)==v==admission.get(k),"Exact failed predecessor provenance")
    ready=loaded["ALL_PUBLIC_INPUTS_READY.json"]
    need(ready.get("complete_rows")==16 and ready.get("public_payloads")==64
         and ready.get("observed_manifest")=={"name":"OBSERVED_MANIFEST.json",**entry["files"]["OBSERVED_MANIFEST.json"]}
         and ready.get("original_input_binding_sha256")==inputs["original_input_binding_sha256"]
         and ready.get("original_normal_job")==fixed["normal_job"] and ready.get("original_status")=="FAILED"
         and ready.get("old_stage_counts")==fixed["expected_counts"] and ready.get("old_pairs")==29
         and ready.get("old_hook_delta_missing_for_thirtieth_forward") is True
         and ready.get("new_model_forwards_so_far")==0 and ready.get("target_reads")==0,
         "All original public inputs were admitted before any new numerical stage")
    recovery_proof=check_returns(loaded,prior,members,entry["files"],normal["job_id"])
    old_archive=loaded["PRIOR_ARCHIVE_READBACK.json"]
    need(old_archive.get("archive")==fixed["archive"] and old_archive.get("all_member_SHA_CRC_EOF") is True
         and old_archive.get("original_job_status")=="FAILED"
         and member_map(old_archive)=={**prior["members"],"FULL_PREFIX_MANIFEST.json":{
             k:fixed["controls"]["FULL_PREFIX_MANIFEST.json"][k] for k in ("bytes","sha256")}},
         "Recovery preserved and rechecked every old original member")
    storage=loaded["STORAGE_QUALIFICATION_ADMISSION.json"];q=inputs["group_qualification"]
    shared=parse(reader.read(root,"source/SHARED_STORAGE_CONTRACT.json",expected["SHARED_STORAGE_CONTRACT.json"],
                             "recovery_SHARED_STORAGE_CONTRACT.json"))
    need(q.get("schema")=="natural400.encoder-prefix-recovery.group-success.v1" and q.get("accepted_by_root") is True
         and storage==result.get("storage_qualification")
         and storage.get("schema")=="natural400.encoder-prefix-recovery.storage-admission.v1"
         and storage.get("passed") is True and storage.get("source_commit")==q["source_commit"]
         and storage.get("source_manifest_sha256")==q["source_manifest_sha256"]
             ==shared["qualification_source_manifest_sha256"]
         and storage.get("executor_manifest_sha256")==q["executor_manifest_sha256"]
             ==shared["qualification_executor_manifest_sha256"]
         and storage.get("case_names")==shared["case_names"]==contract["storage_case_names"]
         and storage.get("shared_modules")==shared["shared_modules"]==contract["shared_storage_modules"]
         and storage.get("cases_replayed")==storage.get("new_model_calls")==0,
         "The actual separately successful recorder qualification is explicitly bound")
    # Verify original normal streams here too; a retained log file alone is not proof of a complete stream.
    qnormal=reader.normal({"job_id":q["normal_job_id"],**q["normal"]},"actual_storage_qualification")
    need(storage["normal"]=={k:v for k,v in qnormal.items() if k not in ("complete","durable")},
         "Qualification status/job/offset/eof/hex/log-byte equality")
    qreceipt=parse(reader.absolute(q["outer_receipt"],"actual_storage_outer_receipt.json"))
    need(qreceipt.get("passed") is True and qreceipt.get("error") is None
         and qreceipt.get("finalization_errors")==[]
         and storage["outer_archive"]["all_member_SHA_CRC_EOF"] is True
         and storage["inner_archive"]["all_member_SHA_CRC_EOF"] is True
         and {k:storage["outer_archive"][k] for k in ("bytes","sha256")}
             ==qreceipt["archive"]["archive_record"],"Both accepted pure-recorder archives remain separate evidence")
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
    post=result["result"]["full_return"]["suffix"]["assets_after"]
    need(set(post)==set(model["assets"]),"All fifteen original assets were rehashed after the suffix")
    for row in api["siblings"]:
        a=model["assets"][row["rfilename"]]
        final=post[row["rfilename"]]
        need(a["bytes"]==row["size"] and {k:final[k] for k in ("bytes","sha256")}==a,
             "Original asset size and actual suffix posthash")
        if "lfs" in row:need(a["sha256"]==row["lfs"]["sha256"],"Original model LFS SHA")
        else:need(final["git_blob_sha1"]==row["blobId"],"Original non-LFS asset Git identity")
    observed=loaded["OBSERVED_MANIFEST.json"]
    embedding=loaded["EMBEDDING_MANIFEST.json"]
    cohort=prior["values"]["COHORT_SOURCE_MANIFEST.json"]
    inputs=prior["values"]["INPUT_BINDING.original.json"]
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
             prior["members"]["COHORT_SOURCE_MANIFEST.json"]["sha256"],
         "Original new-Range producer aggregate, not the old prepare gate")
    need(embedding.get("schema")=="natural400.prefix-recovered-embeddings.v1"
         and embedding["observed_manifest_sha256"]==entry["files"]["OBSERVED_MANIFEST.json"]["sha256"]
         and embedding["selected_manifest_sha256"]==SELECTED_SHA and len(embedding["rows"])==16
         and embedding.get("actual_foundation_forwards")==64 and embedding.get("new_foundation_forwards")==34
         and embedding.get("original_complete_forwards_reused")==30 and embedding.get("original_f32_pairs_reused")==29
         and embedding.get("success_producer_is_independent_of_the_failed_original") is True
         and embedding.get("target_reads")==0,"Explicit complete cross-producer F32 manifest")
    source_identity={k:result[k] for k in ("actual_source_commit","source_manifest_sha256","input_binding_sha256",
        "normal_job","original_failed_source_commit","original_failed_source_manifest_sha256","original_failed_normal_job")}
    need(embedding["source"]==embedding["full_forward_result"]["source"]==source_identity,
         "Complete return and manifest share the actual source/input/job identity")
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
            if 4*i+m<29:
                old_pair=prior["audit_values"]["ORIGINAL_F32_PAIRS.json"][4*i+m]
                need(p==old_pair["identity"]==prior["members"][name],"Old F32 words are reused exactly")
            output.put("inputs/"+name,body)
    for name in ("OBSERVED_MANIFEST.json","EMBEDDING_MANIFEST.json"):
        raw=stable(root/name,2*1024**2)
        need(identity(raw)==entry["files"][name],"Copied manifest remains the original")
        output.put("inputs/"+name,raw)
    report={"normal":normal,"source_commit":entry["source_commit"],
        "source_manifest_sha256":entry["source_manifest_sha256"],"archive_authority":authority,
        "rows":16,"observed_payloads":64,"original_embedding_pairs":64,"new_foundation_calls":0,
        "target_reads":0,"source_interfaces_explicitly_accepted_by_root":True,
        "input_profile":"natural400.prefix-recovered-embeddings.v1",
        "original_failed_encoder":prior["report"],"cross_producer_readback":recovery_proof,
        "actual_storage_qualification_normal":qnormal,
        "archive_consumer_scope":"Whole old/new ZIP hashes plus complete pinned manifests, controls, ACKs and 128 consumed public files; producer/root retain responsibility for full typed graph and ZIP-member readback.",
        "whole_dataset_hook_counts_fully_observed":False}
    output.json("ENCODER_INPUT_ADMISSION.json",report)
    return observed,embedding,cohort,inputs,report
