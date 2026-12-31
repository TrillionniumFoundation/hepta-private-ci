#!/usr/bin/env python3
"""HOST-only real Java/AOSP JSON tests with failure-only JNI and explicit Android ports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import time

PRODUCTION = {
  "org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative.java": {
    "bytes": 1619,
    "sha256": "73fd24cd9ae921e920416b02bcc7d7309cf125dfad5945f740b10d88cece5ec4"
  },
  "org/trillionnium/hepta/hcsn/renewal/LeasedStemScopedDenseKernel.java": {
    "bytes": 486,
    "sha256": "715bfa0432de5e66f5022d74b8a8f534c26b0aa16f84d2f322983a879c56ca8f"
  },
  "org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpReceipts.java": {
    "bytes": 8536,
    "sha256": "71f08e45d5e675a30e7b317cb77102900db0c5f3cbcd4dab3af09a4e6f260b99"
  },
  "org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpDense.java": {
    "bytes": 20700,
    "sha256": "7f9f788702f470b4c2f416cad4d9372c603ea50161544876f82fe8683bf2e278"
  }
}
TEST_INPUTS = {
  "ports/android/os/SystemClock.java": {
    "bytes": 380,
    "sha256": "353eca6987394da99f8724339b48804ac57ee5093e3f4269d9e40a42a9ebfcb7"
  },
  "ports/android/os/Process.java": {
    "bytes": 434,
    "sha256": "ffc3991745349d5738f032073165c3d4a6f1b9a0d367033400e61f2cb80a5bf4"
  },
  "ports/android/os/Looper.java": {
    "bytes": 618,
    "sha256": "4211ac1d903ef3d1f67e694271a435658317cc11fba8df2521c681565c6b7df9"
  },
  "native/failure_only_jni.c": {
    "bytes": 2220,
    "sha256": "f561b450620e9ebb614f890e941bb827575e874ed7ff26a50d4ac0cdfeb164a1"
  },
  "source/org/trillionnium/hepta/hcsn/renewal/HtpJavaHostTests.java": {
    "bytes": 18285,
    "sha256": "20bcf3202f5bab3a5c5e294cad14c4d724034c4cb62bd9fe5e1861069c033bc5"
  }
}
JSON_IDENTITIES_SHA256 = "3774ab926954208db520c10e0c49ac7133566a78d5ecbd384554461fe66d5d71"
DENSE_KERNEL = {"bytes":469,"sha256":"6f79bf2d676fe0a3d1c13c4552ccbeb65d9d4664998726248d3f26b557270241"}

PINNED_JDK21U_HEADERS = {
  "jni.h": {
    "bytes": 76018,
    "sha256": "99e64ebbe749e6df284f852f11b3c73f6ea97baf15120428f40f887fe0616e61",
    "git_blob": "c85da1bc67f2e86f6d86644bf28511c1a4b6adc1"
  },
  "linux/jni_md.h": {
    "bytes": 2208,
    "sha256": "88cb5c33e306900dd35a78d5a439087123b8e91b0986bb5acb42cc9bd2fcc42e",
    "git_blob": "6e583da7147e762f5ebb9789b23257d3aeef4694"
  }
}

def need(ok, why):
    if not ok:
        raise RuntimeError(why)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read_pin(path, pin):
    path = Path(path)
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"], "regular exact input required: "+str(path))
    data = path.read_bytes()
    need(len(data) == pin["bytes"] and digest(data) == pin["sha256"], "source pin mismatch: "+str(path))
    return data

def write_new(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-root","json-root","dense-kernel","out"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--json-identities", type=Path,
                        default=Path(__file__).resolve().parent/"AOSP-JSON-SOURCE-IDENTITIES.json")
    parser.add_argument("--jni-include", type=Path, help="optional exact original OpenJDK21u HOST header sources")
    args = parser.parse_args()
    output = args.out.absolute()
    need(not output.exists(), "fresh owned HOST output directory required")
    output.mkdir(parents=True, mode=0o700)
    record = {
        "schema":"hepta.host-java-htp-boundary-run.v1", "passed":False,
        "scope":"HOST_ONLY_REAL_JAVA_AND_FAILURE_INJECTION_PORTS",
        "android_or_qnn_qualification":False, "app_integration_qualified":False,
        "native_failure_fixture_only":True, "production_sources_modified":False,
        "commands":[], "sources":[], "started_wall_time_ns":time.time_ns(),
    }
    write_new(output/"RUN-STARTED.json", json.dumps(record,indent=2).encode()+b"\n")

    def command(name, argv, timeout):
        row = {"name":name,"argv":[str(x) for x in argv],"timeout_seconds":timeout,
               "returncode":None,"started_monotonic_ns":time.monotonic_ns()}
        record["commands"].append(row)
        stdout, stderr = output/(name+".stdout"), output/(name+".stderr")
        try:
            with stdout.open("xb") as out, stderr.open("xb") as err:
                process = subprocess.Popen(row["argv"], cwd=output, stdout=out, stderr=err, start_new_session=True)
                try:
                    row["returncode"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    os.killpg(process.pid, signal.SIGKILL)
                    row["returncode"] = process.wait(timeout=10)
                    raise RuntimeError("HOST command timeout: "+name)
        finally:
            row["finished_monotonic_ns"] = time.monotonic_ns()
            if stdout.is_file():
                row["stdout_sha256"] = digest(stdout.read_bytes())
            if stderr.is_file():
                row["stderr_sha256"] = digest(stderr.read_bytes())
        need(row["returncode"] == 0, "HOST command failed: "+name+"; see "+str(stderr))
        return stdout

    def snapshot(path, relative, pin):
        data = read_pin(path,pin)
        target = output/"inputs"/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        write_new(target,data)
        record["sources"].append({"path":str(Path(path).absolute()),"snapshot":relative,
                                  "bytes":len(data),"sha256":digest(data)})
        return target
    try:
        need(sys.platform.startswith("linux"), "this HOST JNI runner requires Linux")
        host_root = Path(__file__).resolve().parent
        tests = {name:snapshot(host_root/name, "tests/"+name, pin) for name,pin in TEST_INPUTS.items()}
        sources = [snapshot(args.source_root/name, "production/"+name, pin) for name,pin in PRODUCTION.items()]
        sources.append(snapshot(args.dense_kernel,
            "production/org/trillionnium/hepta/hcsn/renewal/LeasedStemDenseKernel.java", DENSE_KERNEL))
        identities_raw = args.json_identities.read_bytes()
        need(digest(identities_raw) == JSON_IDENTITIES_SHA256, "exact reviewed AOSP identity manifest required")
        identities = json.loads(identities_raw)
        need(identities["repository"] == "google/j2objc" and
             identities["source_ref"] == "e8dcaceb23d5dc74f74d7c204b9a444942cbb801" and
             identities["source_directory"] == "jre_emul/android/platform/libcore/json/src/main/java/org/json" and
             len(identities["sources"]) == 9, "exact nine-source AOSP inventory required")
        json_sources = []
        for item in identities["sources"]:
            need(Path(item["name"]).name == item["name"] and item["name"].endswith(".java"),
                 "ordinary AOSP source name required")
            data = read_pin(args.json_root/item["name"], item)
            blob = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            need(blob == item["git_blob"], "AOSP original Git object mismatch")
            json_sources.append(snapshot(args.json_root/item["name"],"aosp/org/json/"+item["name"],item))
        record["aosp_source_ref"] = identities["source_ref"]
        record["aosp_original_git_objects_verified"] = 9
        java = Path(shutil.which("java") or "").resolve(strict=True)
        cc = Path(shutil.which("cc") or "").resolve(strict=True)
        need(java.is_file() and cc.is_file(), "actual Java and C toolchain required")
        jdk = Path(os.environ.get("JAVA_HOME",str(java.parent.parent))).resolve(strict=True)
        include = jdk/"include"
        header_origin = "INSTALLED_JDK"
        if args.jni_include is not None:
            include = output/"inputs"/"openjdk21u-headers"
            for name,pin in PINNED_JDK21U_HEADERS.items():
                data = read_pin(args.jni_include/name,pin)
                blob = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
                need(blob == pin["git_blob"], "original OpenJDK HOST header Git object differs")
                snapshot(args.jni_include/name,"openjdk21u-headers/"+name,pin)
            header_origin = "PINNED_ORIGINAL_OPENJDK21U_SOURCE_HOST_ONLY"
        need((include/"jni.h").is_file() and (include/"linux/jni_md.h").is_file(),
             "real JDK JNI headers required")
        record["toolchain"] = {"java":str(java),"java_sha256":digest(java.read_bytes()),
                               "cc":str(cc),"cc_sha256":digest(cc.read_bytes()),"jdk":str(jdk),
                               "jni_include":str(include),"jni_headers_origin":header_origin,
                               "jni_header_sha256":digest((include/"jni.h").read_bytes()),
                               "jni_md_sha256":digest((include/"linux/jni_md.h").read_bytes())}
        command("java-version",[java,"-version"],30)
        command("compiler-version",[java,"-m","jdk.compiler/com.sun.tools.javac.Main","-version"],30)
        javac = [java,"-m","jdk.compiler/com.sun.tools.javac.Main"]
        json_classes, classes, headers, empty = [output/name for name in
            ("aosp-classes","test-classes","jni-headers","empty-sourcepath")]
        for directory in (json_classes,classes,headers,empty):
            directory.mkdir()
        command("compile-aosp",[*javac,"-encoding","UTF-8","-proc:none","-implicit:none",
                "-sourcepath",empty,"-d",json_classes,*json_sources],90)
        ports = [path for name,path in tests.items() if name.startswith("ports/")]
        suite = tests["source/org/trillionnium/hepta/hcsn/renewal/HtpJavaHostTests.java"]
        command("compile-production-and-host-tests",[*javac,"-encoding","UTF-8","-proc:none",
                "-Xlint:all","-Werror","-implicit:none","-sourcepath",empty,
                "-classpath",json_classes,"-h",headers,"-d",classes,*sources,*ports,suite],90)
        library = output/"libhepta_host_failures_only.so"
        command("compile-failure-only-jni",[cc,"-std=c11","-fPIC","-shared","-Wall","-Wextra","-Werror",
                "-I"+str(include),"-I"+str(include/"linux"),"-I"+str(headers),
                tests["native/failure_only_jni.c"],"-o",library],60)
        result_path = command("run-host-java-tests",[java,"-Xcheck:jni","-cp",str(classes)+os.pathsep+str(json_classes),
                "org.trillionnium.hepta.hcsn.renewal.HtpJavaHostTests",library],60)
        result = json.loads(result_path.read_bytes())
        need(result["schema"] == "hepta.host-java-htp-boundary-tests.v1" and result["passed"] is True
             and result["case_count"] == 46 and len(result["cases"]) == 46
             and len({row["name"] for row in result["cases"]}) == 46
             and all(row["passed"] is True for row in result["cases"])
             and result["qnn_calls"] == 0 and result["successful_native_dense_calls"] == 0
             and result["actual_android_execution"] is False and result["actual_htp_execution"] is False
             and result["app_integration_qualified"] is False
             and result["native_failure_fixture_used"] is True
             and result["synthetic_retained_handles_used"] is True,
             "HOST result scope or exact executed test inventory differs")
        for item in record["sources"]:
            read_pin(item["path"],item)
        record.update(passed=True, tests=result, original_inputs_unchanged=True,
                      production_java_host_compiled=True,
                      android_sdk_compiled=False, actual_htp_executed=False)
    except Exception as failure:
        record.update(passed=False,error_type=type(failure).__name__,error=str(failure))
    record["finished_wall_time_ns"] = time.time_ns()
    write_new(output/"RESULT.json",json.dumps(record,indent=2,sort_keys=True).encode()+b"\n")
    print(json.dumps({"passed":record["passed"],"scope":record["scope"],
                      "report":str(output/"RESULT.json"),"android_or_qnn_qualification":False}))
    return 0 if record["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
