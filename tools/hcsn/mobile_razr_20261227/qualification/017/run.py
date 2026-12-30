#!/usr/bin/env python3
"""Run the public 017 HOST regressions against the actual final JAR.

The 34 historical JD checks need original private evidence and are deliberately
not included in the default public fixture run. No Android UI, JNI or QNN runs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, expected):
    path = Path(path).resolve(strict=True)
    require(hashlib.sha256(path.read_bytes()).hexdigest() == expected,
            "SHA256 differs: " + str(path))
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--java-home", type=Path, required=True)
    parser.add_argument("--deps-dir", type=Path, required=True)
    parser.add_argument("--aosp-json-jar", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    mobile = Path(__file__).resolve().parents[2]
    here = Path(__file__).resolve().parent
    config = json.loads((mobile / "BUILD_INPUTS_017.json").read_text())
    manifest = json.loads((mobile / "PUBLIC_SOURCE_MANIFEST.json").read_text())
    records = {row["path"]: row for row in manifest["source_records"]}
    jar = pinned(args.jar, config["final_jar"]["sha256"])
    java = pinned(args.java_home / "bin/java", config["java_sha256"])
    javac = pinned(args.java_home / "bin/javac", config["javac_sha256"])
    android = pinned(args.deps_dir / "android.jar", config["android_jar_sha256"])
    deps = [pinned(args.deps_dir / row["name"], row["sha256"])
            for row in config["compiler_dependencies"]]
    aosp = pinned(args.aosp_json_jar, config["aosp_json_fixture_sha256"])
    with zipfile.ZipFile(jar) as archive:
        app_names = set(archive.namelist())
        require(len(app_names) == len(archive.namelist()), "duplicate JAR member")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    empty = out / "empty-sourcepath"
    empty.mkdir()
    commands, results, origins = [], {}, {}

    def run(label, argv):
        argv = list(map(str, argv))
        proc = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=120, check=False)
        (out / (label + ".stdout")).write_bytes(proc.stdout)
        (out / (label + ".stderr")).write_bytes(proc.stderr)
        commands.append({"label": label, "argv": argv, "returncode": proc.returncode})
        require(proc.returncode == 0, label + ": " + proc.stderr.decode(errors="replace")[-5000:])
        return proc.stdout.decode()

    def compile_group(label, relative_sources):
        sources = []
        for relative in relative_sources:
            file = here / relative
            name = file.relative_to(mobile).as_posix()
            sources.append(pinned(file, records[name]["sha256"]))
        classes = out / (label + "-classes")
        classes.mkdir()
        # The original lifecycle HOST fixture explicitly imports sun.misc.Unsafe.
        # Preserve its original -source/-target flags; production uses --release 8.
        level = ["-source", "8", "-target", "8"] if label == "lifecycle" else ["--release", "8"]
        run(label + "-javac", [javac, *level, "-encoding", "UTF-8",
                               "-proc:none", "-implicit:none", "-sourcepath", empty,
                               "-cp", os.pathsep.join(map(str, [android, jar, *deps])),
                               "-d", classes, *sources])
        allowed = {s.stem for s in sources}
        for file in classes.rglob("*.class"):
            require(file.relative_to(classes).as_posix() not in app_names
                    and file.stem.split("$", 1)[0] in allowed,
                    "test replaced a production class")
        return classes

    def execute(label, classes, main_class, count, *extra):
        log = out / (label + ".class-load.log")
        text = run(label, [java, "-Xverify:all", "-Xlog:class+load=info:file=" + str(log),
                           "-cp", os.pathsep.join(map(str, [classes, aosp, jar, *deps, android])),
                           main_class, *extra])
        loaded = dict(re.findall(r"\] (org\.trillionnium\.hepta\.[^ ]+) source: (.+)", log.read_text()))
        production = {name: origin for name, origin in loaded.items()
                      if name.replace(".", "/") + ".class" in app_names}
        require(production and all(origin == "file:" + str(jar) for origin in production.values()),
                "production class was not loaded from the final017 JAR")
        origins[label] = production
        if text.lstrip().startswith("{"):
            value = json.loads(text)
            require(value.get("pass", value.get("passed")) is True, "regression failed")
            observed = value.get("check_count", value.get("checks", value.get("fixtures")))
        else:
            match = re.search(r"RESULT checks=(\d+) passed=true", text)
            require(match is not None, "missing HOST regression result")
            observed = int(match.group(1))
        require(observed == count, label + " assertion count differs")
        results[label] = {"passed": True, "checks": observed}

    classes = compile_group("session", ["session/UninvokedDispatchDrainRegression.java"])
    execute("session61", classes, "org.trillionnium.hepta.local.UninvokedDispatchDrainRegression",
            61, "candidate")
    classes = compile_group("notes", ["notes/NotallyPreProofRegression.java",
                                      "notes/android/os/SystemClock.java"])
    execute("notes52", classes, "org.trillionnium.hepta.local.NotallyPreProofRegression", 52)
    classes = compile_group("lifecycle", [
        "lifecycle/android/os/SystemClock.java", "lifecycle/android/app/IActivityTaskManager.java",
        "lifecycle/org/trillionnium/hepta/background/OwnedTargetLeafRemovalHostTest.java",
        "lifecycle/org/trillionnium/hepta/background/EarlyLaunchCookieHostTest.java"])
    for name in ["OwnedTargetLeafRemovalHostTest", "EarlyLaunchCookieHostTest"]:
        execute(name, classes, "org.trillionnium.hepta.background." + name, 32)
    classes = compile_group("npu", ["npu/NpuReceiptQualification.java", "npu/NpuSelectorQualification.java"])
    execute("npu-receipts77", classes, "org.trillionnium.hepta.hcsn.NpuReceiptQualification", 77,
            out / "synthetic-qnn-directory")
    execute("npu-selector34", classes, "org.trillionnium.hepta.hcsn.NpuSelectorQualification", 34)
    total = sum(row["checks"] for row in results.values())
    require(total == 288, "public regression total differs")
    report = {"schema": "hepta017.public-final-jar-regressions.v1", "passed": True,
              "jar_sha256": config["final_jar"]["sha256"], "public_checks": total,
              "results": results, "production_class_origins": origins, "commands": commands,
              "private_jd_checks_excluded": 34, "original_full_host_checks": 690,
              "phone_calls": 0, "native_calls": 0, "business_success_claimed": False}
    (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items()
                      if k not in ("commands", "production_class_origins")}))


if __name__ == "__main__":
    main()
