"""One fixed archive-to-cohort conversion; same NumPy runtime, no model or subprocess."""
import hashlib
import importlib.util
import io as memoryio
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import time
import traceback
import zipfile

ROOT = Path("/home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/cohort_prepare_v1")
OUTPUT = ROOT/"cohort_run_v1"
INDEX = ROOT.parent/"exposure_index_v1"
ORIGINAL = Path("/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/frozen_v1")
CONVERTER = ROOT.parent/"frozen_source_v2/usps_train_inputs.py"
IO_SOURCE = INDEX/"run_index.py"
IO_PIN = dict(bytes=12418,sha256="387a77cae05515f431ffe0cf521a4919040891b3ad065274d54cfe0a8eaaf911")
RAW = dict(bytes=6579383,sha256="3771e9dd6ba685185f89867b6e249233dd74652389f263963b3b741e994b034f")
FETCH = dict(bytes=1061,sha256="796ed17746ae89c646553b7fbac02678c6559a6f8dfb839b95344ecf39034a94")
INDEX_FREEZE = "dd76c524941a3ab3e9ae987211f0e347a99bde0755268dae4923430a5e250ff8"
LAYOUTS = {"x.npy":("<f8",(512,128)),"target.npy":("<f8",(512,64)),
           "labels.npy":("<i8",(512,)),"ids.npy":("<i8",(512,))}
START = time.monotonic()
BOOTSTRAP_IO = dict(opens=0,read_calls=0,returned_bytes=0,cleanup_errors=[])


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def need(ok,label):
    if not ok:
        raise ValueError(label)


def byte_io():
    need(IO_SOURCE.is_absolute() and IO_SOURCE.resolve(strict=True)==IO_SOURCE,"fixed_byte_helper_path")
    before = IO_SOURCE.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==IO_PIN["bytes"],
         "ordinary_byte_helper")
    fd,primary,raw=None,None,None
    try:
        BOOTSTRAP_IO["opens"]+=1
        fd=os.open(IO_SOURCE,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        opened=os.fstat(fd)
        need((opened.st_dev,opened.st_ino,opened.st_size)==(before.st_dev,before.st_ino,before.st_size),
             "same_byte_helper_open")
        BOOTSTRAP_IO["read_calls"]+=1
        raw=os.read(fd,IO_PIN["bytes"]+1)
        BOOTSTRAP_IO["returned_bytes"]+=len(raw)
    except BaseException as error:
        primary=error
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as error:
                BOOTSTRAP_IO["cleanup_errors"].append(dict(type=type(error).__name__,message=str(error)))
                if primary is None:primary=error
    if primary is not None:raise primary
    after = IO_SOURCE.stat()
    need(pin(raw)==IO_PIN and all(getattr(before,k)==getattr(after,k) for k in
         ("st_dev","st_ino","st_size","st_mode","st_nlink","st_mtime_ns","st_ctime_ns")),
         "complete_byte_helper_before_import")
    spec = importlib.util.spec_from_file_location("cohort_byte_io",IO_SOURCE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    exec(compile(raw,str(IO_SOURCE),"exec",dont_inherit=True),module.__dict__)
    module.OUTPUT = OUTPUT
    module.START = START
    return module,raw


def write_bytes(io,name,raw):
    io.checkpoint(True)
    need(name=="COHORT.npz" and type(raw) is bytes and len(raw)<=2<<20
        and io.IO["write_attempts"]<5
        and io.IO["write_bytes"]+len(raw)<=io.OUTPUT_CAP-io.FAILURE_RESERVE,
        "bounded_owned_cohort_NPZ")
    io.IO["write_attempts"] += 1
    fd = primary = None
    try:
        fd=os.open(OUTPUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            need(type(n) is int and n>0,"full_cohort_write_progress")
            io.IO["write_bytes"]+=n
            view=view[n:]
        os.fsync(fd)
        io.IO["write_returns"]+=1
    except BaseException as error:
        primary=error
        raise
    finally:
        error=io.close(fd,"output:"+name)
        if primary is None and error is not None:
            raise error
    need(io.read(OUTPUT/name,pin(raw),len(raw),True)==raw,"whole_cohort_archive_readback")
    return pin(raw)


def archive(cohort,work,close):
    work.update(NPY_attempts=0,NPY_returns=0,payload_bytes=0,NPZ_complete=False,cleanup_errors=[])
    memory,output,primary,raw=memoryio.BytesIO(),None,None,None
    try:
        output=zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_STORED,allowZip64=False)
        for member,(dtype,shape) in LAYOUTS.items():
            work["NPY_attempts"]+=1
            value=cohort[member[:-4]]
            need(value.shape==shape and value.dtype.str==dtype,"same_explicit_cohort_array_layout")
            payload=value.tobytes(order="C")
            need(len(payload)==8*math.prod(shape),"full_cohort_array_extent")
            header=repr(dict(descr=dtype,fortran_order=False,shape=shape)).encode("ascii")
            header+=b" "*((-10-len(header)-1)%64)+b"\n"
            need(len(header)<=256,"finite_NPY_header")
            body=b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+payload
            entry=zipfile.ZipInfo(member,date_time=(1980,1,1,0,0,0))
            entry.create_system=3
            entry.external_attr=(stat.S_IFREG|0o600)<<16
            output.writestr(entry,body)
            work["NPY_returns"]+=1
            work["payload_bytes"]+=len(payload)
        current,output=output,None
        error=close(current,work["cleanup_errors"],"NPZ_write_close")
        if error is not None:raise error
        raw=memory.getvalue()
        need(work["NPY_returns"]==4 and work["payload_bytes"]==794624 and len(raw)<=2<<20,
             "complete_four_array_cohort_archive")
    except BaseException as error:
        primary=error
    finally:
        for obj,label in ((output,"partial_NPZ_close"),(memory,"memory_close")):
            error=close(obj,work["cleanup_errors"],label)
            if primary is None and error is not None:primary=error
    if primary is not None:raise primary
    work["NPZ_complete"]=True
    return raw


def run():
    io, made, source_raw, outputs, data_raw = None, False, {}, {}, {}
    reader, modules, config_raw, freeze_raw = None, {}, None, None
    first, final_error = None, None
    result=dict(schema="ndu.usps-train.cohort-preparation-result.v1",complete=False,first_error=None,errors=[],
        source_before_equal=False,source_after_equal=False,raw_archive=RAW,exposure_index=None,
        conversion_work={},dedup_work={},archive_work={},model_calls=0,AD_calls=0,new_noise_draws=0,
        first512_only=True,full_source_rows=7291,evaluated_source_rows=512,
        real_holdout_qualified=False,full_H_exit0_and_final_stdout_required=True)
    try:
        need(len(sys.argv)==4,"exact_freeze_digest_config_path_digest")
        freeze_sha,config_path,config_sha=sys.argv[1:]
        need(all(len(v)==64 and all(c in "0123456789abcdef" for c in v)
                 for v in (freeze_sha,config_sha)),"canonical_argument_digests")
        io,initial=byte_io()
        OUTPUT.mkdir(mode=0o700,exist_ok=False); made=True
        frozen=io.read(ROOT/"SOURCE_FREEZE.json",cap=1<<16); freeze_raw=frozen
        need(pin(frozen)["sha256"]==freeze_sha,"entire_source_freeze")
        freeze=json.loads(frozen)
        expected={str(ROOT/n) for n in ("run_cohort.py","COHORT_PROTOCOL_ZH.md","INPUTS.template.json")}
        expected|={str(IO_SOURCE),str(CONVERTER)}
        expected|={str(ORIGINAL/"execution"/n) for n in
            ("bootstrap.py","recovered_runtime.py","runtime_extra.py","RUNTIME.json","EPOCH_BINDINGS.json")}
        expected|={str(ORIGINAL/"source"/n) for n in ("exact_cost.py","bounded_npz.py","baseline_io.py")}
        need(freeze["schema"]=="ndu.usps-train.cohort-source-freeze.v1"
            and freeze["source_root"]==str(ROOT) and set(freeze["files"])==expected,
            "exact_complete_conversion_source_set")
        for path,p in sorted(freeze["files"].items()):
            source_raw[path]=io.read(Path(path),p,p["bytes"])
        need(source_raw[str(IO_SOURCE)]==initial and source_raw[str(Path(__file__))]==
             io.read(Path(__file__),freeze["files"][str(Path(__file__))],1<<16),"running_entry_identity")
        config_raw=io.read(Path(config_path),cap=1<<16)
        need(pin(config_raw)["sha256"]==config_sha,"actual_input_configuration")
        config=json.loads(config_raw)
        need(config["schema"]=="ndu.usps-train.cohort-inputs.v1","fixed_actual_sources")
        for name in ("bootstrap","recovered_runtime","runtime_extra"):
            path=ORIGINAL/"execution"/(name+".py")
            modules[name]=io.load_module(name,path,source_raw[str(path)])
        runtime,extra=modules["recovered_runtime"],modules["runtime_extra"]
        runtime.actual_H(config["acquisition_H"]); runtime.actual_H(config["exposure_H"])
        need(sys.path==runtime.BOOT_PATHS and "numpy" not in sys.modules and "torch" not in sys.modules,
             "isolated_first_NumPy_import")
        profile=json.loads(source_raw[str(ORIGINAL/"execution/RUNTIME.json")])
        before={}
        result["runtime_before"]=before
        before["runtime"]=runtime.runtime_check(profile)
        before["extra"],before["extra_IO"]=extra.collect_profile()
        for key,expected_pin in (("raw_archive",RAW),("raw_result",FETCH)):
            p=config[key]
            need({k:p[k] for k in ("bytes","sha256")}==expected_pin,"original_actual_raw_identity")
            data_raw[key]=io.read(Path(p["path"]),expected_pin,expected_pin["bytes"])
        fetched=json.loads(data_raw["raw_result"])
        need(fetched["passed"] is True and fetched["first_error"] is None and fetched["cleanup_errors"]==[]
            and fetched["http_attempts"]==1 and fetched["raw_EOF"] is fetched["raw_readback_complete"] is True
            and fetched["raw_bytes_written"]==fetched["response_bytes_returned"]==RAW["bytes"]
            and fetched["raw_sha256"]==RAW["sha256"] and fetched["rows_decoded"]==0
            and fetched["model_calls"]==fetched["AD_calls"]==0,"same_original_single_GET_not_prefix")
        for key in ("exposure_index","exposure_result","exposure_manifest"):
            p=config[key];data_raw[key]=io.read(Path(p["path"]),{k:p[k] for k in ("bytes","sha256")},p["bytes"])
        index,actual,mf=(json.loads(data_raw[k]) for k in
                         ("exposure_index","exposure_result","exposure_manifest"))
        need(actual["complete"] is True and actual["first_error"] is None and actual["errors"]==[]
            and actual["source_before_equal"] is actual["source_after_equal"] is True
            and actual["source_freeze_identity"]["sha256"]==INDEX_FREEZE
            and actual["output_files"]["KNOWN_EXPOSURE_INDEX.json"]==pin(data_raw["exposure_index"])
            and mf["schema"]=="ndu.known-exposure-index.output-manifest.v1"
            and mf["files"]["KNOWN_EXPOSURE_INDEX.json"]==pin(data_raw["exposure_index"])
            and mf["files"]["RESULT.json"]==pin(data_raw["exposure_result"]),
            "actual_complete_index_and_original_manifest")
        result["exposure_index"]=pin(data_raw["exposure_index"])
        result["source_before_equal"]=True
        sys.path.append(str(runtime.SITE))
        import numpy as np
        need(np.__version__=="2.3.5" and Path(np.__file__).resolve(strict=True)==runtime.SITE/"numpy/__init__.py",
             "fixed_original_NumPy")
        converter=io.load_module("usps_train_inputs",CONVERTER,source_raw[str(CONVERTER)])
        data,rule=converter.load_train_inputs(data_raw["raw_archive"],RAW["sha256"],
                                              io.checkpoint,result["conversion_work"])
        cohort,receipt=converter.fixed_first_512(data,index,result["dedup_work"],io.checkpoint)
        need(result["conversion_work"]["rows_parsed"]==7291
            and result["conversion_work"]["fraction_pixels"]==1866496
            and result["conversion_work"]["f64_target_values"]==466624
            and result["dedup_work"]["rows_checked"]==512 and result["dedup_work"]["comparisons"]==3072,
            "all_actual_conversion_and_duplicate_work")
        for name in ("exact_cost","bounded_npz","baseline_io"):
            path=ORIGINAL/"source"/(name+".py")
            modules[name]=io.load_module(name,path,source_raw[str(path)])
        raw=archive(cohort,result["archive_work"],modules["baseline_io"].close_preserving)
        reader=modules["baseline_io"].Reads(io.checkpoint,dict(NPZ_open_attempts=1,NPZ_open_returned=1,
            NPY_member_read_attempts=4,NPY_member_read_returned=4,NPY_uncompressed_bytes_read=2<<20))
        values,members=reader.selected(raw,set(LAYOUTS),LAYOUTS,io.checkpoint)
        need(all(values[n]==cohort[n[:-4]].tobytes(order="C") for n in LAYOUTS),"independent_NPY_payload_readback")
        reader.require_closed()
        result["conversion_rule"],result["cohort_members"]=rule,members
        for path,p in sorted(freeze["files"].items()):
            need(io.read(Path(path),p,p["bytes"])==source_raw[path],"all_source_bytes_unchanged")
        for key,old in data_raw.items():
            p=config[key]
            need(io.read(Path(p["path"]),pin(old),len(old))==old,"all_original_data_unchanged")
        need(io.read(ROOT/"SOURCE_FREEZE.json",pin(freeze_raw),len(freeze_raw))==freeze_raw
            and io.read(Path(config_path),pin(config_raw),len(config_raw))==config_raw,"freeze_and_configuration_unchanged")
        after={}
        result["runtime_after"]=after
        after["runtime"]=runtime.runtime_check(profile)
        after["extra"],after["extra_IO"]=extra.collect_profile()
        need(before==after and sys.path==runtime.BOOT_PATHS+[str(runtime.SITE)]
            and "torch" not in sys.modules,"same_physical_epoch_and_no_model_import")
        result["source_after_equal"]=True
        outputs["COHORT.npz"]=write_bytes(io,"COHORT.npz",raw)
        outputs["COHORT_RECEIPT.json"]=io.write("COHORT_RECEIPT.json",receipt)
        result.update(complete=True,source_freeze_identity=pin(freeze_raw),input_configuration=pin(config_raw))
    except BaseException as error:
        first=error
        result["first_error"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    result.update(outputs=dict(outputs),initial_helper_IO=BOOTSTRAP_IO,bootstrap_IO=None if io is None else io.IO,
        NPZ_readback_IO=None if reader is None else reader.report(),elapsed_before_result_seconds=time.monotonic()-START)
    try:
        need(made and io is not None,"no_owned_output; failure_retained_in_full_stdout")
        if first is None:io.checkpoint(True)
        outputs["RESULT.json"]=io.write("RESULT.json",result)
        outputs["OUTPUT_MANIFEST.json"]=io.write("OUTPUT_MANIFEST.json",
            dict(schema="ndu.usps-train.cohort-output-manifest.v1",files=dict(outputs)))
        files=sorted(OUTPUT.iterdir())
        need({p.name for p in files}==set(outputs) and len(files)<=4
            and sum(p.stat().st_size for p in files)==sum(p["bytes"] for p in outputs.values())
            and io.IO["write_bytes"]==sum(p["bytes"] for p in outputs.values())
            and not io.IO["cleanup_errors"],"entire_final_inventory_and_all_output_cost")
        io.checkpoint(True)
    except BaseException as error:
        final_error=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        result["errors"].append(final_error)
        if first is None:
            first=error;result["first_error"]=final_error
        if made and io is not None:
            try:io.write("FINAL_FAILURE.json",dict(complete=False,first_error=result["first_error"],
                errors=result["errors"],outputs=outputs,bootstrap_IO=io.IO),emergency=True)
            except BaseException as saved:
                result["errors"].append(dict(stage="save_failure",type=type(saved).__name__,message=str(saved)))
    print(json.dumps(dict(complete=first is None and result["complete"],first_error=result["first_error"],
        final_error=final_error,outputs=outputs,elapsed_seconds=time.monotonic()-START,
        initial_helper_IO=BOOTSTRAP_IO,bootstrap_IO=None if io is None else io.IO),sort_keys=True,separators=(",",":")),flush=True)
    if first is None:io.checkpoint(True)
    return 0 if first is None and result["complete"] else 1


if __name__=="__main__":
    raise SystemExit(run())
