#!/usr/bin/env python3
"""Rebuild the exact 017 JAR from an authorized frozen 016 binary baseline.

This is an incremental JAR recipe, not a complete source build or an APK signer.
External dependencies are identified by digest and are not distributed here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile


EXPORTS = [
    "--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
    "--add-exports", "java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED",
    "--add-exports", "java.base/jdk.internal.org.objectweb.asm.util=ALL-UNNAMED",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected):
    path = Path(path).resolve(strict=True)
    require(path.is_file(), "regular file required: " + str(path))
    require(digest(path.read_bytes()) == expected, "SHA256 differs: " + str(path))
    return path


def read_jar(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate JAR member")
        require(all(n.endswith(".class") for n in names), "class-only baseline required")
        return {n: archive.read(n) for n in names}


def write_jar(path, entries):
    with zipfile.ZipFile(path, "x") as archive:
        for name, raw in sorted(entries.items()):
            require(not name.startswith("/") and ".." not in Path(name).parts,
                    "unsafe JAR member")
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)


def family(name):
    return name.removesuffix(".class").split("$", 1)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-jar", type=Path, required=True)
    parser.add_argument("--java-home", type=Path, required=True)
    parser.add_argument("--deps-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    mobile = Path(__file__).resolve().parents[2]
    config = json.loads((mobile / "BUILD_INPUTS_017.json").read_text())
    parent = pinned(args.base_jar, config["parent_jar"]["sha256"])
    java = pinned(args.java_home / "bin/java", config["java_sha256"])
    javac = pinned(args.java_home / "bin/javac", config["javac_sha256"])
    android = pinned(args.deps_dir / "android.jar", config["android_jar_sha256"])
    deps = [pinned(args.deps_dir / row["name"], row["sha256"])
            for row in config["compiler_dependencies"]]
    source = [pinned(mobile / row["path"], row["sha256"])
              for row in config["compile_sources"]]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    commands = []

    def run(label, argv):
        argv = list(map(str, argv))
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=120, check=False)
        (out / (label + ".stdout")).write_bytes(result.stdout)
        (out / (label + ".stderr")).write_bytes(result.stderr)
        commands.append({"label": label, "argv": argv, "returncode": result.returncode})
        require(result.returncode == 0,
                label + ": " + result.stderr.decode(errors="replace")[-4000:])
        return result.stdout

    original = read_jar(parent)
    require(len(original) == 2704, "frozen016 class count differs")
    classes = out / "classes"
    empty = out / "empty-sourcepath"
    classes.mkdir()
    empty.mkdir()
    classpath = os.pathsep.join(map(str, [android, *deps, parent]))
    run("javac", [javac, "--release", "8", "-encoding", "UTF-8", "-proc:none",
                  "-implicit:none", "-sourcepath", empty, "-cp", classpath,
                  "-d", classes, *source])
    compiled = {p.relative_to(classes).as_posix(): p.read_bytes()
                for p in classes.rglob("*.class")}
    families = {row["path"].removeprefix("source/src/").removesuffix(".java")
                for row in config["compile_sources"]}
    require(len(compiled) == 17 and {family(n) for n in compiled} == families,
            "undeclared compilation output")
    replaced = {n for n in original if family(n) in families}
    require(replaced <= set(compiled), "old family class removed")
    merged = {n: raw for n, raw in original.items() if n not in replaced}
    merged.update(compiled)
    inverse_results = {}
    transform_names = set()
    for spec in config["method_transforms"]:
        name = spec["class"]
        transform_names.add(name)
        require(digest(original[name]) == spec["input_sha256"], "ASM preimage differs")
        stage = out / spec["id"]
        tool_classes = stage / "tool-classes"
        tool_classes.mkdir(parents=True)
        before, after = stage / "before.class", stage / "after.class"
        before.write_bytes(original[name])
        tool = pinned(mobile / spec["tool"], spec["tool_sha256"])
        verifier = pinned(mobile / spec["verifier"], spec["verifier_sha256"])
        run(spec["id"] + "-tool-javac", [javac, *EXPORTS, "-d", tool_classes, tool])
        run(spec["id"] + "-transform", [java, *EXPORTS, "-cp", tool_classes,
                                       spec["main_class"], before, after])
        require(digest(after.read_bytes()) == spec["output_sha256"], "ASM output differs")
        merged[name] = after.read_bytes()
        run(spec["id"] + "-verifier-javac",
            [javac, *EXPORTS, "-cp", tool_classes, "-d", tool_classes, verifier])
        proof = json.loads(run(spec["id"] + "-inverse-check",
                               [java, *EXPORTS, "-cp", tool_classes,
                                spec["verifier_main"], before, after]))
        require(proof["pass"], "inverse ASM preservation failed")
        inverse_results[spec["id"]] = proof
    allowed = replaced | transform_names
    require(all(merged[n] == raw for n, raw in original.items() if n not in allowed),
            "unrelated baseline class changed")
    require(len(merged) == 2719 and set(original) <= set(merged), "class inventory differs")
    jar = out / "compiled-app.jar"
    write_jar(jar, merged)
    actual = digest(jar.read_bytes())
    require(actual == config["final_jar"]["sha256"],
            "whole JAR differs from qualified017; do not use as a release")
    verifier = config["lambda_verifier"]
    tool = pinned(mobile / verifier["path"], verifier["sha256"])
    tv = out / "lambda-verifier"
    tv.mkdir()
    run("lambda-javac", [javac, *EXPORTS, "-d", tv, tool])
    closure = json.loads(run("lambda-closure", [java, *EXPORTS, "-cp", tv,
                                               "VerifyPrivateLambdaClosure", parent, jar]))
    require(closure["pass"], "private lambda closure differs")
    report = {"schema": "hepta017.public-incremental-jar-build.v1", "passed": True,
              "parent_jar_sha256": config["parent_jar"]["sha256"],
              "final_jar_sha256": actual, "final_jar_bytes": jar.stat().st_size,
              "classes": len(merged), "compiled_overlay_classes": len(compiled),
              "parent_classes_byte_identical": sum(merged[n] == b for n, b in original.items()),
              "inverse_transforms": inverse_results, "lambda_closure": closure,
              "commands": commands, "full_source_build": False, "apk_built": False,
              "phone_calls": 0, "native_calls": 0, "business_success_claimed": False}
    (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "commands"}))


if __name__ == "__main__":
    main()
