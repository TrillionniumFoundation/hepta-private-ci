#!/usr/bin/env python3
"""Compile fixed 027 Java sources over the actual 026 JAR; never build/install an APK."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import time
import zipfile

ORIGINAL_JAR = (8343561, "860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91")
SOURCE_MANIFEST = (12298, "905a6b40961e24f033f76a058271b5b067230bf1375ae3b799b21bf29bf941af")
JAVA_RELEASE_SYMBOLS_SHA256 = "13f5f941be19378cb22569fed3c472e71d4761ccf08bfeaecb713d9f5759c50e"
JAVA_PREFIX = "tools/hcsn/mobile_razr_20261227/candidates/027/java/"
SESSION = "org/trillionnium/hepta/local/GeneralAppSession"
QUEUE = "org/trillionnium/hepta/local/TaskCancellationQueue"
EXPORTS = ["--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
           "--add-exports", "java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def read_regular(path, maximum, expected=None):
    path = Path(path)
    require(path.is_absolute() and path == path.resolve(strict=True), "canonical absolute input required: " + str(path))
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= maximum, "bounded ordinary input required")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(fields(before) == fields(after) and len(raw) == before.st_size, "input changed while reading")
    if expected is not None:
        require((len(raw), digest(raw)) == expected, "input pin differs: " + str(path))
    return raw


def jar_entries(raw):
    require(len(raw) <= 128 * 1024 * 1024, "bounded input JAR required")
    result = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(len(archive.infolist()) <= 20000, "JAR inventory bound")
        for item in archive.infolist():
            name = item.filename
            require(name and not name.startswith("/") and ".." not in name.split("/")
                    and "\\" not in name and name not in result, "ordinary unique JAR entries required")
            require(not re.fullmatch(r"META-INF/.*\.(SF|RSA|DSA|EC)", name, re.I), "signed JAR cannot be rewritten")
            require(0 <= item.file_size <= 32 * 1024 * 1024 and not item.flag_bits & 1, "ordinary bounded JAR member required")
            total += item.file_size
            require(total <= 256 * 1024 * 1024, "inflated JAR bound")
            result[name] = archive.read(item)
    return result


def family(name, roots):
    return next((root for root in roots if name == root + ".class"
                 or name.startswith(root + "$") and name.endswith(".class")), None)


def merge_classes(original, amended, compiled, roots):
    target = SESSION + ".class"
    require(set(original) == set(amended) and target in original and amended[target] != original[target],
            "one existing Session amendment required")
    require(all(amended[name] == raw for name, raw in original.items() if name != target),
            "amendment changed an unrelated original entry")
    require(len(roots) == len(set(roots)) and SESSION not in roots and QUEUE not in roots,
            "unique candidate roots cannot replace original Session or Queue")
    require(compiled and all(family(name, roots) is not None for name in compiled), "foreign compiler output")
    require(all(root + ".class" in compiled for root in roots), "missing candidate top-level class")
    for name, raw in compiled.items():
        require(len(raw) >= 8 and raw[:4] == b"\xca\xfe\xba\xbe"
                and struct.unpack_from(">H", raw, 6)[0] == 52, "Java 8 class target required: " + name)
    retained = {name: raw for name, raw in amended.items() if family(name, roots) is None}
    combined = {**retained, **compiled}
    require(all(combined[name] == raw for name, raw in original.items()
                if family(name, roots) is None and name != target), "unrelated original class/resource changed")
    nested = [name for name in original if name.startswith(SESSION + "$")]
    queues = [name for name in original if family(name, [QUEUE]) is not None]
    require(SESSION + "$Run.class" in nested and QUEUE + ".class" in queues, "actual Run/Queue inventory missing")
    require(all(combined[name] == original[name] for name in nested + queues), "actual Run/Queue bytes changed")
    metadata = {"original_entries": len(original), "output_entries": len(combined),
                "replaced_candidate_entries": sorted(name for name in original if family(name, roots)),
                "new_candidate_entries": sorted(name for name in compiled if name not in original),
                "removed_stale_candidate_entries": sorted(name for name in original if family(name, roots) and name not in compiled),
                "compiled_entries": {name: pin(raw) for name, raw in sorted(compiled.items())},
                "original_session_nested_entries": {name: pin(original[name]) for name in sorted(nested)},
                "original_queue_entries": {name: pin(original[name]) for name in sorted(queues)},
                "original_session_nested_bytes_preserved": True, "original_queue_bytes_preserved": True,
                "all_unrelated_entries_byte_identical": True}
    return combined, metadata


def encode_jar(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(entries.items()):
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = (0o755 if name.endswith("/") else 0o644) << 16
            archive.writestr(item, raw)
    raw = buffer.getvalue()
    require(jar_entries(raw) == entries, "prepared JAR readback differs")
    return raw


def output_path(path, protected):
    path = Path(os.path.abspath(path))
    require(not path.exists() and path == path.resolve(strict=False), "fresh non-aliased output required")
    for parent in protected:
        require(path != parent and parent not in path.parents and path not in parent.parents,
                "output overlaps protected input location: " + str(parent))
    return path


class Run:
    def __init__(self, root):
        self.root = root
        self.records = []
        root.mkdir(parents=True, mode=0o700, exist_ok=False)

    def write(self, relative, raw):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        require(path.read_bytes() == raw, "output readback differs")
        return path

    def command(self, name, argv, maximum_seconds=180):
        started = time.monotonic_ns()
        try:
            p = subprocess.run([str(x) for x in argv], capture_output=True, timeout=maximum_seconds, check=False,
                               cwd=self.root, env={**os.environ, "LC_ALL": "C", "LANG": "C"})
            stdout, stderr, code = p.stdout, p.stderr, p.returncode
        except subprocess.TimeoutExpired as exc:
            stdout, stderr, code = exc.stdout or b"", exc.stderr or b"", None
        self.write("commands/" + name + ".stdout", stdout)
        self.write("commands/" + name + ".stderr", stderr)
        record = {"name": name, "argv": [str(x) for x in argv], "exit_code": code,
                  "timed_out": code is None, "elapsed_ns": time.monotonic_ns() - started,
                  "stdout": pin(stdout), "stderr": pin(stderr)}
        self.records.append(record)
        require(code == 0, "command failed; original logs retained: " + name)
        return stdout


def snapshot_sources(java_root):
    manifest_path = java_root / "APP-INTEGRATION-SOURCE-r7.json"
    manifest_raw = read_regular(manifest_path, SOURCE_MANIFEST[0], SOURCE_MANIFEST)
    manifest = json.loads(manifest_raw)
    require(manifest["schema"] == "hepta.027-app-owner-integration-source.v7" and len(manifest["files"]) == 21,
            "fixed 027 source inventory required")
    found = {}
    for item in manifest["files"] + manifest["build_tools"]:
        require(item["path"].startswith(JAVA_PREFIX), "source path prefix differs")
        relative = item["path"][len(JAVA_PREFIX):]
        require(".." not in relative.split("/") and relative not in found, "unique ordinary source path required")
        raw = read_regular(java_root / relative, 1024 * 1024, (item["bytes"], item["sha256"]))
        found[relative] = raw
    return manifest_raw, found


def java_compiler(java):
    # C locale may select US-ASCII on the actual original JDK.
    return [java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-encoding", "UTF-8"]


def empty_source_path(out):
    path = out / "no-sources"
    path.mkdir(mode=0o700, exist_ok=False)
    require(not list(path.iterdir()), "empty explicit sourcepath required")
    return path


def bootstrap_probe_source():
    return (
        'import java.util.function.Supplier;\n'
        'public final class HtpJava8BootstrapProbe { public static void main(String[] args) {'
        'Supplier<String> modelFree=()->"备忘录·razr"; String value=modelFree.get();'
        'int[] expected={0x5907,0x5fd8,0x5f55,0xb7,0x72,0x61,0x7a,0x72};'
        'if(value.length()!=expected.length)throw new AssertionError("length");'
        'for(int i=0;i<expected.length;i++)if(value.charAt(i)!=expected[i])throw new AssertionError("codepoint");'
        'System.out.println("JDK8_BOOTSTRAP_UTF8_OK");}}\n').encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("java-root", "jar-026", "android-jar", "java", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--android-jar-sha256", required=True)
    args = parser.parse_args()
    report = {"schema": "hepta.027-java-overlay-build.v1", "passed": False,
              "original_026_jar_amended": False, "complete_java_overlay_compiled": False,
              "queue_source_identity_proved": False, "apk_built": False, "apk_signed": False,
              "apk_installed": False, "android_executed": False, "htp_executed": False,
              "app_integration_qualified": False, "phone_operations": 0}
    run = None
    try:
        # Capture this entry before scanning toolchain/SDK. Output cannot modify any input parent.
        entry = Path(__file__).resolve(strict=True)
        entry_raw = read_regular(entry, 1024 * 1024)
        java_root = args.java_root.resolve(strict=True)
        manifest_raw, source_bytes = snapshot_sources(java_root)
        jar_path, sdk_path, java = (p.resolve(strict=True) for p in (args.jar_026, args.android_jar, args.java))
        require(re.fullmatch("[0-9a-f]{64}", args.android_jar_sha256), "actual Android SDK pin required")
        jar_raw = read_regular(jar_path, ORIGINAL_JAR[0], ORIGINAL_JAR)
        sdk_raw = read_regular(sdk_path, 128 * 1024 * 1024)
        require(digest(sdk_raw) == args.android_jar_sha256, "actual Android SDK pin differs")
        originals = jar_entries(jar_raw)
        require("classes.dex" not in originals and SESSION + ".class" in originals
                and SESSION + "$Run.class" in originals and QUEUE + ".class" in originals,
                "original 026 App classes inventory required")
        sdk_entries = jar_entries(sdk_raw)
        require(all(x in sdk_entries for x in ("java/lang/Object.class", "android/content/Context.class", "android/os/Process.class",
                    "android/os/Looper.class", "android/os/SystemClock.class", "org/json/JSONObject.class")),
                "real Android platform API archive required")
        tool_paths = [java, java.parent.parent / "release", java.parent.parent / "lib/modules", java.parent.parent / "lib/ct.sym"]
        tool_bytes = {str(p): read_regular(p, 1024 * 1024 * 1024) for p in tool_paths}
        require(digest(tool_bytes[str(tool_paths[-1])]) == JAVA_RELEASE_SYMBOLS_SHA256, "original JDK Java 8 release symbols required")
        protected = [java_root, jar_path.parent, sdk_path.parent, java.parent.parent, entry.parent]
        out = output_path(args.out, protected)
        run = Run(out)
        source_snapshot = out / "sources"
        for relative, raw in source_bytes.items():
            run.write("sources/" + relative, raw)
        run.write("sources/APP-INTEGRATION-SOURCE-r7.json", manifest_raw)
        jar_snapshot = run.write("inputs/original026.jar", jar_raw)
        sdk_snapshot = run.write("inputs/android.jar", sdk_raw)
        run.write("inputs/build_java_overlay.py", entry_raw)
        report["inputs"] = {"original_026_jar": pin(jar_raw), "android_jar": pin(sdk_raw),
                            "source_manifest": pin(manifest_raw), "entry": pin(entry_raw),
                            "java_toolchain": {path: pin(raw) for path, raw in tool_bytes.items()},
                            "sources": {path: pin(raw) for path, raw in source_bytes.items()}}
        run.command("java-version", [java, "-version"], 30)
        run.command("javac-version", [java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-version"], 30)
        queue_names = sorted(name[:-6].replace("/", ".") for name in originals if family(name, [QUEUE]))
        run.command("original-queue-javap", [java, "-m", "jdk.jdeps/com.sun.tools.javap.Main", "-p", "-c", "-s",
                    "-classpath", jar_snapshot, *queue_names], 60)
        patch_classes = out / "patch-tool"
        patch_classes.mkdir()
        run.command("compile-original-amendment-tool", [*java_compiler(java), *EXPORTS,
                    "-Xlint:all", "-Werror", "-d", patch_classes, source_snapshot / "tools/PatchHtpOwnerLoop.java"])
        amended_path = out / "amended026.jar"
        run.command("amend-original-worker", [java, *EXPORTS, "-cp", patch_classes, "PatchHtpOwnerLoop",
                    jar_snapshot, ORIGINAL_JAR[1], amended_path])
        amended_raw = read_regular(amended_path, 128 * 1024 * 1024)
        amended = jar_entries(amended_raw)
        patch_report = json.loads(read_regular(Path(str(amended_path) + ".json"), 65536))
        require(patch_report["input_sha256"] == ORIGINAL_JAR[1] and patch_report["output_sha256"] == digest(amended_raw)
                and patch_report["changed_entries"] == 1 and patch_report["original_run_nested_classes_byte_identical"] is True,
                "actual worker amendment report differs")
        report["original_026_jar_amended"] = True
        classes = out / "classes"
        classes.mkdir()
        sources = sorted(path for path in source_bytes if path.startswith("source/") and path.endswith(".java"))
        require(len(sources) == 21, "all 21 production sources required")
        no_sources = empty_source_path(out)
        compile_classpath = os.pathsep.join((str(sdk_snapshot), str(amended_path)))
        probe_source = run.write("bootstrap-probe/HtpJava8BootstrapProbe.java", bootstrap_probe_source())
        probe_classes = out / "bootstrap-probe-classes"
        probe_classes.mkdir()
        run.command("compile-java8-bootstrap-probe", [*java_compiler(java), "--release", "8",
                    "-Xlint:all", "-Werror", "-implicit:none", "-proc:none", "-sourcepath", no_sources,
                    "-classpath", compile_classpath, "-d", probe_classes, probe_source])
        probe_class = read_regular(probe_classes / "HtpJava8BootstrapProbe.class", 1024 * 1024)
        require(probe_class[:4] == b"\xca\xfe\xba\xbe" and struct.unpack_from(">H", probe_class, 6)[0] == 52,
                "actual --release 8 bootstrap probe class required")
        probe_output = run.command("execute-java8-bootstrap-probe", [java, "-Dfile.encoding=US-ASCII", "-Xverify:all",
                                   "-cp", probe_classes, "HtpJava8BootstrapProbe"])
        require(probe_output == b"JDK8_BOOTSTRAP_UTF8_OK\n", "actual lambda / Unicode bootstrap probe failed")
        report["java8_bootstrap_probe"] = {"source": pin(bootstrap_probe_source()), "class": pin(probe_class),
                                          "stdout": pin(probe_output), "host_jvm_executed": True,
                                          "android_executed": False, "included_in_production_jar": False}
        run.command("compile-production-overlay", [*java_compiler(java), "--release", "8",
                    "-Xlint:all", "-implicit:none", "-proc:none", "-sourcepath", no_sources,
                    "-classpath", compile_classpath, "-d", classes,
                    *[source_snapshot / path for path in sources]])
        compiled = {str(p.relative_to(classes)).replace(os.sep, "/"): read_regular(p.resolve(strict=True), 4 * 1024 * 1024)
                    for p in sorted(classes.rglob("*")) if p.is_file()}
        roots = [path[len("source/"):-len(".java")] for path in sources]
        combined, preservation = merge_classes(originals, amended, compiled, roots)
        final_raw = encode_jar(combined)
        final_path = run.write("hepta-027-classes.jar", final_raw)
        run.command("actual-overlay-javap", [java, "-m", "jdk.jdeps/com.sun.tools.javap.Main", "-p", "-s",
                    "-classpath", final_path, *[root.replace("/", ".") for root in roots]], 60)
        require(read_regular(entry, len(entry_raw)) == entry_raw, "build entry changed")
        require(read_regular(jar_path, len(jar_raw)) == jar_raw and read_regular(sdk_path, len(sdk_raw)) == sdk_raw,
                "original JAR/SDK changed during build")
        require(snapshot_sources(java_root) == (manifest_raw, source_bytes), "source inputs changed during build")
        require(no_sources.is_dir() and not list(no_sources.iterdir()), "explicit sourcepath changed during build")
        require(all(read_regular(Path(path), len(raw)) == raw for path, raw in tool_bytes.items()), "JDK inputs changed")
        report.update({"passed": True, "complete_java_overlay_compiled": True, "target_bytecode_major": 52,
                       "language_source": 8, "source_encoding": "UTF-8", "compiler_locale": "C",
                       "empty_sourcepath_verified": True, "jdk_release_platform": 8,
                       "android_classpath_first": pin(sdk_raw), "android_jar_is_java_bootstrap": False,
                       "output_jar": pin(final_raw), "amendment": patch_report, "preservation": preservation,
                       "original_inputs_unchanged": True, "production_sources_compiled": len(sources)})
    except Exception as exc:
        report["error"] = {"class": type(exc).__name__, "message": str(exc)}
    if run is not None:
        report["commands"] = run.records
        raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        run.write("RESULT.json", raw)
        if report["passed"]:
            run.write("BUILD-COMPLETE.json", (json.dumps({"result": pin(raw), "jar": report["output_jar"]}, sort_keys=True) + "\n").encode())
    print(json.dumps({"passed": report["passed"], "output": str(args.out), "error": report.get("error"),
                      "android_executed": False, "apk_built": False}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
