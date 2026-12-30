#!/usr/bin/env python3
"""Rebuild the exact 018 JAR from an authorized frozen 017 binary baseline.

This is an incremental JAR recipe, not a complete source build or an APK signer.
External dependencies are identified by digest and are not distributed here.
"""
import argparse
import importlib.util
import struct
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


def load_checker(path):
    spec = importlib.util.spec_from_file_location("hepta018_exact_class_closure", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def class_header(b):
    p = 8
    n = struct.unpack_from(">H", b, p)[0]
    p += 2
    cp = [None] * n
    i = 1
    while i < n:
        t = b[p]
        p += 1
        if t == 1:
            length = struct.unpack_from(">H", b, p)[0]
            p += 2
            cp[i] = b[p:p + length].decode("utf-8", "replace")
            p += length
        elif t in (3, 4):
            p += 4
        elif t in (5, 6):
            p += 8
            i += 1
        elif t in (7, 8, 16, 19, 20):
            cp[i] = (t, struct.unpack_from(">H", b, p)[0])
            p += 2
        elif t in (9, 10, 11, 12, 17, 18):
            p += 4
        elif t == 15:
            p += 3
        else:
            raise ValueError("class tag " + str(t))
        i += 1
    flags, owner, parent, count = struct.unpack_from(">4H", b, p)
    p += 8
    interfaces = [cp[cp[struct.unpack_from(">H", b, p + 2 * k)[0]][1]]
                  for k in range(count)]
    return {"major": struct.unpack_from(">H", b, 6)[0], "access": flags,
            "name": cp[cp[owner][1]], "superclass": cp[cp[parent][1]] if parent else None,
            "interfaces": interfaces}


def strict_abi(old, new, checker):
    rows = []
    require(set(old) <= set(new), "old class deleted")
    for name in sorted(old):
        if old[name] == new[name]:
            continue
        require(class_header(old[name]) == class_header(new[name]),
                "class header changed: " + name)
        a, b = checker.parse(old[name]), checker.parse(new[name])
        for kind in ("fields", "methods"):
            present = {(m["name"], m["descriptor"], m["access"]) for m in b[kind]}
            lost = [m for m in a[kind] if not m["access"] & 2
                    and (m["name"], m["descriptor"], m["access"]) not in present]
            require(not lost, "old nonprivate " + kind + " changed: " + name)
        rows.append({"class": name, "all_old_nonprivate_members_preserved": True})
    return {"pass": True, "member_exemptions": 0, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-jar", type=Path, required=True)
    parser.add_argument("--java-home", type=Path, required=True)
    parser.add_argument("--deps-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    mobile = Path(__file__).resolve().parents[2]
    config = json.loads((mobile / "BUILD_INPUTS_018.json").read_text())
    require(config["schema"] == "hepta018.public-incremental-jar-inputs.v1", "schema")
    parent = pinned(args.base_jar, config["parent_jar"]["sha256"])
    java = pinned(args.java_home / "bin/java", config["java_sha256"])
    javac = pinned(args.java_home / "bin/javac", config["javac_sha256"])
    android = pinned(args.deps_dir / "android.jar", config["android_jar_sha256"])
    deps = [pinned(args.deps_dir / row["name"], row["sha256"])
            for row in config["compiler_dependencies"]]
    cp = lambda paths: os.pathsep.join(map(str, paths))
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    empty = out / "empty-sourcepath"
    empty.mkdir()
    commands = []

    def save(name, value):
        (out / name).write_text(json.dumps(value, indent=2) + "\n")

    def run(label, argv):
        argv = list(map(str, argv))
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=120, check=False)
        (out / (label + ".stdout")).write_bytes(result.stdout)
        (out / (label + ".stderr")).write_bytes(result.stderr)
        commands.append({"label": label, "argv": argv, "returncode": result.returncode})
        require(result.returncode == 0,
                label + ": " + result.stderr.decode(errors="replace")[-5000:])
        return result.stdout

    original = read_jar(parent)
    require(len(original) == config["parent_class_count"], "parent class count")
    merged = dict(original)
    declared = set()
    group_results = []
    for group in config["source_groups"]:
        label = group["id"]
        stage = out / label
        classes, hooks = stage / "classes", stage / "hook-classes"
        classes.mkdir(parents=True)
        hooks.mkdir()
        hook_outputs = {}
        for spec in group["method_hooks"]:
            name = spec["class"]
            require(name not in declared, "overlapping hook owner")
            require(digest(original[name]) == spec["input_sha256"], "hook preimage")
            before, after = stage / (spec["id"] + "-before.class"), hooks / name
            before.write_bytes(original[name])
            after.parent.mkdir(parents=True, exist_ok=True)
            tool = pinned(mobile / spec["tool"], spec["tool_sha256"])
            tc = stage / (spec["id"] + "-tool")
            tc.mkdir()
            run(label + "-" + spec["id"] + "-javac",
                [javac, *EXPORTS, "-d", tc, tool])
            argv = [java, *EXPORTS, "-cp", tc, spec["main_class"], before, after]
            if spec["pass_preimage_argument"]:
                argv.append(spec["input_sha256"])
            run(label + "-" + spec["id"] + "-transform", argv)
            require(digest(after.read_bytes()) == spec["output_sha256"], "hook output")
            if spec["separate_inverse"]:
                run(label + "-" + spec["id"] + "-inverse", [*argv, "verify"])
            hook_outputs[name] = after.read_bytes()
        sources = [pinned(mobile / row["path"], row["sha256"])
                   for row in group["sources"]]
        mode = group["compile_mode"]
        if mode == "source8_target8_debug":
            isolated = stage / "source" / "src"
            isolated.mkdir(parents=True)
            copied = []
            for row, source in zip(group["sources"], sources):
                target = isolated / row["path"].removeprefix("source/src/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
                copied.append(target)
            argv = [javac, "-encoding", "UTF-8", "-source", "8", "-target", "8", "-g",
                    "-cp", cp([parent, android, *deps]), "-sourcepath", isolated,
                    "-d", classes, *copied]
        else:
            require(mode == "release8_no_implicit", "undeclared compiler mode")
            argv = [javac, "--release", "8", "-encoding", "UTF-8", "-proc:none",
                    "-implicit:none", "-sourcepath", empty,
                    "-cp", cp([android, hooks, parent, *deps]), "-d", classes, *sources]
        run(label + "-javac", argv)
        compiled = {p.relative_to(classes).as_posix(): p.read_bytes()
                    for p in classes.rglob("*.class")}
        families = {row["path"].removeprefix("source/src/").removesuffix(".java")
                    for row in group["sources"]}
        require({family(n) for n in compiled} == families, "undeclared source family")
        if label == "flight_monitor_deadline":
            spec = config["flight_method_verifier"]
            tool = pinned(mobile / spec["path"], spec["sha256"])
            tc = stage / "method-verifier"
            tc.mkdir()
            run(label + "-verifier-javac", [javac, *EXPORTS, "-d", tc, tool])
            proof = json.loads(run(label + "-method-boundary",
                                   [java, *EXPORTS, "-cp", tc, "PrepareClassDelta", parent, classes]))
            require(proof["pass"], "Flight method boundary")
        generated = dict(compiled)
        require(not set(generated) & set(hook_outputs), "hook/generated class collision")
        generated.update(hook_outputs)
        selected = group["selected_class_delta"]
        for name, spec in selected.items():
            require(name not in declared and name in generated, "missing/overlapping class")
            require(digest(generated[name]) == spec["sha256"]
                    and len(generated[name]) == spec["bytes"], "class differs: " + name)
            old_digest = digest(original[name]) if name in original else None
            require(old_digest == spec["parent_sha256"], "selected parent differs")
            require(class_header(generated[name])["name"] + ".class" == name, "entry owner")
            merged[name] = generated[name]
            declared.add(name)
        require(set(hook_outputs) <= set(selected), "hook not in selected delta")
        group_results.append({"id": label, "compiled_classes": len(compiled),
                              "method_hooks": len(hook_outputs), "selected_classes": len(selected),
                              "discarded_compilation_outputs": sorted(set(compiled) - set(selected))})
    actual = {n for n in merged if n not in original or merged[n] != original[n]}
    require(actual == declared, "declared exact class delta differs")
    require(all(merged[n] == b for n, b in original.items() if n not in declared),
            "unrelated parent class changed")
    spec = config["exact_overlay_checker"]
    checker = load_checker(pinned(mobile / spec["path"], spec["sha256"]))
    abi = strict_abi(original, merged, checker)
    save("STRICT-ABI.json", abi)
    closure = checker.verify(original, merged, declared, [])
    require(closure["pass"], "exact accessor closure")
    save("ACCESSOR-CLOSURE.json", closure)
    require(len(merged) == config["final_class_count"], "final class count")
    missing = [n for n in original if family(n) in config["missing_source_families"]]
    require(len(missing) == 64 and all(merged[n] == original[n] for n in missing),
            "known missing-source class changed")
    jar = out / "compiled-app.jar"
    write_jar(jar, merged)
    require(digest(jar.read_bytes()) == config["final_jar"]["sha256"],
            "whole JAR differs from qualified018")
    require(jar.stat().st_size == config["final_jar"]["bytes"], "whole JAR size differs")
    spec = config["lambda_verifier"]
    tool = pinned(mobile / spec["path"], spec["sha256"])
    tv = out / "lambda-verifier"
    tv.mkdir()
    run("lambda-javac", [javac, *EXPORTS, "-d", tv, tool])
    lambdas = json.loads(run("lambda-closure",
                            [java, *EXPORTS, "-cp", tv, "Verify018PrivateLambdaClosure", parent, jar]))
    require(lambdas["pass"], "private lambda closure")
    report = {"schema": "hepta018.public-incremental-jar-build.v1", "pass": True,
              "parent_jar_sha256": config["parent_jar"]["sha256"],
              "final_jar_sha256": digest(jar.read_bytes()), "final_jar_bytes": jar.stat().st_size,
              "classes": len(merged), "selected_delta_classes": len(declared),
              "parent_classes_byte_identical": sum(merged[n] == b for n, b in original.items()),
              "known_missing_source_classes_preserved": len(missing), "source_groups": group_results,
              "strict_abi": {"pass": True, "member_exemptions": 0},
              "accessor_closure": {"pass": True, "renaming_allowed": False,
                                   "old_accessors_checked": closure["checked_old_accessor_count"]},
              "lambda_closure": lambdas, "commands": commands,
              "full_source_build": False, "apk_built": False, "phone_calls": 0,
              "native_calls": 0, "business_success_claimed": False}
    save("RESULT.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "commands"}))


if __name__ == "__main__":
    main()
