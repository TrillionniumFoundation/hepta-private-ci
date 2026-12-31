"""Read public ZIP, metadata and stage evidence only; no model or Tensor loading."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import traceback
import zipfile

PINS = {
    "public_review/results/QUALIFICATION.json": (177713,"a43e90d7ea60ccb04b583d1d7051e33e68a47c33026c1d21d9ee5080eb12fe88"),
    "public_review/RUN_RECEIPT.json": (31533,"d00e8f246828638faf4671d36a0039e48cb77e350434fe6bf735d0ca9567c6f0"),
    "ROG_RUN_RECEIPT.json": (6457,"90beb89a9f82266a2a395f3020c4806d4b9dd1e9590d8de3114a7c10f758ca3c"),
    "ARTIFACT_REVIEW.json": (9013,"c6ef9c37143cde4b22cb97ea225bf636e83af7d503ec7cc7e6d6e4e4b103e8e7"),
    "global_law_gradient_work/artifacts/global_law_gradient_artifact_manifest.json":
        (30212,"4cc71a7aea8312632cb7ec8fef49f860096b5f60686a4c340220dd67c99371cf"),
}
MODEL_CALL_COST = {
    "image":dict(full_forward_entries=1,full_forward_completed=1,stem_entries=1,decoder_entries=1,
        completed_block_events=112,completed_dense_macs=625664,completed_output_tensor_bytes=12544),
    "speech":dict(full_forward_entries=1,full_forward_completed=1,stem_entries=1,decoder_entries=1,
        completed_block_events=256,completed_dense_macs=1851392,completed_output_tensor_bytes=65536),
}


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--actual-root",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    root=Path(args.actual_root).resolve();public=root/"public_review"
    rows=[];ids={}
    report=dict(schema="hepta.global-law-archive-partial-readonly-review.v1",passed=False,
        checks=rows,identities=ids,model_calls=0,root_solves=0,native_calls=0,
        backwards=0,private_tensor_values_loaded=0,private_archive_members_read=0)
    def check(name,condition,observed=None):
        rows.append(dict(name=name,passed=bool(condition),observed=observed))
    def read(relative):
        path=root/relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError("bounded public review path")
        if path.stat().st_size>8*1024*1024:raise ValueError("public read cap")
        raw=path.read_bytes();ids[relative]=identity(raw)
        if relative in PINS and (len(raw),identity(raw)["sha256"])!=PINS[relative]:
            raise ValueError("original pinned metadata")
        return raw
    def doc(relative):return json.loads(read(relative))
    try:
        q=doc("public_review/results/QUALIFICATION.json")
        run=doc("public_review/RUN_RECEIPT.json")
        rog=doc("ROG_RUN_RECEIPT.json")
        prior_review=doc("ARTIFACT_REVIEW.json")
        manifest=doc("global_law_gradient_work/artifacts/global_law_gradient_artifact_manifest.json")
        archives=manifest["archives"];pub=archives["public"]
        relative="global_law_gradient_work/"+pub["original_relative_path"]
        raw=read(relative)
        check("public_zip_identity",identity(raw)=={k:pub[k] for k in ("bytes","sha256")})
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names=archive.namelist()
            check("public_exact_60_names",len(names)==60 and len(set(names))==60 and set(names)==set(pub["members"]))
            total=0
            for info in archive.infolist():
                name=info.filename;parts=PurePosixPath(name)
                if (parts.is_absolute() or ".." in parts.parts or info.is_dir()
                        or info.file_size>4*1024*1024):
                    raise ValueError("public member shape")
                data=archive.read(info);total+=len(data)
                if total>8*1024*1024:raise ValueError("public expanded cap")
                pin=pub["members"][name]
                check("public.member."+name,identity(data)==pin)
                check("public.extracted."+name,identity(read("public_review/"+name))==pin)
                check("public.no_raw_tensor."+name,
                      not name.startswith(("private/","inputs/"))
                      and not name.endswith((".pt",".sqlite",".npz",".u8",".s16le")))
        check("source_before_after",run["source_before"]==run["source_after"] and run["sources_unchanged"])
        check("39_packet_files",len(run["source_before"])==39)
        for name,pin in run["source_before"].items():
            check("packet.member."+name,pub["members"]["sources/"+name]==pin)
        frozen=doc("public_review/sources/metadata/SOURCE_FREEZE_V3.json")
        check("22_science_sources",len(frozen["files"])==22)
        for row in frozen["files"]:
            name="science_repo/"+row["relative_path"]
            check("science.member."+name,run["source_before"][name]=={k:row[k] for k in ("bytes","sha256")})
        check("16_original_inputs_before_after",len(run["input_before"])==16 and
              run["input_before"]==run["input_after"]==run["provided_input_after"] and run["inputs_unchanged"])
        check("prior_manifest_unchanged",run["execution_dependency_manifest"]==run["execution_dependency_manifest_after"])
        private={}
        for key,archive in archives.items():
            if key in ("public","model_inputs","prior_inputs"):continue
            for name,pin in archive["members"].items():
                check("private_metadata_prefix."+name,name.startswith("private/") and name.endswith(".pt"))
                if name.removeprefix("private/") in private:raise ValueError("duplicate private identity")
                private[name.removeprefix("private/")]=pin
        check("14_private_metadata_bindings",private==q["private_tensor_files"] and len(private)==14)
        for key in ("model_inputs","prior_inputs"):
            expected={name.removeprefix("inputs/"):pin for name,pin in archives[key]["members"].items()}
            check(key+".eight_names",len(expected)==8)
            for name,pin in expected.items():
                check(key+"."+name,run["input_before"][name]==pin)
        check("operator_archive_metadata",prior_review["all_exact"] and prior_review["public_member_count"]==60
            and prior_review["private_tensor_count"]==14 and not prior_review["private_tensor_values_deserialized"])
        for key,archive in archives.items():
            peer=prior_review["archives"][key]
            check("archive.peer_identity."+key,{k:archive[k] for k in ("bytes","sha256")}==
                {k:peer["original"][k] for k in ("bytes","sha256")} and peer["member_count"]==len(archive["members"])
                and peer["crc"] and peer["all_exact"] and peer["is_private"]==archive["is_private"])
        deliveries=prior_review["delivery_files_including_manifest"]
        check("delivery_caps",len(deliveries)==11 and all(x["bytes"]<=4194304 for x in deliveries)
            and sum(x["bytes"] for x in deliveries)==14857998==manifest["total_delivery_bytes_including_manifest"])
        check("one_scientific_launch",run["scientific_entry_attempts"]==1 and
            rog["authoritative_status"]["job_id"]=="1a2c4d0d94d-49c7-1c44c"
            and rog["authoritative_status"]["state"]=="succeeded" and rog["authoritative_status"]["exit_code"]==0)
        check("quiescence_before_artifacts",run["whole_tree_quiescent_before_artifact_io"]
            and run["supervision"]["complete_tree_quiescent"] and run["supervision"]["cleanup"]["complete"]
            and run["supervision"]["scientific_exit_code"]==0 and not run["supervision"]["scientific_timeout"])
        check("passed_transport",run["passed"] and run["scientific_passed"] and run["counts_match"]
            and not run["artifact_errors"] and not run["preservation_errors"]
            and run["transport_error"] is None and manifest["passed"])
        check("resource_requested_vs_observed",run["resources"]["affinity"]==[0]
            and run["resources"]["per_process_rlimit_as"]==[17179869184]*2
            and q["environment"]["torch"]=="2.9.1+cpu"
            and q["environment"]["torch_threads"]==q["environment"]["interop_threads"]==1)
        partial=read("public_review/results/PARTIAL.jsonl")
        check("partial_final_newline",partial.endswith(b"\n"))
        events=[json.loads(line) for line in partial.splitlines()]
        schedule=["source_and_original_prerequisites"]
        for kind in ("image","speech"):
            schedule += [kind+".construct_original",kind+".first.0.enter",kind+".first.0.complete",
                kind+".first.1.enter",kind+".first.1.complete",kind+".global_cotangent.enter",
                kind+".global_cotangent.complete",kind+".replay.0.enter",kind+".replay.0.gradient_retained",
                kind+".replay.1.enter",kind+".replay.1.gradient_retained",kind+".complete"]
        check("25_fixed_stage_order",[x["stage"] for x in events]==schedule)
        values={row["kind"]:row for row in q["reports"]}
        totals={key:0 for key in MODEL_CALL_COST["image"]}
        for index,event in enumerate(events):
            stage=event["stage"];parts=stage.split(".")
            check("partial.index."+str(index),event["index"]==index)
            check("partial.time."+str(index),math.isfinite(event["elapsed_seconds"]) and event["elapsed_seconds"]>=0
                and (index==0 or event["elapsed_seconds"]>=events[index-1]["elapsed_seconds"]))
            if index==0:
                check("partial.no_meter_before_setup",event["meter"] is None)
                continue
            kind=parts[0]
            if len(parts)==4 and parts[1] in ("first","replay") and parts[-1] in ("complete","gradient_retained"):
                for key,amount in MODEL_CALL_COST[kind].items():totals[key]+=amount
                check("partial.detail."+stage,event["detail"]==values[kind][parts[1]+"_pass" if parts[1]=="first" else "replay"][int(parts[2])])
            elif parts[-1]=="complete" and len(parts)==3:
                check("partial.global."+stage,event["detail"]==dict(value=values[kind]["global_value"],digest=values[kind]["law_content_digest"]))
            elif len(parts)==2 and parts[-1]=="complete":
                check("partial.modality."+stage,event["detail"]==dict(passed=values[kind]["passed"]))
            check("partial.actual_cost."+str(index),event["meter"]==totals)
        check("partial.final_total",totals==q["actual_forward_counts"])
        numerical={}
        trace=json.loads(read("public_review/results/IMPLICIT_TRACE.json"))["records"]
        for index,(kind,record) in enumerate(values.items()):
            meta=record["metadata"];schema=meta["actual_state_dict_schema"]
            count=sum(math.prod(row["shape"]) for row in schema)
            active=[row for row in schema if row["active"]]
            active_count=sum(math.prod(row["shape"]) for row in active)
            check(kind+".parameter_schema",len(schema)==22 and len(active)==18 and count==meta["parameters"]["allocated_parameters"]
                  and active_count==meta["parameters"]["active_parameters"] and sum(meta["group_counts"].values())==active_count)
            check(kind+".fixed_half_state",meta["fixed_initial_boundary"]==meta["fixed_initial_ready"]==.5)
            check(kind+".original_cast_only",meta["checkpoint_cast_only"] and
                all(row["original_dtype"]=="float32" and row["execution_dtype"]=="float64" for row in schema))
            mass_expected=1/(1+.02+.005*math.tanh(record["global_value"]))
            mass_observed=trace[2*index+1]["continuation_mass"]
            check(kind+".cotangent_mass_diagnostic",abs(mass_observed-mass_expected)<=8*math.ulp(mass_expected))
            numerical[kind]=dict(global_value=record["global_value"],
                utility_absolute_difference=record["utility_vs_original"]["max_absolute_error"],
                parameter_gradient_max_absolute_difference=max(x["max_absolute_error"] for x in record["parameter_gradient_vs_original"].values()),
                input_gradient_max_absolute_difference=record["input_gradient_vs_original"]["max_absolute_error"],
                original_output_max_absolute_difference=max(x["max_absolute_error"] for b in record["first_pass"] for x in b["output_vs_original"]["tensors"].values()),
                all_same_layout_replay_tensors_bitwise=all(x["bitwise"] for b in record["replay"] for x in b["output_replay"]["tensors"].values()),
                squared_group_gradient_norms=record["parameter_gradient_squared_l2"],
                active_parameters=active_count,allocated_parameters=count,
                cotangent_mass_observed=mass_observed,cotangent_mass_formula_at_public_U=mass_expected,
                cotangent_mass_formula_is_F64_diagnostic_not_roundoff_proof=True)
        report.update(numerical=numerical,public_member_count=60,source_packet_count=39,
            scientific_source_count=22,original_input_count=16,private_tensor_metadata_count=14,
            partial_stage_count=len(events),original_operator_private_CRC_review_reused=True,
            scientific_seconds=q["elapsed_seconds"],supervisor_seconds=run["supervision"]["scientific_seconds"],
            driver_seconds_before_final_manifest=manifest["driver_seconds_before_final_manifest"],
            created_to_terminal_record_seconds=rog["created_to_terminal_record_seconds"],
            cgroup_scope="Driver and scientific child each observed own membership and memory.max 2 GiB; not a continuous whole-tree memory audit or a backward-memory benchmark.")
        report["passed"]=all(row["passed"] for row in rows)
    except BaseException as error:
        report.update(error_type=type(error).__name__,error=str(error)[:1024],traceback=traceback.format_exc()[-4096:])
    report["check_count"]=len(rows);report["failed_checks"]=[row["name"] for row in rows if not row["passed"]]
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with output.open("xb") as stream:stream.write(raw)
    print(json.dumps(dict(passed=report["passed"],checks=len(rows),output=str(output),**identity(raw))))
    return 0 if report["passed"] else 1


if __name__=="__main__":raise SystemExit(main())
