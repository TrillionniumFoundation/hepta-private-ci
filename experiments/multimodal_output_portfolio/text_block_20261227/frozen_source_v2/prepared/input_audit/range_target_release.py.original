"""Only this module opens Range private targets, after complete saved generation."""
from pathlib import Path
from fresh_io import canonical,parse,stable,relative
from range_stage_common import (need,identity,pin,member_map,path_root,ORDER,SELECTED_SHA,
                               SAVED_ROOT,SAVED_MF,SAVED_COMMIT,SHA,COMMIT)
import fresh_generate as generation
import neural_media_codecs as codec

REMAINING_MF="c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22"
REMAINING_ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-remaining-range-windows-29c21622-20261226-v3"

class PrivateOpenGate:
    """An audit guard enforces the frozen runner's one-way phase order."""
    def __init__(self):
        self.opened=False
        self.allowed=set()
        self.actual_open_attempts=0
    def audit(self,event,args):
        if event.startswith("socket.") or event.startswith("urllib.") or event in (
                "subprocess.Popen","os.system","os.posix_spawn","os.fork"):
            raise RuntimeError("Offline generation/scoring has no network or subprocess")
        if event=="import" and args and str(args[0]).split(".")[0] in (
                "torch","transformers","av","fresh_private_window","epic_media_windows"):
            raise RuntimeError("No new foundation model, private selector or media window in this role")
        if event=="open" and args and type(args[0]) in (str,bytes):
            text=args[0].decode() if type(args[0]) is bytes else args[0]
            if "private" in Path(text).parts:
                need(self.opened and str(Path(text).absolute()) in self.allowed,
                     "Private target path is not released")
                mode=args[1] if len(args)>1 else None
                flags=args[2] if len(args)>2 else 0
                import os
                need((mode is None or (type(mode) is str and not any(c in mode for c in "wax+")))
                     and (type(flags) is not int or flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)==0),
                     "Private originals remain read-only")
                self.actual_open_attempts+=1
    def release(self,paths,proof,proof_raw):
        need(not self.opened and proof.get("schema")=="natural400.ranged-generation-closed.v3"
             and proof.get("complete") is True and proof.get("bundles")==48 and proof.get("hard_payloads")==192
             and proof.get("group_acknowledged_complete") is True
             and proof.get("all_complete_typed_captures_read") is True
             and proof.get("complete_typed_capture_count")==1220+36*proof["actual_routed_repairs"]
             and proof.get("target_bodies_opened")==0 and self.actual_open_attempts==0
             and canonical(proof)==proof_raw,"One-way release after full saved-generation proof")
        self.allowed={str(p) for p in paths}
        need(len(self.allowed)==80,"Exactly sixteen descriptor paths and sixty-four target payloads")
        self.opened=True

def prepare_public(cohort_sources,original_inputs,observed,source,reader,output):
    """Inspect only public controls/member identities, not the target descriptors or payloads."""
    selected=parse(source["SELECTED_METADATA.original.json"])["selected"]
    need(len(cohort_sources["rows"])==len(original_inputs["rows"])==len(observed["rows"])==16,
         "Full sixteen-row provenance before target capability construction")
    ready=[];remaining_identity=set()
    for i,(evidence,entry,obs,metadata) in enumerate(zip(
            cohort_sources["rows"],original_inputs["rows"],observed["rows"],selected)):
        saved=i==0
        expected_root=SAVED_ROOT if saved else REMAINING_ROOT+"/first_window_%02d_v3"%i
        need(entry["producer_root"]==evidence["producer_root"]==expected_root,
             "Actual explicit producer path, not an older failed version")
        root=path_root(expected_root)
        p=evidence["preparation_identity"]
        need(p==entry["preparation_identity"] and p["source_manifest_sha256"]==(SAVED_MF if saved else REMAINING_MF)
             and p["source_profile"]==("natural400.saved-range-window-source.v2" if saved
                                      else "natural400.remaining-range-window-source.v3")
             and COMMIT.fullmatch(p["source_commit"])
             and all(SHA.fullmatch(p[k]) for k in ("publication_sha256","input_binding_sha256")),
             "Exact new producer source pin; later revisions need a new explicit profile")
        if saved:need(p["source_commit"]==SAVED_COMMIT,"Original saved-admission publication")
        else:remaining_identity.add((p["source_commit"],p["publication_sha256"]))
        member_raw=reader.read(root,"FILE_MANIFEST.json",entry["files"]["FILE_MANIFEST.json"],
                               "producer_%02d_FILE_MANIFEST.json"%i,16*1024**2)
        members=member_map(parse(member_raw))
        need(members.get("source/SOURCE_MANIFEST.json",{}).get("sha256")==p["source_manifest_sha256"],
             "Actual archived producer source manifest")
        prefix="" if saved else "science/window/"
        descriptor="private/TARGET_RETURN.original.json" if saved else "private/TARGET_RETURN.json"
        descriptor_member=prefix+descriptor
        need(descriptor_member in members
             and members[descriptor_member]["sha256"]==obs["private_target_commitment"]==
                 evidence["private_target_commitment"],
             "Original private descriptor is already committed by the observed bytes")
        public_name=prefix+"public/OBSERVED_MANIFEST.json"
        need(members.get(public_name)==evidence["public_manifest"]==entry["files"][public_name],
             "Committed private descriptor belongs to this exact observed producer")
        public=parse(reader.read(root,public_name,entry["files"][public_name],
                                 "producer_%02d_OBSERVED_MANIFEST.json"%i))
        need(public["episode_id"]==ORDER[i] and public["private_target_commitment"]==obs["private_target_commitment"]
             and public["source_selection_sha256"]==SELECTED_SHA
             and public["preparation_identity"]==p and public["inputs"]==evidence["public_inputs"],
             "Original public commitment/provenance remains unchanged")
        authority=entry["root_success_authority"]
        normal=reader.normal(entry["normal"],"producer_%02d"%i)
        need(normal["job_id"]==authority["normal_job_id"]==evidence["normal"]["job_id"]
             and authority["complete_archive_verified_by_root"] is True
             and authority["source_and_payloads_verified_by_root"] is True
             and authority["private_target_binding_verified_by_root"] is True,
             "Root-authorized actual successful predecessor, including its original private archive")
        receipt=parse(reader.read(root,"ARCHIVE_RECEIPT.json",entry["files"]["ARCHIVE_RECEIPT.json"],
                                  "producer_%02d_ARCHIVE_RECEIPT.json"%i))
        need({k:receipt[k] for k in ("bytes","sha256")}==authority["archive"]==
             evidence["root_archive_authority"]["archive"],"Actual original archive identity")
        for name in ("FAILURE.json","OUTER_FAILURE.json","FINALIZATION_FAILURE.json",
                     "science/FAILURE.json","science/window/FAILURE.json","science/window/FINALIZATION_FAILURE.json"):
            need(name not in members and not (root/name).exists(),"No failed current producer")
        if saved:
            process=parse(reader.read(root,"PROCESS.json",entry["files"]["PROCESS.json"],
                                      "producer_00_PROCESS.json"))
            result=parse(reader.read(root,"RESULT.json",entry["files"]["RESULT.json"],
                                     "producer_00_RESULT.json"))
            need(process.get("status")=="PASSED" and process.get("error") is None
                 and process.get("pending") is None and process.get("finalization_errors")==[]
                 and result.get("complete") is True and result.get("original_source_status")=="FAILED"
                 and result.get("original_qualification_relabelled") is False,
                 "Successful saved-data producer does not change its old failed codec operation")
            need(result["exported"]["private_original_target_return"]==
                 {"name":descriptor,**members[descriptor_member]},"Original exported descriptor identity")
        else:
            process=parse(reader.read(root,"PROCESS.json",entry["files"]["PROCESS.json"],
                                      "producer_%02d_PROCESS.json"%i))
            child=parse(reader.read(root,"science/CHILD_RESULT.json",entry["files"]["science/CHILD_RESULT.json"],
                                    "producer_%02d_CHILD_RESULT.json"%i))
            need(process.get("exit_code")==0 and process.get("timed_out") is False
                 and child.get("passed") is True and child.get("error") is None
                 and child.get("complete_window_returned") is True,
                 "Complete actual remaining-window operation")
        target_members=[]
        for mode in range(4):
            name="private/targets/%d.raw"%mode
            need(prefix+name in members,"Every target payload is in the original full archive")
            pin(members[prefix+name])
            need(0<members[prefix+name]["bytes"]<=32768,"Bounded actual hard-target format")
            target_members.append({"name":name,**members[prefix+name]})
        ready.append({"ordinal":i,"episode_id":ORDER[i],"metadata":{k:metadata[k] for k in
                      ("participant_id","group_id","public_split","source_url")},
            "producer_root":str(root),"window_root":str(root if saved else root/"science/window"),
            "source":p,"descriptor":{"name":descriptor,**members[descriptor_member]},
            "targets":target_members,"observed_commitment":obs["private_target_commitment"],
            "normal":normal,"archive_authority":authority})
    need(len(remaining_identity)==1,"One reviewed actual source publication for all fifteen remaining windows")
    output.json("PRIVATE_DESCRIPTOR_ADMISSION.public.json",{
        "schema":"natural400.ranged-target-descriptor-identities.v1","rows":ready,
        "private_body_reads":0,"root_archive_authority_is_not_autonomous_private_content_verification":True})
    return tuple(ready)

def release_targets(cohort,generation_gate,proof,descriptors,observed,private_gate,output,*,meter):
    """No target path is opened until all original complete returns have closed/read back."""
    need(generation.ready(cohort)==generation_gate==proof["generation_gate"]
         and proof["complete"] is True and len(descriptors)==16,"Complete fixed generation remains unchanged")
    proof_raw=stable(output.root/"GENERATION_CLOSED.json",4*1024**2)
    need(canonical(proof)==proof_raw and private_gate.actual_open_attempts==0,"Actual durable full-generation marker")
    paths=[]
    for row in descriptors:
        root=Path(row["window_root"])
        paths.append(relative(root,row["descriptor"]["name"]))
        paths.extend(relative(root,x["name"]) for x in row["targets"])
    # This snapshot has no target body. Its append is not a durable receipt.
    meter.snapshot("all48_closed_before_range_private_target_open",{
        "generation_proof":identity(proof_raw),"complete_bundles":48,"complete_hard_payloads":192,
        "target_body_reads_before_this_point":0})
    meter.store.flush("before_private_target_release")
    private_gate.release(paths,proof,proof_raw)
    all_targets=[];actual=[]
    for i,(entry,visible) in enumerate(zip(descriptors,observed["rows"])):
        root=Path(entry["window_root"]);record=entry["descriptor"]
        output.check();meter.store.gate()
        raw=stable(relative(root,record["name"]),4*1024**2)
        meter.snapshot("range_private_target_return_%02d"%i,raw)
        need(identity(raw)=={k:record[k] for k in ("bytes","sha256")}
             and identity(raw)["sha256"]==visible["private_target_commitment"],
             "Original complete private descriptor before semantic inspection")
        value=parse(raw)
        need(type(value) is dict and set(value)=={"row","source","targets","trace","partial_source"},
             "Actual Range target-return format, not the old full-GET private format")
        row=value["row"];metadata=entry["metadata"]
        need(row["id"]==ORDER[i] and row["candidate_index"]==i
             and row["participant_id"]==metadata["participant_id"]
             and row["source_group"]==metadata["group_id"]
             and row["experimental_split"]=="prospective"
             and row["annotation_source_split"]==metadata["public_split"]
             and row["source_url"]==metadata["source_url"]
             and row["target_or_annotation_visible_to_generator"] is False,
             "The exact preregistered window and public group mapping")
        need(value["targets"]==entry["targets"] and len(value["targets"])==4,
             "All original target payloads match their admitted archive identities")
        need(value["source"]["episode_id"]==ORDER[i]
             and value["source"]["url"]==metadata["source_url"]
             and value["source"]["selection_sha256"]==SELECTED_SHA,"Original target source binding")
        target=[]
        for mode,item in enumerate(value["targets"]):
            output.check();meter.store.gate()
            body=stable(relative(root,item["name"]),32768)
            meter.snapshot("range_private_target_bytes_%02d_%d"%(i,mode),body)
            need(identity(body)=={k:item[k] for k in ("bytes","sha256")},"Original complete target hard bytes")
            decoded=meter.call("fresh_actual_target_decode",codec.decode,mode,body)
            need(decoded[0] is True,"Actual canonical target decode")
            target.append(decoded)
        all_targets.append(tuple(target))
        actual.append({"ordinal":i,"descriptor":{k:record[k] for k in ("bytes","sha256")},
                       "target_payloads":[{k:t[k] for k in ("bytes","sha256")} for t in value["targets"]]})
    need(private_gate.actual_open_attempts==80,"Exactly sixteen descriptor reads and sixty-four payload reads")
    meter.snapshot("range_all_private_targets_released",{"rows":tuple(actual),
        "private_original_opens":80,"all_generation_completed_before_first_read":True})
    output.json("TARGET_RELEASE_RECEIPT.json",{"schema":"natural400.ranged-target-release.v1",
        "complete":True,"original_target_descriptor_reads":16,"original_target_payload_reads":64,
        "actual_decode_calls":64,"generation_closed":identity(proof_raw),"rows":actual,
        "source_selection_sha256":SELECTED_SHA,"selector_or_window_replayed":False})
    return tuple(all_targets)
