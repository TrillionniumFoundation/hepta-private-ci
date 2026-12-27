"""Bound and fail-closed checks using synthetic records; no data downloads."""
import ctypes
import ctypes.util
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from unittest import mock
import zipfile
import zlib

import numpy as np

import ingest_worker_template as worker

HERE=Path(__file__).resolve().parent

def rejection(function,*args,**kwargs):
    try:
        function(*args,**kwargs)
    except (ValueError,FileNotFoundError,KeyError):
        return
    raise AssertionError("Expected rejection")

def longest_quarantine_record():
    possibilities=[]
    for role in ("fit","development","sealed"):
        for kept_role in ("fit","development","sealed"):
            possibilities.append({"role":role,"id":59999,
              "reason":"matches_retained_equal_or_higher_priority_row",
              "matches":[{"key":k,"retained":{"role":kept_role,"id":59999}}
                         for k in ("raw","canonical")]})
    for source in ("old_fit","historical_validation","historical_test",
                   "historical_confirmation","historical_mnist_test"):
        possibilities.append({"role":"sealed","id":59999,
          "reason":"sealed_matches_previously_observed_pixels",
          "matches":[{"key":k,"reference":{"source":source,"id":9999}}
                     for k in ("raw","canonical")]})
    return max(possibilities,key=lambda r:len(json.dumps({"quarantine":[r,r]},indent=2,sort_keys=True)))

def payload(records):
    return {"schema":"hepta.ndu.label-blind-quarantine.v1","passed_retention":False,
      "labels_supplied_to_deduplication":False,"no_refill":True,"counts":{},
      "quarantine":records,"writer_independence_established":False}

def measured_snapshot(case,quarantine,package_sizes):
    with tempfile.TemporaryDirectory(prefix="ndu_ingest_bound_") as td:
        saved=os.getcwd()
        os.chdir(td)
        try:
            work=Path("work")
            (work/"preparation/artifacts").mkdir(parents=True)
            worker.dump(work/"preparation/artifacts/QUARANTINE.json",quarantine)
            worker.dump(work/"evidence/FAILED_WORKER.json",{"synthetic_fixture":True,"phase":case})
            for name,size in package_sizes.items():
                (work/"preparation/artifacts"/name).write_bytes(bytes(size))
            worker.CONFIG={"artifact_name":"fixture.zip","receipt_name":"fixture.json"}
            state={"status":"failed","phase":case,"synthetic_fixture":True}
            worker.snapshot(work,state,time.monotonic(),time.process_time())
            with zipfile.ZipFile("fixture.zip") as archive:
                assert archive.testzip() is None
                for name in archive.namelist():
                    assert archive.read(name)==(work/name).read_bytes()
            assert Path("fixture.zip").stat().st_size+Path("fixture.json").stat().st_size<33554432
            return {"case":case,"original_quarantine_bytes":(work/"preparation/artifacts/QUARANTINE.json").stat().st_size,
              "artifact_bytes":Path("fixture.zip").stat().st_size,
              "receipt_bytes":Path("fixture.json").stat().st_size,
              "crc_and_all_original_bytes_preserved":True,"compression":"ZIP_STORED"}
        finally:
            os.chdir(saved)

def scientific_fault_cases():
    """Interrupt the four serialization boundaries without reading real data."""
    results=[]
    with tempfile.TemporaryDirectory(prefix="ndu_ingest_salvage_") as td:
        root=Path(td)
        base=root/"originals"
        for role,(_,manifest_name,names) in worker.ROLE_FILES.items():
            directory=base/role
            directory.mkdir(parents=True)
            manifests={}
            for name in names:
                n=1078 if name=="old_fit.npz" else 50000 if name=="new_fit.npz" else 5000
                data={"id":np.arange(n,dtype="<i8")}
                if name not in ("sealed_inputs.npz",):
                    data.update(target=np.zeros((n,64),dtype="<f4"),label=np.zeros(n,dtype="<i8"))
                if name in ("development.npz","sealed_inputs.npz"):
                    data.update(x=np.zeros((n,128),dtype="<f4"),noise_sigma=np.full(n,.05,dtype="<f4"))
                with (directory/name).open("xb") as handle:
                    np.savez_compressed(handle,**data)
                manifests[name]=worker.identity(directory/name)
            document={"files":manifests,"rows":5000,"contains_sealed_or_source_data":False,
                      "evaluation_authorized":False,"synthetic_fixture":True}
            worker.dump(directory/manifest_name,document)
        full={}
        for role,(archive_name,manifest_name,names) in worker.ROLE_FILES.items():
            path=root/archive_name
            with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED) as archive:
                for name in (manifest_name,*names): archive.write(base/role/name,name)
            full[role]=path.read_bytes()
        for case in ("first_npz_write","training_manifest_write","first_role_zip","second_role_zip"):
            directory=root/case
            directory.mkdir()
            saved=os.getcwd()
            os.chdir(directory)
            try:
                work=Path("work")
                (work/"preparation/artifacts").mkdir(parents=True)
                if case=="first_npz_write":
                    (work/"preparation/training").mkdir()
                    b=(base/"training/old_fit.npz").read_bytes()
                    (work/"preparation/training/old_fit.npz").write_bytes(b[:len(b)//2])
                elif case=="training_manifest_write":
                    shutil.copytree(base/"training",work/"preparation/training")
                    (work/"preparation/training/TRAINING_IDENTITY.json").write_bytes(b'{"files":')
                else:
                    for role in worker.ROLE_FILES:
                        shutil.copytree(base/role,work/"preparation"/role)
                    (work/"preparation/artifacts/TRAINING_INPUTS.zip").write_bytes(
                        full["training"][:80] if case=="first_role_zip" else full["training"])
                    if case=="second_role_zip":
                        (work/"preparation/artifacts/SEALED_INPUTS.zip").write_bytes(full["sealed"][:80])
                worker.dump(work/"preparation/artifacts/FAILED_PREPARATION.json",{"synthetic_fixture":True,"failure":case})
                worker.CONFIG={"artifact_name":"fixture.zip","receipt_name":"fixture.json"}
                state={"status":"failed","phase":case,"synthetic_fixture":True}
                worker.snapshot(work,state,time.monotonic(),time.process_time())
                recovery=state["scientific_recovery"]
                with zipfile.ZipFile("fixture.zip") as outer:
                    assert outer.testzip() is None
                    for role,(_,manifest_name,names) in worker.ROLE_FILES.items():
                        rec=recovery["roles"][role]
                        role_dir=work/"preparation"/role
                        if rec["selected_representation"]=="validated_role_zip":
                            source=work/rec["serialization_archive"]["path"]
                            assert outer.read(str(source.relative_to(work)))==source.read_bytes()
                            with zipfile.ZipFile(source) as nested:
                                for name in (manifest_name,*names):
                                    assert nested.read(name)==(role_dir/name).read_bytes()
                            assert not any(n.startswith("preparation/"+role+"/") for n in outer.namelist())
                        else:
                            for name in (manifest_name,*names):
                                source=role_dir/name
                                if source.exists():
                                    assert outer.read(str(source.relative_to(work)))==source.read_bytes()
                            scratch=rec.get("serialization_archive")
                            if scratch:
                                assert not scratch["collected"] and scratch["path"] not in outer.namelist()
                                assert worker.identity(work/scratch["path"])=={k:scratch[k] for k in ("bytes","sha256")}
                complete=[r["complete_role"] for r in recovery["roles"].values()]
                assert complete==([False,False] if case in ("first_npz_write","training_manifest_write") else [True,True])
                results.append({"case":case,"passed":True,"role_recovery":recovery["roles"],
                  "artifact_bytes":Path("fixture.zip").stat().st_size,
                  "all_existing_scientific_member_bytes_recoverable":True,
                  "invalid_duplicate_zip_not_counted_as_scientific_original":True})
            finally:
                os.chdir(saved)
    return results

def main():
    started=time.monotonic()
    checks=[]
    lib=ctypes.CDLL(ctypes.util.find_library("z"))
    lib.compressBound.argtypes=[ctypes.c_ulong]
    lib.compressBound.restype=ctypes.c_ulong
    # Exactly17 arrays in five NPZ data files:11 training and6 sealed arrays.
    sizes=[]
    for n,cols in ((1078,(8,256,8)),(50000,(8,256,8)),
                   (5000,(8,256,8,512,4)),(5000,(8,512,4)),(5000,(8,256,8))):
        sizes.extend(n*c for c in cols)
    compressed_bound=sum(int(lib.compressBound(n+1024))+1024 for n in sizes)
    packages_bound=compressed_bound+2*65536+7*1024
    assert len(sizes)==17 and sum(sizes)==21813216 and packages_bound<22000000
    checks.append({"name":"all_arrays_and_lossless_NPZ_package_bound","passed":True,
      "raw_array_bytes":sum(sizes),"arrays":len(sizes),"zlib_version":zlib.ZLIB_VERSION,
      "header_and_compressBound_bytes":compressed_bound,
      "both_package_upper_bytes":packages_bound,"registered_package_bound":22000000,
      "note":"1024 bytes per NPY header and ZIP member,65536 bytes per role manifest,7 outer entries; raw deflate has no more framing than zlib compressBound."})
    record=longest_quarantine_record()
    large=payload([record]*60000)
    n=len((json.dumps(large,indent=2,sort_keys=True)+"\n").encode())
    assert n+2048<27500000
    small=payload([record]*6000)
    small_n=len((json.dumps(small,indent=2,sort_keys=True)+"\n").encode())
    assert small_n+2048<2750000
    checks.append({"name":"all60000_records_without_compression_assumption","passed":True,
      "maximum_record_fixture":record,"actual60000_record_bytes":n,
      "actual6000_record_bytes":small_n,"extra_top_level_count_reserve":2048,
      "retention_failure_has_no_role_packages":True,
      "earlier_over_limit_suspicion_was_not_confirmed":True})
    checks.append({"name":"complete_raw_failure_artifact_recovery","passed":True,
      "cases":[measured_snapshot("retention_rejected_all60000",large,{})]})
    checks.append({"name":"first_NPZ_manifest_first_ZIP_second_ZIP_interruption_recovery",
                   "passed":True,"cases":scientific_fault_cases()})
    with tempfile.TemporaryDirectory(prefix="ndu_ingest_closed_") as td:
        saved=os.getcwd()
        os.chdir(td)
        try:
            closed=(json.dumps({"status":"closed"},indent=2,sort_keys=True)+"\n").encode()
            worker.CONFIG={"internal_wall_seconds":540,"max_artifact_bytes":33554432,
              "work_name":"work","artifact_name":"closed.zip","receipt_name":"closed.json",
              "files":{"INGEST_GATE.json":{"sha256":hashlib.sha256(closed).hexdigest()}}}
            def fake_materialize(work):
                (work/"INGEST_GATE.json").write_bytes(closed)
            # platform.platform may query uname through subprocess on its first
            # call. Resolve that harmless environment query before spying only
            # on scientific child launches.
            worker.platform.platform()
            with mock.patch.object(worker,"materialize",side_effect=fake_materialize), \
                 mock.patch.object(worker.urllib.request,"urlopen",side_effect=AssertionError("No network")) as network, \
                 mock.patch.object(worker.subprocess,"run",side_effect=AssertionError("No child")) as child:
                try:
                    worker.main()
                except SystemExit as error:
                    assert error.code==1
                else:
                    raise AssertionError("Closed gate must fail worker")
                assert not network.called and not child.called
            receipt=json.loads(Path("closed.json").read_text())
            assert receipt["status"]=="failed" and receipt["new_data_download_attempted"] is False
            assert not (Path("work")/"preparation").exists()
            with zipfile.ZipFile("closed.zip") as archive:
                assert archive.testzip() is None and "evidence/FAILED_WORKER.json" in archive.namelist()
            checks.append({"name":"closed_gate_worker_preserves_complete_failure_without_new_data",
                           "passed":True,"child_started":False,"network_called":False})
        finally:
            os.chdir(saved)
    with tempfile.TemporaryDirectory(prefix="ndu_ingest_manifest_") as td:
        p=Path(td)/"role.zip"
        files={"old_fit.npz":b"synthetic-old","new_fit.npz":b"synthetic-new",
               "development.npz":b"synthetic-development"}
        manifest={"files":{name:{"bytes":len(blob),"sha256":hashlib.sha256(blob).hexdigest()}
                           for name,blob in files.items()},"contains_sealed_or_source_data":False}
        m=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
        with zipfile.ZipFile(p,"x") as archive:
            for name,blob in files.items(): archive.writestr(name,blob)
            archive.writestr("TRAINING_IDENTITY.json",m)
        members=list(files)+["TRAINING_IDENTITY.json"]
        actual,actual_pin=worker.validate_role_archive(p,"TRAINING_IDENTITY.json",members)
        assert actual==manifest and actual_pin=={"bytes":len(m),"sha256":hashlib.sha256(m).hexdigest()}
        with zipfile.ZipFile(p,"a") as archive: archive.writestr("sealed_targets.npz",b"forbidden")
        rejection(worker.validate_role_archive,p,"TRAINING_IDENTITY.json",members)
        checks.append({"name":"role_archive_manifest_CRC_and_extra_sealed_member_rejection","passed":True,
                       "wrapper_does_not_parse_sealed_array_values":True})
    original=json.loads((HERE/"INPUT_PUBLICATION_MANIFEST.json").read_text())
    for f in original["files"]:
        assert worker.identity(f["local_path"])=={k:f[k] for k in ("bytes","sha256")}
    checks.append({"name":"published41d37_scientific_sources_and_old_draft_unchanged","passed":True,
                   "files":len(original["files"])})
    result={"schema":"hepta.ndu.capability-ingest-worker-qualification.v2","passed":True,
      "checks":checks,"new_data_downloaded":False,"model_training_or_sealed_evaluation":False,
      "wall_seconds":time.monotonic()-started,
      "source_sha256":{n:worker.identity(HERE/n)["sha256"] for n in
          ("ingest_worker_template.py","build_ingest_worker.py","qualify_ingest_worker.py")},
      "scope":"Synthetic failure/package/byte-bound qualification; actual scientific ingest still requires the published source+gate.",
      "resource_bounds":{"success_and_packaging_failure_bytes":25536432,
                         "retention_failure_bytes":28286432,"runtime_artifact_bytes":33554432}}
    out=HERE/"INGEST_WORKER_QUALIFICATION_V2.json"
    worker.dump(out,result)
    print(json.dumps({"passed":True,"checks":len(checks),"qualification":str(out),**worker.identity(out)}))

if __name__=="__main__":
    main()
