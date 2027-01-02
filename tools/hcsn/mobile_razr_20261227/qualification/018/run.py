#!/usr/bin/env python3
"""Run the public 018 HOST fixtures against the exact final JAR.

Android platform ports and the JNI transport are explicit synthetic fixtures.
No QNN runtime, Android workflow, screen input or phone operation is executed.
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
    parser.add_argument("--base-jar", type=Path, required=True)
    parser.add_argument("--qnn-include", type=Path, required=True)
    parser.add_argument("--jni-header", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--strict-open-fixture", type=Path)
    parser.add_argument("--strict-selector-fixture", type=Path)
    args = parser.parse_args()
    mobile = Path(__file__).resolve().parents[2]
    here = Path(__file__).resolve().parent
    config = json.loads((mobile / "BUILD_INPUTS_018.json").read_text())
    manifest = json.loads((mobile / "PUBLIC_SOURCE_MANIFEST.json").read_text())
    records = {row["path"]: row for row in manifest["source_records"]}
    jar = pinned(args.jar, config["final_jar"]["sha256"])
    parent = pinned(args.base_jar, config["parent_jar"]["sha256"])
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
    compiler_tmp = out / "compiler-tmp"
    compiler_tmp.mkdir()
    child_env = dict(os.environ)
    child_env["TMPDIR"] = str(compiler_tmp)

    def run(label, argv):
        argv = list(map(str, argv))
        proc = subprocess.run(argv, env=child_env, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=120, check=False)
        (out / (label + ".stdout")).write_bytes(proc.stdout)
        (out / (label + ".stderr")).write_bytes(proc.stderr)
        commands.append({"label": label, "argv": argv, "returncode": proc.returncode})
        require(proc.returncode == 0, label + ": " + proc.stderr.decode(errors="replace")[-5000:])
        return proc.stdout.decode()

    def compile_group(label, relative_sources):
        sources = []
        for relative in relative_sources:
            file = (here / relative).resolve()
            name = file.relative_to(mobile).as_posix()
            sources.append(pinned(file, records[name]["sha256"]))
        classes = out / (label + "-classes")
        classes.mkdir()
        # The original lifecycle HOST fixture explicitly imports sun.misc.Unsafe.
        # Preserve its original -source/-target flags; production uses --release 8.
        level = ["-source", "8", "-target", "8"] if label in ("lifecycle", "flight") else ["--release", "8"]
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
                "production class was not loaded from the final018 JAR")
        origins[label] = production
        if text.lstrip().startswith("{"):
            value = json.loads(text)
            require(value.get("pass", value.get("passed")) is True, "regression failed")
            observed = value.get("check_count", value.get("checks", value.get("fixtures")))
            if isinstance(observed, list):
                require(all(row.get("pass", row.get("passed")) is True for row in observed),
                        "individual regression row failed")
                observed = len(observed)
        else:
            match = re.search(r"RESULT checks=(\d+) passed=true", text)
            require(match is not None, "missing HOST regression result")
            observed = int(match.group(1))
        require(observed == count, label + " assertion count differs")
        results[label] = {"passed": True, "checks": observed}

    classes = compile_group("session", ["../017/session/UninvokedDispatchDrainRegression.java"])
    execute("session61", classes, "org.trillionnium.hepta.local.UninvokedDispatchDrainRegression",
            61, "candidate")
    classes = compile_group("notes", ["../017/notes/NotallyPreProofRegression.java",
                                      "../017/notes/android/os/SystemClock.java"])
    execute("notes52", classes, "org.trillionnium.hepta.local.NotallyPreProofRegression", 52)
    classes = compile_group("lifecycle", [
        "../017/lifecycle/android/os/SystemClock.java", "../017/lifecycle/android/app/IActivityTaskManager.java",
        "../017/lifecycle/org/trillionnium/hepta/background/OwnedTargetLeafRemovalHostTest.java",
        "../017/lifecycle/org/trillionnium/hepta/background/EarlyLaunchCookieHostTest.java"])
    for name in ["OwnedTargetLeafRemovalHostTest", "EarlyLaunchCookieHostTest"]:
        execute(name, classes, "org.trillionnium.hepta.background." + name, 32)
    classes = compile_group("npu", ["../017/npu/NpuReceiptQualification.java", "../017/npu/NpuSelectorQualification.java"])
    execute("npu-receipts77", classes, "org.trillionnium.hepta.hcsn.NpuReceiptQualification", 77,
            out / "synthetic-qnn-directory")
    execute("npu-selector34", classes, "org.trillionnium.hepta.hcsn.NpuSelectorQualification", 34)

    classes = compile_group("notes018", [
        "../017/notes/android/os/SystemClock.java",
        "notes/NotallyViewportRegression.java", "notes/RecoveredPresentationRegression.java",
        "notes/android/graphics/Point.java", "notes/android/hardware/display/DisplayManager.java",
        "notes/android/view/Display.java"])
    execute("notes-geometry56", classes,
            "org.trillionnium.hepta.local.NotallyViewportRegression", 56)
    execute("notes-presentation12", classes,
            "org.trillionnium.hepta.local.RecoveredPresentationRegression", 12)
    native_config = json.loads((mobile / "NATIVE_INPUTS_018.json").read_text())
    for row in native_config["qnn_headers"]:
        pinned(args.qnn_include / row["path"], row["sha256"])
    header = pinned(args.jni_header, native_config["jni_header_sha256"])
    include = out / "native-include"
    include.mkdir()
    (include / "jni.h").write_bytes(header.read_bytes())
    for relative in ["npu/native_bridge_fixture.c", "npu/native_format_fixture.c"]:
        file = here / relative
        pinned(file, records[file.relative_to(mobile).as_posix()]["sha256"])
    for relative, row in records.items():
        if relative.startswith("native/qnn/"):
            pinned(mobile / relative, row["sha256"])
    common = [args.cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
              "-I" + str(include)]
    bridge = out / "libhepta_host_retire_fixture.so"
    run("jni-transport-compile", common + ["-fPIC", "-shared",
        here / "npu/native_bridge_fixture.c", "-o", bridge])
    formatter = out / "actual-native-format"
    run("native-format-compile", common + [
        "-Wno-unused-function", "-Wno-unused-variable", "-Wno-misleading-indentation",
        "-I" + str(args.qnn_include.resolve()), "-I" + str(mobile / "native/qnn/source"),
        here / "npu/native_format_fixture.c", "-pthread", "-ldl", "-lm", "-o", formatter])
    native_text = run("actual-native-format", [formatter])
    native_receipts = [json.loads(line) for line in native_text.splitlines() if line.strip()]
    require([row["kind"] for row in native_receipts] == ["cancel", "close"],
            "actual native formatting frame count")
    require(native_receipts[0]["in_flight_retire_and_drain_evidence"] is True,
            "in-flight original C formatting fixture")
    npu_sources = [p.relative_to(here).as_posix() for p in sorted((here / "npu").rglob("*.java"))]
    private_mode = args.strict_open_fixture is not None
    require(private_mode == (args.strict_selector_fixture is not None),
            "both private NPU original fixtures are required together")
    if private_mode:
        pinned(args.strict_open_fixture,
               "37822501d4dc52ed964a6f1cdb140c79cb96ca3cd76101ea3421222aa4153680")
        pinned(args.strict_selector_fixture,
               "edea37fcca8ea9870490256acd20a489d79decfe21fc32c4698e69465d3badee")
        npu_sources.append("private-fixtures/Npu018ModeBoundaryQualification.java")
    classes = compile_group("npu018", npu_sources)
    directory = out / "synthetic-private-native-directory"
    directory.mkdir()
    model = mobile / "source/assets/hcsn/hcsn-razr-edit1.weights.bin"
    pinned(model, "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced")
    execute("retire-receipts114", classes,
            "org.trillionnium.hepta.hcsn.RetireDrainReceiptQualification", 114,
            directory, out / "actual-native-format.stdout")
    execute("retire-provider51", classes,
            "org.trillionnium.hepta.local.RetireDrainProviderQualification", 51,
            directory, model, bridge, jar)
    execute("late-result2", classes,
            "org.trillionnium.hepta.local.Npu018LateResultQualification", 2,
            directory, model, bridge, jar)
    execute("strict-dual-identity15", classes,
            "org.trillionnium.hepta.local.StrictDualLibraryIdentityQualification", 15,
            jar, directory, model)
    if private_mode:
        execute("explicit-mode74-private-inputs", classes,
                "org.trillionnium.hepta.local.Npu018ModeBoundaryQualification", 74,
                jar, args.strict_open_fixture, args.strict_selector_fixture,
                out / "v2-selector-java-fixture.json")

    exports = ["--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
               "--add-exports", "java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
    tool = here / "flight/BuildPrepareBoundaryFixture.java"
    pinned(tool, records[tool.relative_to(mobile).as_posix()]["sha256"])
    tools = out / "flight-tools"
    tools.mkdir()
    run("flight-tool-javac", [javac, *exports, "-d", tools, tool])
    classes = compile_group("flight", [
        "flight/android/os/SystemClock.java", "flight/PrepareBoundaryRegression.java",
        "flight/PrepareStageTimingRegression.java"])
    controls = {}
    fixture_results = {}
    for label, actual in [("candidate", jar), ("baseline", parent)]:
        ports = out / ("flight-ports-" + label)
        run("flight-ports-" + label, [java, *exports, "-cp", tools,
            "BuildPrepareBoundaryFixture", actual, ports])
        cp = os.pathsep.join(map(str, [ports, classes, actual, aosp, *deps, android]))
        value = json.loads(run("flight-boundary-" + label, [
            java, "-Xverify:all", "-cp", cp,
            "org.trillionnium.hepta.background.PrepareBoundaryRegression", label]))
        require(value.get("pass", value.get("passed")) is True, "flight boundary")
        expected = 60 if label == "candidate" else 59
        require(value["checks"] == expected, "flight boundary check count")
        fixture_results[label] = value
        target = results if label == "candidate" else controls
        target["flight-method-boundary"] = {"passed": True, "checks": expected,
            "actual_final_jar_methods_with_instrumented_host_ports": label == "candidate"}
    execute("flight-timing28", classes,
            "org.trillionnium.hepta.background.PrepareStageTimingRegression", 28)
    total = sum(row["checks"] for row in results.values())
    require(total == 626 + (74 if private_mode else 0), "public regression total differs")
    report = {"schema": "hepta018.public-final-jar-regressions.v1", "passed": True,
              "jar_sha256": config["final_jar"]["sha256"], "public_current_checks": total,
              "old_controls": sum(row["checks"] for row in controls.values()),
              "results": results, "controls": controls, "flight_fixtures": fixture_results,
              "production_class_origins": origins, "commands": commands,
              "original_full_host_current_checks": 1322, "original_full_host_old_controls": 82,
              "original_full_host_configuration_checks_separate": 98,
              "public_subset_is_not_additional_to_original_total": True,
              "private_mode_original_inputs_supplied": private_mode,
              "original_private_JD_and_terminal_workflow_fixtures_excluded": True,
              "phone_calls": 0, "QNN_runtime_calls": 0, "HIA_native_guard_executed": False,
              "host_JNI_transport_fixture_executed": True,
              "native_producer_format_samples_with_synthetic_callbacks": len(native_receipts),
              "whole_Android_workflow_executed": False, "business_success_claimed": False}
    (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items()
                      if k not in ("commands", "production_class_origins", "flight_fixtures")}))


if __name__ == "__main__":
    main()
