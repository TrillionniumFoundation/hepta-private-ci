"""Copy the single-link already-successful numeric worker. Never compile."""
import json
import os
from pathlib import Path
from integration_io import save,write,read_bound,record
HERE=Path(__file__).resolve().parent
C0_COMMIT="6499e7e47052e0f1b1ea3f1eebc6dce7395df592"
NATIVE_COMMIT="b066437990dae3b4950ac2711bcf3f7ac8f54d08"
C0_SOURCE="59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551"
BINARY={"bytes":593656,"sha256":"45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972"}

def admit_and_copy(output):
    raw=(HERE/"NATIVE_BINDING.json").read_bytes();frozen=json.loads(raw)
    if (frozen["schema"]!="ndu.retained-reference.native-binding.v1"
        or frozen["base_native_commit"]!=NATIVE_COMMIT
        or frozen["compiled_source_manifest_sha256"]!=C0_SOURCE
        or frozen["successful_C0_commit"]!=C0_COMMIT or frozen["new_compile_runs"]!=0
        or len(frozen["metadata"])!=3):
        raise ValueError("Frozen already-successful native build")
    write(output/"NATIVE_BINDING.original.json",raw)
    originals={}
    for index,(name,wanted) in enumerate(sorted(frozen["metadata"].items())):
        save(output/"native_originals"/("%02d_REQUEST.json"%index),
             {"path":name,"expected":wanted,"operation":"bounded_read"})
        data=read_bound(Path(name),wanted,cap=1<<20)
        saved=write(output/"native_originals"/("%02d_original.json"%index),data)
        save(output/"native_originals"/("%02d_RETURN_BEFORE_PARSE.json"%index),
             {"path":name,"actual":saved})
        originals[Path(name).name]=json.loads(data)
    receipt=originals["first_qualification_q1.RECEIPT.json"]
    build=originals["BUILD_BINDING.json"];mf=originals["FILE_MANIFEST.json"]["files"]
    if (receipt["status"]!="PASSED" or receipt["error"] is not None or receipt["finalization_errors"]
        or receipt["commit"]!=C0_COMMIT or receipt["source_manifest_sha256"]!=C0_SOURCE
        or receipt["returns"]["SCIENCE"]["actual_exit_code"]!=0
        or receipt["returns"]["SCIENCE"]["timed_out"] or receipt["returns"]["SCIENCE"]["error"] is not None
        or not receipt["archive"]["all_member_sha_and_CRC_readback"]):
        raise ValueError("Original successful C0 worker execution")
    if (build["profile"]!="ndu.native-c0.numeric.v1" or build["base_native_commit"]!=NATIVE_COMMIT
        or build["build_source_manifest_sha256"]!=C0_SOURCE
        or build["binary_path"]!=frozen["native_binary"]["path"]
        or build["binary_sha256"]!=BINARY["sha256"]
        or {k:frozen["native_binary"][k] for k in BINARY}!=BINARY
        or mf["ndu-finite-law-numeric"]!=BINARY):
        raise ValueError("Original sole bound executable")
    target=output/"ndu-finite-law-numeric"
    save(output/"NATIVE_COPY_REQUEST.json",{"source":build["binary_path"],
        "expected":BINARY,"target":str(target),"compile":False,"required_nlink":1})
    data=read_bound(Path(build["binary_path"]),BINARY,cap=1<<20)
    copied=write(target,data);os.chmod(target,0o700)
    observed=record(target.resolve(),cap=1<<20)
    save(output/"NATIVE_COPY_RETURN_BEFORE_ASSERT.json",
        {"actual":observed,"write_return":copied,"nlink":target.stat().st_nlink})
    if copied!=BINARY or observed!=BINARY or target.stat().st_nlink!=1:
        raise ValueError("Create-only executable copy identity")
    binding=dict(build,binary_path=str(target))
    save(output/"BUILD_BINDING.json",binding)
    return binding,{"passed":True,"original_receipt":frozen["metadata"],
        "native_binary":frozen["native_binary"],"new_compile_runs":0,
        "source_scope":"The reused binary's declared base and full build identity are fixed; new Python reader has a separate manifest",
        "root_supplies_separate_original_normal_success_verification":True}
