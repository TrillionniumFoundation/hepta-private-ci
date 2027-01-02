#!/usr/bin/env python3
"""Read-only inventory of exact 026 APK/JAR; no automatic removal or execution."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import zipfile

PARENT = (9854, "4306751177509fc35f144a1cbc2b62abc51698f7e2adde479bd361cd5346d2ca")
JAR = (8343561, "860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91")
APK = (58918768, "7f6ede0756bab4a3efd980ee90527cff41b1c3821bdc9367b70ddd3b52f59265")
MATCH = re.compile(r"llama|gguf|gemma|litert|geniex|qwen|mobi04|mobi05|mini.?cpm|mini5|vlm|gui.?owl|sico|bonsai|orvena|nanbeige|lfm[23]|bolt|spark|model.import|model.receive|mini47|hepta_owned_force", re.I)
PAYLOAD = re.compile(r"(?:lib[A-Za-z0-9_.+-]+\.so|[A-Za-z0-9_./+-]+\.(?:gguf|litertlm))")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def read(path, expected=None):
    path = Path(path).absolute()
    need(path.resolve(strict=True) == path, "symlink input component")
    with os.fdopen(os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)), "rb") as stream:
        a = os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and 0 < a.st_size <= 128 * 1024 * 1024, "bounded regular input required")
        raw = stream.read(128 * 1024 * 1024 + 1)
        b = os.fstat(stream.fileno())
    fields = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    need(fields(a) == fields(b) and len(raw) == a.st_size, "input changed while reading")
    if expected is not None:
        need((len(raw), sha(raw)) == tuple(expected), "fixed pin differs: " + str(path))
    return raw


def zip_items(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.infolist()
        need(0 < len(rows) <= 20000 and sum(v.file_size for v in rows) <= 512 * 1024 * 1024, "ZIP size bound")
        need(len({v.filename for v in rows}) == len(rows), "duplicate ZIP member")
        out = {}
        for v in rows:
            name = v.filename
            need(name and not name.startswith("/") and "\\" not in name and "\x00" not in name
                 and all(p not in ("", ".", "..") for p in name.rstrip("/").split("/")), "unsafe ZIP name")
            need(not stat.S_ISLNK(v.external_attr >> 16) and not v.flag_bits & 1
                 and v.file_size <= 128 * 1024 * 1024, "unsupported ZIP member")
            if not v.is_dir():
                out[name] = archive.read(v)
                need(len(out[name]) == v.file_size, "ZIP length differs")
        return out


def class_references(raw):
    pos = 0
    def take(n):
        nonlocal pos
        need(0 <= n <= len(raw) - pos, "truncated class")
        part = raw[pos:pos+n]
        pos += n
        return part
    def u1(): return take(1)[0]
    def u2(): return struct.unpack(">H", take(2))[0]
    def u4(): return struct.unpack(">I", take(4))[0]
    need(u4() == 0xCAFEBABE, "class magic")
    minor, major, count = u2(), u2(), u2()
    cp, index = [None] * count, 1
    while index < count:
        tag = u1()
        if tag == 1: cp[index] = (tag, take(u2()))
        elif tag in (3, 4): cp[index] = (tag, take(4))
        elif tag in (5, 6):
            cp[index] = (tag, take(8)); index += 1
        elif tag in (7, 8, 16, 19, 20): cp[index] = (tag, u2())
        elif tag in (9, 10, 11, 12, 17, 18): cp[index] = (tag, u2(), u2())
        elif tag == 15: cp[index] = (tag, u1(), u2())
        else: raise ValueError("unsupported constant tag " + str(tag))
        index += 1
    def item(i, tag):
        need(0 < i < count and cp[i] is not None and cp[i][0] == tag, "constant type")
        return cp[i]
    def utf(i): return item(i, 1)[1].decode("utf-8", "replace")
    def classname(i): return utf(item(i, 7)[1])
    flags, this, superclass = u2(), u2(), u2()
    name = classname(this)
    need(re.fullmatch(r"[A-Za-z0-9_$/-]+", name) is not None, "class name encoding")
    interfaces = [classname(u2()) for _ in range(u2())]
    def attributes():
        rows = []
        for _ in range(u2()):
            key, length = utf(u2()), u4()
            rows.append((key, take(length)))
        return rows
    def members():
        rows = []
        for _ in range(u2()):
            access, member, desc = u2(), utf(u2()), utf(u2())
            attributes()
            rows.append({"access": access, "name": member, "descriptor": desc})
        return rows
    fields, methods, attrs = members(), members(), attributes()
    need(pos == len(raw), "trailing class bytes")
    refs, calls, matches = set(), [], set()
    for value in cp[1:]:
        if value is None: continue
        if value[0] == 7: refs.add(utf(value[1]))
        if value[0] in (9, 10, 11):
            nt = item(value[2], 12)
            calls.append({"tag": value[0], "owner": classname(value[1]), "name": utf(nt[1]), "descriptor": utf(nt[2])})
        if value[0] == 1:
            text = value[1].decode("utf-8", "replace")
            if MATCH.search(text) or PAYLOAD.search(text): matches.add(text)
    for value in fields + methods + calls:
        refs.update(re.findall(r"L([^;]+);", value["descriptor"]))
    normalized = set()
    for value in refs:
        normalized.update(re.findall(r"L([^;]+);", value) if value.startswith("[") else [value])
    return {"name": name, "major": major, "minor": minor, "access": flags,
            "superclass": classname(superclass) if superclass else None, "interfaces": interfaces,
            "source_file": [utf(struct.unpack(">H", b)[0]) for k, b in attrs if k == "SourceFile" and len(b) == 2],
            "fields": fields, "methods": methods, "class_references": sorted(normalized - {name}),
            "constant_pool_member_references": calls, "review_string_matches": sorted(matches), **pin(raw)}


def emit(root, name, raw):
    target = root / name
    with target.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need(read(target, (len(raw), sha(raw))) == raw, "output readback differs")
    return {"path": str(target), **pin(raw)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-result", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    original = {str(a.parent_result.absolute()): read(a.parent_result, PARENT)}
    parent = json.loads(next(iter(original.values())))
    need(parent["schema"] == "hepta026.qualified-jar-unsigned-build.v1" and parent["pass"] is True
         and parent["version_code"] == 568766026 and parent["signed"] is False, "fixed original build scope")
    for field, expected in (("compiled_jar", JAR), ("apk", APK)):
        ref = parent[field]
        need((ref["bytes"], ref["sha256"]) == expected, "original artifact pin")
        original[ref["path"]] = read(ref["path"], expected)
    out = a.out.absolute()
    need(not out.exists() and not out.is_symlink() and out.parent.resolve(strict=True) == out.parent, "fresh ordinary output")
    protected = [Path(v).resolve().parent for v in original] + [Path(__file__).resolve().parent]
    need(all(out != d and out not in d.parents and d not in out.parents for d in protected), "separate output root required")
    apk, jar = zip_items(original[parent["apk"]["path"]]), zip_items(original[parent["compiled_jar"]["path"]])
    classes = {}
    for name, raw in jar.items():
        if name.endswith(".class"):
            row = class_references(raw)
            need(name == row["name"] + ".class" and row["name"] not in classes, "class path identity")
            classes[row["name"]] = row
    incoming = {name: [] for name in classes}
    for owner, row in classes.items():
        for target in row["class_references"]:
            if target in incoming: incoming[target].append(owner)
    hits = {name: {"matching_strings": row["review_string_matches"], "incoming_class_references": sorted(incoming[name])}
            for name, row in classes.items() if MATCH.search(name) or row["review_string_matches"]}
    payload_refs = {}
    for owner, row in classes.items():
        for text in row["review_string_matches"]:
            for value in PAYLOAD.findall(text): payload_refs.setdefault(value, set()).add(owner)
    out.mkdir(mode=0o700)
    outputs = {"apk": emit(out, "APK-INVENTORY.json", encoded({k: pin(v) for k, v in sorted(apk.items())})),
               "classes": emit(out, "JAR-CLASS-REFERENCES.json", encoded(classes)),
               "legacy_review_candidates": emit(out, "LEGACY-REVIEW-CANDIDATES.json", encoded(hits)),
               "payload_references": emit(out, "LITERAL-PAYLOAD-REFERENCES.json", encoded({
                   k: {"jar_classes": sorted(v), "matching_apk_entries": [n for n in apk if n == k or Path(n).name == k]}
                   for k, v in sorted(payload_refs.items())}))}
    for path, raw in original.items(): need(read(path, (len(raw), sha(raw))) == raw, "original changed after inventory")
    result = {"schema": "hepta.026-retirement-static-inventory.v1", "inventory_complete": True,
              "scope": "HOST_READ_ONLY_FIXED026", "input_files": [{"path": k, **pin(v)} for k, v in original.items()],
              "apk_entries": len(apk), "jar_entries": len(jar), "class_count": len(classes), "outputs": outputs,
              "retirement_qualified": False, "files_deleted": 0, "phone_operations": 0, "business_qualification": False,
              "limitations": ["Constant-pool metadata includes unexecuted code and is not a liveness proof.",
                  "App-private received weights, external runtime APKs and caches are not observed.",
                  "DEX is hashed but not parsed. Reflection or dynamically constructed names are not proved absent.",
                  "No automatic removal. Shared HCSN, QNN, HIA, display, OCR and cleanup dependencies require independent preservation."]}
    identity = emit(out, "RESULT.json", encoded(result))
    print(json.dumps({"inventory_complete": True, "result": identity, "retirement_qualified": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
