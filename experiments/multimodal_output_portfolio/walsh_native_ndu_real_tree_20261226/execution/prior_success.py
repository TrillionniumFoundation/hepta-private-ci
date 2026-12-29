"""Pin two successful saved prerequisites; copy one already qualified binary.

This is a bounded read/copy admission, not a recompilation, model evaluation,
qualification replay, or independent authentication of the normal-h service.
The root publication supplies the separate actual-normal-success authorization.
"""
import json
import os
from pathlib import Path
from integration_io import read_bound,write,save,record

HERE=Path(__file__).resolve().parent
C0_SOURCE="59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551"
C0_COMMIT="6499e7e47052e0f1b1ea3f1eebc6dce7395df592"
NATIVE_COMMIT="b066437990dae3b4950ac2711bcf3f7ac8f54d08"
WALSH_SOURCE="4ef3235b9b95ae93c5abbfec2f2749bb9bd7782cae548cb288a453731b765277"
OPERATOR={"bytes":12659,"sha256":"0c2db1803358eb2a5d98611db51cb46fc1a27896466dd3550bb80a98c427d069"}
BINARY={"bytes":593656,"sha256":"45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972"}

def admit_and_copy(output,source,source_rows,new_source_sha):
    raw=(HERE/"PRIOR_SUCCESS_BINDING.json").read_bytes()
    frozen=json.loads(raw)
    if (frozen["schema"]!="ndu.walsh-tree.prior-success.v1"
        or frozen["native_compiled_source_manifest"]!=C0_SOURCE
        or frozen["native_base_commit"]!=NATIVE_COMMIT
        or frozen["native_c0_successful_commit"]!=C0_COMMIT
        or frozen["new_compile_runs"]!=0
        or frozen["prior_failed_outer_changed"] is not False
        or len(frozen["files"])!=6):
        raise ValueError("Fixed successful-prerequisite profile required")
    write(output/"PRIOR_SUCCESS_BINDING.original.json",raw)
    originals={}
    for index,(name,wanted) in enumerate(sorted(frozen["files"].items())):
        save(output/"prior_success"/("%02d_REQUEST.json"%index),
             {"operation":"bounded_original_metadata_read","path":name,"wanted":wanted})
        data=read_bound(Path(name),wanted,cap=1<<20)
        saved=write(output/"prior_success"/("%02d_original.json"%index),data)
        save(output/"prior_success"/("%02d_RETURN_BEFORE_PARSE.json"%index),
             {"operation":"bounded_original_metadata_read","path":name,
              "actual":saved,"raw_file":"%02d_original.json"%index})
        originals[name]=json.loads(data)
    croot=frozen["c0_root"];wroot=frozen["walsh_root"]
    receipt=originals[croot+"/first_qualification_q1.RECEIPT.json"]
    build=originals[croot+"/first_qualification_q1/BUILD_BINDING.json"]
    prior_manifest=originals[croot+"/first_qualification_q1/FILE_MANIFEST.json"]["files"]
    if (receipt["status"]!="PASSED" or receipt["error"] is not None
        or receipt["finalization_errors"]!=[] or receipt["commit"]!=C0_COMMIT
        or receipt["source_manifest_sha256"]!=C0_SOURCE
        or receipt["returns"]["SCIENCE"]["actual_exit_code"]!=0
        or receipt["returns"]["SCIENCE"]["timed_out"] is not False
        or receipt["returns"]["SCIENCE"]["error"] is not None
        or receipt["archive"]["all_member_sha_and_CRC_readback"] is not True):
        raise ValueError("Saved actual successful C0 execution required")
    if (build["profile"]!="ndu.native-c0.numeric.v1"
        or build["base_native_commit"]!=NATIVE_COMMIT
        or build["build_source_manifest_sha256"]!=C0_SOURCE
        or build["binary_path"]!=frozen["native_binary"]["path"]
        or build["binary_sha256"]!=BINARY["sha256"]
        or {k:frozen["native_binary"][k] for k in ("bytes","sha256")}!=BINARY
        or prior_manifest["ndu-finite-law-numeric"]!=BINARY):
        raise ValueError("Same previously executed single-link native binary")
    inherited={k:v for k,v in source_rows.items() if k.startswith("vendor_c0/")}
    if len(inherited)!=65 or any(prior_manifest.get("source/"+k)!=v for k,v in inherited.items()):
        raise ValueError("All65 inherited C0 source members must remain byte-identical")
    for name in ("integration_io.py","integration_environment.py","integration_inputs.py","integration_math.py"):
        if source_rows["research/"+name]!=prior_manifest["source/validation/"+name]:
            raise ValueError("Original helper differs: "+name)
    input_binding=json.loads((source/"bindings/INPUT_BINDING.json").read_bytes())
    for key,member in (("compact_binding","N2_INPUT_BINDING.json"),("compact_words","N2_INPUT_WORDS.npz")):
        row=input_binding["inputs"][key]
        if (row["path"]!=croot+"/first_qualification_q1/science/"+member
            or {k:row[k] for k in ("bytes","sha256")}!=prior_manifest["science/"+member]):
            raise ValueError("Compact input identity must come from successful C0 manifest")
    wr=originals[wroot+"/first_qualification_q1.RECEIPT.json"]
    wp=originals[wroot+"/first_qualification_q1/science/PROCESS.json"]
    result=originals[wroot+"/first_qualification_q1/science/numerical/RESULT.json"]
    if (wr["passed"] is not True or wr["error"] is not None or wr["finalization_errors"]!=[]
        or wr["actual_child"]["returncode"]!=0 or wr["actual_child"]["timed_out"] is not False
        or wr["actual_child"]["transport_or_stream_error"] is not None
        or wr["archive"]["all_member_SHA_and_CRC_readback"] is not True
        or wp["status"]!="PASSED" or wp["error"] is not None or wp["finalization_errors"]!=[]
        or wp["returned_original_result_passed"] is not True
        or result["status"]!="PASSED" or result["source_manifest_sha256"]!=WALSH_SOURCE
        or result["augmentation_parameters"]!=792 or result["words"]["arrays"]!=1178):
        raise ValueError("Saved actual Walsh operator qualification required")
    word=input_binding["inputs"]["walsh_words"]
    if (word["path"]!=wroot+"/first_qualification_q1/science/numerical/"+result["words"]["file"]
        or {k:word[k] for k in ("bytes","sha256")}!={k:result["words"][k] for k in ("bytes","sha256")}
        or source_rows["research/initial_walsh_field.py"]!=OPERATOR):
        raise ValueError("Original first-forward Walsh words and operator required")
    admission={"schema":"ndu.walsh-tree.prior-admission.v1","passed":True,
        "new_source_manifest_sha256":new_source_sha,"native_compiled_source_manifest":C0_SOURCE,
        "inherited_C0_members_checked":65,"original_helper_members_checked":4,
        "walsh_operator_byte_identical":True,"original_metadata_files":frozen["files"],
        "native_original_build":build,"prior_internal_statuses_checked":True,
        "normal_service_success_is_separately_authorized_by_root":True,
        "new_compile_runs":0,"prior_failures_unchanged":True,"old_numeric_tests_replayed":0}
    save(output/"PRIOR_SUCCESS_ADMISSION.json",admission)
    target=output/"ndu-finite-law-numeric"
    save(output/"NATIVE_BINARY_COPY_REQUEST.json",
         {"source":build["binary_path"],"expected":BINARY,"destination":str(target),
          "source_and_destination_require_nlink":1,"compile":False})
    data=read_bound(Path(build["binary_path"]),BINARY,cap=1<<20)
    original=write(output/"NATIVE_BINARY_READ.original.bin",data)
    save(output/"NATIVE_BINARY_READ_RETURN_BEFORE_ASSERT.json",{"actual":original,"expected":BINARY})
    if original!=BINARY:raise ValueError("Bound binary read differs")
    copied=write(target,data)
    os.chmod(target,0o700)
    actual=record(target.resolve(),cap=1<<20)
    save(output/"NATIVE_BINARY_COPY_RETURN_BEFORE_ASSERT.json",
         {"actual":actual,"write_return":copied,"expected":BINARY,"path":str(target),"nlink":target.stat().st_nlink})
    if copied!=BINARY or actual!=BINARY or target.stat().st_nlink!=1:
        raise ValueError("Complete create-only executable copy required")
    new_binding=dict(build,binary_path=str(target))
    save(output/"BUILD_BINDING.json",new_binding)
    return new_binding,admission
