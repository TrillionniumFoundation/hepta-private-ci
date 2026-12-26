"""Two genuine Cargo artifacts plus eight wire tests, using the original PEN preparation/Owner."""
from pathlib import Path
import json
import os
import re
import byte_inputs as bio
import build_profile
import pen_prepare
import pen_checks
import worker_checks as checks

NAMES=tuple("wire_tests::"+n for n in (
    "fixed_teacher_shape_is_admitted_without_forward","label_field_is_not_an_inference_input",
    "missing_teacher_row_is_rejected","outside_raw_coordinate_domain_is_rejected",
    "alternative_model_bytes_are_rejected","zero_data_identity_is_rejected",
    "request_pin_is_not_self_declared","failed_prefix_serialization_keeps_the_first_error"))
BINARY="hepta-pen-pair-experiment"
OVERLAYS={"hepta-pen-pair-experiment.rs":"codex-rs/hepta-neuron/src/bin/hepta-pen-pair-experiment.rs",
          "pen_pair_policy.rs":"codex-rs/hepta-neuron/src/bin/pen_pair_support/mod.rs"}

ARTIFACT_NAMES=("inference","wire_tests")
ARTIFACT_COPY_CAP=16*1024**2


# Only the two Cargo-selected executables use this local link contract.
CARGO_LINK_CHECK_CAP=4
CARGO_DEPS_ENTRY_CAP=4096
CARGO_LINK_STAT_CAP=CARGO_LINK_CHECK_CAP*(CARGO_DEPS_ENTRY_CAP+12)

def read_cargo_artifact(path,target,key,phase,deadline,limit,book,*,keep=False,expected=None):
    """Read one regular Cargo inode through one name or an observed exact same-target pair."""
    bio.require(key in ARTIFACT_NAMES and phase in ("retain","after") and
        len(book["checks"])<CARGO_LINK_CHECK_CAP and
        not any(r["name"]==key and r["phase"]==phase for r in book["checks"]),
        "four_unique_Cargo_link_checks")
    row=dict(name=key,phase=phase,path=str(path),names=[str(path)],metadata=None,
        directories_before={},directories_after={},fixed_main_probe=None,
        scan_entries=0,scan_complete=False,pin=None,complete=False,first_error=None)
    book["checks"].append(row)
    def error(exc):
        if row["first_error"] is None:
            row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    def stated(p):
        bio.check_time(deadline)
        bio.require(book["lstat_calls"]<CARGO_LINK_STAT_CAP,"bounded_Cargo_link_lstats")
        book["lstat_calls"]+=1
        return list(bio.stamp(p.lstat()))
    def canonical(p):
        bio.check_time(deadline)
        bio.require(book["canonical_calls"]<4*CARGO_LINK_CHECK_CAP,"bounded_Cargo_link_canonical_checks")
        book["canonical_calls"]+=1
        bio.require(p.resolve(strict=True)==p,"canonical_Cargo_link_path")
    try:
        profile=target/"x86_64-unknown-linux-gnu/ci-test";deps=profile/"deps";main=profile/BINARY
        bio.require(path==main or path.parent==deps,"only_selected_main_or_direct_deps_executable")
        for directory in (profile,deps):
            canonical(directory);metadata=stated(directory)
            bio.require(bio.stat.S_ISDIR(metadata[2]),"ordinary_Cargo_profile_directory")
            row["directories_before"][str(directory)]=metadata
        source=stated(path);row["metadata"]=source
        bio.require(bio.stat.S_ISREG(source[2]) and source[5] in (1,2) and
            0<source[6]<=limit,"Cargo_regular_single_or_exact_two_links")
        def consider(candidate,metadata):
            if metadata[:2]!=source[:2]: return
            bio.require(metadata==source and bio.stat.S_ISREG(metadata[2]),
                        "same_complete_Cargo_alias_metadata")
            if str(candidate) not in row["names"]:
                bio.require(len(row["names"])<2,"no_third_Cargo_alias")
                row["names"].append(str(candidate))
        if source[5]==2:
            if path!=main:
                try:
                    m=stated(main);row["fixed_main_probe"]=dict(path=str(main),metadata=m)
                    consider(main,m)
                except FileNotFoundError:
                    row["fixed_main_probe"]=dict(path=str(main),absent=True)
            bio.require(book["scandir_calls"]<CARGO_LINK_CHECK_CAP,"bounded_Cargo_deps_scans")
            book["scandir_calls"]+=1
            with os.scandir(deps) as entries:
                try:
                    while True:
                        bio.check_time(deadline)
                        bio.require(book["scandir_next_calls"]<CARGO_LINK_CHECK_CAP*(CARGO_DEPS_ENTRY_CAP+1),
                                    "bounded_Cargo_deps_next_calls")
                        book["scandir_next_calls"]+=1
                        entry=next(entries,None)
                        if entry is None: row["scan_complete"]=True;break
                        row["scan_entries"]+=1;book["entries_returned"]+=1
                        bio.require(row["scan_entries"]<=CARGO_DEPS_ENTRY_CAP,"bounded_Cargo_deps_entries")
                        candidate=deps/entry.name
                        consider(candidate,stated(candidate))
                except BaseException as exc:
                    error(exc);raise
            bio.require(row["scan_complete"] and len(row["names"])==2,"two_observed_Cargo_names")
        row["names"].sort()
        for name in row["names"]: canonical(Path(name))
        if expected is not None:
            bio.require(expected["complete"] is True and row["names"]==expected["names"] and
                source==expected["metadata"],"same_original_Cargo_pair_at_finalization")
        book["full_read_attempts"]+=1
        p,raw,metadata=bio.read_file(path,deadline,limit,keep=keep,single=source[5]==1)
        row["pin"]=p;book["full_read_returns"]+=1
        bio.require(metadata==source,"Cargo_opened_inode_matches_prechecked_names")
        for name in row["names"]:
            bio.require(stated(Path(name))==source,"Cargo_alias_full_metadata_after_read")
        for directory in (profile,deps):
            current=stated(directory);row["directories_after"][str(directory)]=current
            bio.require(current==row["directories_before"][str(directory)],
                        "Cargo_link_directories_stable_during_read")
        row["complete"]=True
        return p,raw,metadata,row
    except BaseException as exc:
        error(exc);raise

def retain_artifact(path,target,key,output,work,retention,deadline,meter):
    """Preserve the first complete Cargo bytes in two fixed, independent files."""
    destination=output/"execution_artifacts"/key
    row=dict(name=key,path=str(destination),source_path=str(path),reserved_bytes=0,
             source_pin=None,source_metadata=None,source_links=None,pin=None,metadata=None,complete=False,first_error=None)
    bio.require(key in ARTIFACT_NAMES and len(retention["attempts"])<2 and
        all(r["name"]!=key for r in retention["attempts"]),"two_unique_retained_artifacts")
    retention["attempts"].append(row)
    try:
        bio.check_time(deadline)
        size=path.lstat().st_size
        bio.require(0<size<=ARTIFACT_COPY_CAP-retention["reserved_bytes"],
                    "retained_artifact_aggregate_16_MiB")
        bio.require(size<=meter.aggregate_limit-meter.sample(output,deadline,strict=True),
                    "retained_artifact_disk_reservation")
        retention["reserved_bytes"]+=size;row["reserved_bytes"]=size
        p,raw,metadata,links=read_cargo_artifact(path,target,key,"retain",deadline,size,
            retention["Cargo_links"],keep=True)
        bio.require(p["bytes"]==size,"retained_source_size")
        row.update(source_pin=p,source_metadata=metadata,source_links=links)
        saved=pen_prepare.materialize(destination,raw,"100755",output,work,deadline)
        written=work["writes"][-1]
        bio.require(saved=={**p,"mode":"100755"} and written["path"]==str(destination)
            and written["complete"] is True,"retained_executable_full_readback")
        current=written["metadata"]
        bio.require(current[:2]!=metadata[:2] and current[5]==1 and
            current[2]&0o7777==0o755 and os.access(destination,os.X_OK),
            "independent_regular_executable_inode")
        row.update(pin=p,metadata=current,complete=True)
        return p,metadata,row
    except BaseException as exc:
        row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
        raise

def no_configs(cwd,deadline):
    rows=[]
    for base in (cwd,*cwd.parents):
        for suffix in (".cargo/config",".cargo/config.toml"):
            bio.check_time(deadline);p=base/suffix;absent=not os.path.lexists(p)
            rows.append(dict(path=str(p),absent=absent))
            bio.require(absent,"no_undeclared_ancestor_cargo_config")
    return rows

def select(raw,workspace,target,test,deadline,output,work,retention,meter):
    chosen=[];finished=[]
    lines=raw.splitlines()
    bio.require(len(lines)<=20000,"bounded_Cargo_records")
    for line in lines:
        bio.check_time(deadline);r=json.loads(line)
        if r.get("reason")=="build-finished": finished.append(r)
        if r.get("reason")!="compiler-artifact" or r["target"]["name"]!=BINARY: continue
        item=r["target"];crate=workspace/"codex-rs/hepta-neuron"
        bio.require(item["kind"]==["bin"] and item["crate_types"]==["bin"] and
            r["manifest_path"]==str(crate/"Cargo.toml") and
            item["src_path"]==str(crate/"src/bin"/(BINARY+".rs")) and r["profile"]["test"] is test,
            "real_PEN_bin_or_bin_test_artifact")
        chosen.append(r)
    bio.require(len(chosen)==len(finished)==1 and finished[0]["success"] is True,
                "one_closed_Cargo_artifact")
    path=Path(chosen[0]["executable"])
    bio.require(path.resolve(strict=True)==path and path.is_relative_to(target) and
        str(path) in chosen[0]["filenames"] and os.access(path,os.X_OK),"actual_independent_executable")
    key="wire_tests" if test else "inference"
    pin,metadata,saved=retain_artifact(path,target,key,output,work,retention,deadline,meter)
    return dict(path=str(path),pin=pin,metadata=metadata,compiler_artifact=chosen[0],
                build_finished=finished[0],execution_artifact=saved)
