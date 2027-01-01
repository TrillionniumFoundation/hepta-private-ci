#!/usr/bin/env python3
"""Prepare exact APK inputs from actual JNI and runtime artifacts; no build/install/qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import tempfile
import subprocess

ARTIFACT_SOURCE=(10682,"d9ad8188b55deaf63e006dedbc2b5bdc25697ee754cc6f2bd6e86a0b441aa5c8")
CONFIG_SOURCE=(3685,"210666774fd23cd56dabd0844b1749a2bfd6e41d45059c5f0b05679ea6d158b5")
JNI_NAME="libhepta_leased316_htp.so"
PREFIX="Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_"
METHODS=("nativeAllocate","nativeOpen","nativeBeginEvent","nativeDense","nativeRetire","nativeClose")
STEM="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
HEAD="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def regular(path,maximum,expected=None):
    fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
    with os.fdopen(fd,"rb") as stream:
        a=os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and 0<a.st_size<=maximum,"ordinary bounded input required")
        raw=stream.read(maximum+1)
        b=os.fstat(stream.fileno())
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
             and len(raw)==a.st_size,"input changed while reading")
    if expected is not None:
        need((len(raw),sha(raw))==expected,"exact pin differs: "+str(path))
    return raw

def emit(root,name,raw,outputs):
    target=root/name
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(target.read_bytes()==raw,"output readback differs")
    outputs[name]={"bytes":len(raw),"sha256":sha(raw)}

def inspect(tool,*arguments):
    p=subprocess.run([str(tool),*map(str,arguments)],capture_output=True,timeout=30,check=False)
    need(p.returncode==0 and len(p.stdout)<=2*1024*1024,"readelf inspection failed")
    return p.stdout.decode("utf-8","strict")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source-root","jni","native-source-manifest","arm64-dir","dsp-dir","out"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("jni-sha256","native-source-manifest-sha256"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    need(all(re.fullmatch("[0-9a-f]{64}",v) for v in
             (a.jni_sha256,a.native_source_manifest_sha256)),"frozen actual build output hashes required")
    base=a.source_root/"org/trillionnium/hepta/local"
    source=regular(base/"LeasedStemHtpArtifacts.java",ARTIFACT_SOURCE[0],ARTIFACT_SOURCE).decode()
    regular(base/"LeasedStemHtpConfig.java",CONFIG_SOURCE[0],CONFIG_SOURCE)
    inventory=re.findall(r'\{"(arm64|dsp)","([A-Za-z0-9_.]+)","([0-9]+)","([0-9a-f]{64})"\}',source)
    need(len(inventory)==8 and len({r[1] for r in inventory})==8,"exact eight-library inventory required")
    evidence=regular(a.native_source_manifest,1024*1024)
    need(sha(evidence)==a.native_source_manifest_sha256 and isinstance(json.loads(evidence),dict),
         "actual frozen native source evidence required")
    jni=regular(a.jni,8*1024*1024)
    need(sha(jni)==a.jni_sha256,"actual built JNI hash differs")
    need(len(jni)>=64 and jni[:4]==b"\x7fELF" and jni[4:7]==b"\x02\x01\x01"
         and struct.unpack_from("<HHI",jni,16)==(3,183,1),"ELF64 AArch64 shared library required")
    for marker in (b"HOST_FIXTURE_",b"HtpJavaHostTests",b"libhepta_host_failures_only",b"host_test_failure_fixture_only"):
        need(marker not in jni,"HOST test implementation forbidden in Android JNI")
    tool=Path(shutil.which("readelf") or "").resolve(strict=True)
    need(tool.is_file(),"actual readelf required")
    # Inspect a private snapshot of the already pinned bytes. Never inspect a
    # caller path that could identify different bytes than the APK payload.
    with tempfile.TemporaryDirectory(prefix="hepta-htp-elf-") as directory:
        snapshot=Path(directory)/JNI_NAME
        with snapshot.open("xb") as stream:
            stream.write(jni);stream.flush();os.fsync(stream.fileno())
        snapshot.chmod(0o400)
        dynamic=inspect(tool,"--dynamic","--wide",snapshot)
        symbols=inspect(tool,"--dyn-syms","--wide",snapshot)
        need(regular(snapshot,len(jni),(len(jni),sha(jni)))==jni,"inspected JNI snapshot changed")
    need(re.findall(r"\(SONAME\).*\[([^]]+)\]",dynamic)==[JNI_NAME],"agreed JNI SONAME required")
    needed=re.findall(r"\(NEEDED\).*\[([^]]+)\]",dynamic)
    need(not any(n.startswith(("libQnn","libHeptaFp32")) for n in needed),
         "runtime must pin and explicitly load SDK/op packages, not directly link them")
    defined=set();callable_exports=set()
    for line in symbols.splitlines():
        fields=line.split()
        if len(fields)>=8 and fields[0].endswith(":") and fields[6]!="UND":
            name=fields[7].split("@")[0];defined.add(name)
            if fields[3:6]==["FUNC","GLOBAL","DEFAULT"]:
                callable_exports.add(name)
    need(all(PREFIX+n in callable_exports for n in METHODS),"all six actual JNI exports required")
    need(not any(n.startswith("Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_") for n in defined),
         "legacy JNI cannot replace the HTP316 owner")
    libraries=[]
    for domain,name,length,digest in inventory:
        raw=regular((a.arm64_dir if domain=="arm64" else a.dsp_dir)/name,int(length),(int(length),digest))
        libraries.append((domain,name,raw,digest))
    root=a.out.absolute()
    need(not root.exists(),"fresh task-owned output directory required")
    root.mkdir(parents=True,mode=0o700)
    outputs={}
    emit(root,"lib/arm64-v8a/"+JNI_NAME,jni,outputs)
    sdk=[]
    for domain,name,raw,digest in libraries:
        relative=("lib/arm64-v8a/" if domain=="arm64" else "assets/hcsn/leased316-htp/qnn237/dsp/")+name
        emit(root,relative,raw,outputs)
        sdk.append({"domain":domain,"name":name,"bytes":len(raw),"sha256":digest})
    manifest={
        "schema":"hepta.leased316-htp-app-artifacts.v1",
        "sdk_build":"v2.37.0.250724175447_124859","backend":"QNN237-HTP-custom-scalar-FP32",
        "model_sha256":STEM,"phone_head_sha256":HEAD,"receipt_schema":"hepta.htp-dense-jni.receipt.v1",
        "jni":{"name":JNI_NAME,"bytes":len(jni),"sha256":sha(jni),
               "source_manifest_sha256":sha(evidence)},
        "sdk":sdk,
    }
    data=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
    need(len(data)<=16384,"App manifest bound")
    emit(root,"assets/hcsn/leased316-htp-artifacts.v1.json",data,outputs)
    report={
        "schema":"hepta.027-htp-apk-input-preparation.v1","prepared":True,"outputs":outputs,
        "actual_jni_sha256":sha(jni),"native_source_evidence_sha256":sha(evidence),
        "observed_jni_dt_needed":needed,"actual_jni_exports_checked":list(METHODS),
        "readelf_tool_sha256":sha(regular(tool,64*1024*1024)),
        "readelf_dynamic_sha256":sha(dynamic.encode()),"readelf_symbols_sha256":sha(symbols.encode()),
        "elf_inspection_input_sha256":sha(jni),
        "jni_compiled_by_this_tool":False,"native_source_to_binary_build_proven_by_this_tool":False,
        "model_assets_replaced":False,"hia_assets_replaced":False,
        "apk_built":False,"apk_signed":False,"apk_installed":False,
        "android_executed":False,"htp_executed":False,"business_adoption_allowed":False,
        "source_owner_reconciliation_qualified":False,
    }
    emit(root,"PACKAGING-INPUTS.json",(json.dumps(report,indent=2,sort_keys=True)+"\n").encode(),{})
    print(json.dumps({"prepared":True,"output":str(root),"apk_built":False,"android_or_htp_qualified":False}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
