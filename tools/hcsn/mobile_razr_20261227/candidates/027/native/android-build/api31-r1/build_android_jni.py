#!/usr/bin/env python3
"""027 HOST build recipe: fixed original head, real Android JNI, no device operations.

capture records a NEW observation of existing authorized inputs; historical pins
are checked separately. build verifies the complete descriptor before any tool
execution. Neither command downloads SDKs, replaces libraries or executes ARM.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import stat
import struct
import subprocess
import sys
import time

SCHEMA = "hepta.htp316.android-build-inputs.v1"
BUILD_SCHEMA = "hepta.htp316.android-native-build.v1"
SDK_BUILD = "v2.37.0.250724175447_124859"
TARGET = "aarch64-none-linux-android31"
STEM = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
HEAD = "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
PARAMETERS = (910429, "992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c")
JAVA_PIN = (1619, "73fd24cd9ae921e920416b02bcc7d7309cf125dfad5945f740b10d88cece5ec4")
JNI_GIT = "e90d889b2eb86af4c00cf3849eb9fb34733b98da"
HISTORICAL_GIT = "1b4b567a764b750344ae93598736f7be1e14967a"
SONAME = "libhepta_leased316_htp.so"
PACKAGE = "org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpNative"
JNI_PREFIX = "Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_"
DESCRIPTORS = {
 "nativeAllocate": "(Ljava/lang/String;Ljava/lang/String;[FLjava/lang/String;Ljava/lang/String;Ljava/lang/String;ILjava/lang/String;Ljava/lang/String;J)J",
 "nativeOpen": "(JJJ)Ljava/lang/String;",
 "nativeBeginEvent": "(JJJ)Ljava/lang/String;",
 "nativeDense": "(JI[DJ)Lorg/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative$NativeDense;",
 "nativeRetire": "(J)Ljava/lang/String;",
 "nativeClose": "(J)Ljava/lang/String;",
}
TOOL_ROLES = ("android_clang", "android_ld", "java", "readelf", "nm")
FILE_ROLES = TOOL_ROLES + ("jni_header",)
TREE_ROLES = ("android_sysroot", "android_resource", "qnn_headers")

NATIVE_PINS = {
  "source/htpa_backend.h": [
    2277,
    "5d81310a85b910b01a3d2d41654e0947e7e28c01fa6ceb43e1ee9bc9992466d4"
  ],
  "source/htpa_backend_qnn.c": [
    11415,
    "db0da5215f6be9325565da728ce474132b94d6185b6eac0ba715360fbe0f16db"
  ],
  "source/htpa_bridge.c": [
    21333,
    "ed3db9d870190103b41ceec246607a588e5c3599b169671215f1ed28d77c15da"
  ],
  "source/htpa_bridge.h": [
    1313,
    "a2761cb70883c78439f28179d9b1d5857087bc60ec4d9adf6a7fa278e597e7c3"
  ],
  "source/htpa_scope.c": [
    2053,
    "edd2babfdab481f1678060ba7018e6f2dd6db464fb58c8f9b2300c48f6ecebfd"
  ],
  "source/htpa_scope.h": [
    549,
    "6247bcb6351b45682c6b85eaf9a5cf2f9961046f0c5df02dd33362327afb53f8"
  ],
  "derived-r4/lsq_qnn_bank.c": [
    22379,
    "6b973789f1888bab9accf97412c6864896e9c4f350ef400b3f6af57c9ff137d2"
  ],
  "derived-r4/lsq_qnn_bank.h": [
    3019,
    "23cc433e74196699fe2fab40d3e423d21f67b074b7d0da734fb728cca4333959"
  ],
  "derived-r4/probe_runtime.c": [
    10552,
    "77c3aa39647b11cef11342ab1cec42d9c27da9216c5e888a50ba0e0cbe87e2fb"
  ],
  "derived-r4/probe_runtime.h": [
    1053,
    "428187ce7ee904d0437500a068a883fd472ed788d75ccfed768d119b0c3d2b56"
  ]
}
FROZEN_PINS = {
  "lsq_half.h": [
    1329,
    "7cd1cf7118b269b96cb08fdac6468df327a04370e8ab76809d61a434517d8680"
  ],
  "lsq_model.h": [
    2637,
    "a56223ef85d618f8a2f7def11547a2de14aad739370ce7bde4b95126c8c8cda7"
  ],
  "lsq_output_guard.c": [
    1044,
    "c9861d98973f1b42c38f536fdb5eb681ed5d8d88eb01a3a6b347febf51189022"
  ],
  "lsq_output_guard.h": [
    380,
    "62dbe9eb6203ff055ebbb0d9e0f95bc8fa6a0833f4c6f5c0621b883d7ddef095"
  ],
  "lsq_precision.c": [
    714,
    "38885a774bb0c9592f7285ba22943662367a99f1a37e551f5979fdaad2ca063c"
  ],
  "probe_integrity.c": [
    4725,
    "02499e787404e2f84092947165e7905d81961650a8b21855401d8fe77276ed16"
  ],
  "probe_integrity.h": [
    753,
    "0e934742796578824a21638c04babfcb770d5eb27e6037eca06bed293a622eaf"
  ]
}
RUNTIME_PINS = [
  [
    "arm64",
    "libQnnHtp.so",
    2465168,
    "976c165553748118106773ac3db94f896806c39f49577eb8c95d70c2352bdcb7"
  ],
  [
    "arm64",
    "libQnnHtpPrepare.so",
    69147960,
    "c4535509766ec0e47969a41541d8301907de734529b620381a7d49fa562383db"
  ],
  [
    "arm64",
    "libQnnHtpV79Stub.so",
    713912,
    "e1f604549d645b3c71280a8bed83a71796bc5928013839a837023ddd695c83ce"
  ],
  [
    "arm64",
    "libQnnSystem.so",
    2549880,
    "57ee2bb5c0042a5bb212e79ab185915b3eba07d469ab09725529210b4a11b84b"
  ],
  [
    "dsp",
    "libQnnHtpV79.so",
    12455388,
    "df08dd31e5cb9d257d8afcf9ff3b542cf93bf0e05a16262f37e893bbb110a9d8"
  ],
  [
    "dsp",
    "libQnnHtpV79Skel.so",
    9452344,
    "73ef9a1740e89e6abb858bee54b19f0d6c2a1f26a64399a14d51609d94ed8bc1"
  ],
  [
    "arm64",
    "libHeptaFp32Prepare.so",
    249792,
    "c50f671416f3f66873365708facfde9264786ee8a23739a87c6e783066b3897f"
  ],
  [
    "dsp",
    "libHeptaFp32Htp.so",
    1220984,
    "84bcbaad66a2f390e4ef5f8bb889ae3c538691696d11a06ff293b16b04a9a9d2"
  ]
]

class Refused(RuntimeError):
    pass

def need(value, why):
    if not value:
        raise Refused(why)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def unique_object(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate JSON key: " + key)
        out[key] = value
    return out

def parse_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(Refused("nonfinite JSON")))

def regular_bytes(path, maximum=16*1024*1024):
    with Path(path).open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum,
             "ordinary bounded input: " + str(path))
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    need(len(raw) == before.st_size == after.st_size and len(raw) <= maximum,
         "input changed while reading: " + str(path))
    return raw

def file_identity(path):
    path = Path(path).absolute()
    resolved = path.resolve(strict=True)
    count = 0
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode), "ordinary file required: " + str(path))
        while True:
            block = stream.read(1024*1024)
            if not block:
                break
            count += len(block)
            hasher.update(block)
        after = os.fstat(stream.fileno())
    need(count == before.st_size == after.st_size and
         path.resolve(strict=True) == resolved, "input changed: " + str(path))
    return {"path": str(path), "resolved_path": str(resolved), "bytes": count,
            "sha256": hasher.hexdigest()}

def pin_bytes(raw, pin, label):
    need(type(pin[0]) is int and (len(raw), digest(raw)) == tuple(pin),
         "fixed byte identity mismatch: " + label)

def write_new(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def valid_relative(value):
    need(type(value) is str and value and "\0" not in value and "\n" not in value,
         "ordinary inventory path")
    path = Path(value)
    need(not path.is_absolute() and all(x not in ("", ".", "..") for x in value.split("/")),
         "inventory path escapes root")
    return path

def tree_snapshot(root):
    root = Path(root).resolve(strict=True)
    need(root.is_dir(), "SDK tree required: " + str(root))
    entries = []
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in sorted(dirs + names):
            path = Path(directory) / name
            relative = str(path.relative_to(root))
            valid_relative(relative)
            item = path.lstat()
            if stat.S_ISDIR(item.st_mode):
                continue
            if stat.S_ISLNK(item.st_mode):
                resolved = path.resolve(strict=True)
                need(resolved.is_relative_to(root), "SDK symlink escapes declared tree: " + relative)
                row = {"relative": relative, "kind": "symlink", "target": os.readlink(path),
                       "resolved_relative": str(resolved.relative_to(root)),
                       "directory": resolved.is_dir()}
                if not resolved.is_dir():
                    ident = file_identity(path)
                    row.update(bytes=ident["bytes"], sha256=ident["sha256"])
                entries.append(row)
            else:
                need(stat.S_ISREG(item.st_mode), "SDK special file refused: " + relative)
                ident = file_identity(path)
                entries.append({"relative": relative, "kind": "file",
                                "bytes": ident["bytes"], "sha256": ident["sha256"]})
            need(len(entries) <= 250000, "bounded explicit SDK inventory")
    entries.sort(key=lambda x: x["relative"])
    need(entries and len({x["relative"] for x in entries}) == len(entries),
         "nonempty unique SDK inventory")
    return {"root": str(root), "entries": entries, "inventory_sha256": digest(encoded(entries))}

def known_input_checks(paths, runtime_paths, historical_path):
    raw = regular_bytes(historical_path)
    need(git_blob(raw) == HISTORICAL_GIT, "exact historical 018 input manifest required")
    historical = parse_json(raw)
    need(historical["schema"] == "hepta018.public-dual-mode-native-inputs.v1",
         "historical input schema")
    matched = []
    for role, old_name in (("android_clang", "clang"), ("android_ld", "lld")):
        item = file_identity(paths[role])
        expected = historical["external_arm64_tool_pins"][old_name]
        need((item["bytes"], item["sha256"]) == (expected["bytes"], expected["sha256"]),
             "original Android tool identity: " + role)
        matched.append({"role": role, **item})
    jni = file_identity(paths["jni_header"])
    need(jni["sha256"] == historical["jni_header_sha256"], "historical real JNI header identity")
    matched.append({"role": "jni_header", **jni})
    for item in historical["qnn_headers"]:
        path = paths["qnn_headers"] / valid_relative(item["path"])
        actual = file_identity(path)
        need((actual["bytes"], actual["sha256"]) == (item["bytes"], item["sha256"]),
             "historical QNN header: " + item["path"])
        matched.append({"role": "qnn_header", **actual})
    for name in ("crtbegin_so.o", "crtend_so.o"):
        path = paths["android_sysroot"] / "usr/lib/aarch64-linux-android/31" / name
        actual = file_identity(path)
        expected = historical["external_arm64_tool_pins"][name]
        need((actual["bytes"], actual["sha256"]) == (expected["bytes"], expected["sha256"]),
             "original API31 startup object: " + name)
        matched.append({"role": "android_crt", **actual})
    build_id = regular_bytes(paths["qnn_headers"] / "QnnSdkBuildId.h", 8192)
    need(SDK_BUILD.encode() in build_id, "exact original QNN SDK build id")
    libraries = []
    for domain, name, size, expected_sha in RUNTIME_PINS:
        actual = file_identity(runtime_paths[name])
        need((actual["bytes"], actual["sha256"]) == (size, expected_sha),
             "frozen runtime artifact: " + name)
        libraries.append({"domain": domain, "name": name, **actual,
                          "elf_observation": basic_elf(regular_bytes(runtime_paths[name], 128*1024*1024))})
        expected_machine = 183 if domain == "arm64" else 164
        need(libraries[-1]["elf_observation"]["machine"] == expected_machine,
             "frozen runtime architecture: " + name)
    return {"historical_manifest": file_identity(historical_path), "matched": matched,
            "runtime": libraries}

def separate_output(output, original_roots):
    output=Path(output).resolve()
    for root in original_roots:
        original=Path(root).resolve()
        need(output!=original and not output.is_relative_to(original) and
             not original.is_relative_to(output),"output overlaps an original input")
    return output

def capture(locations_file, output):
    raw = regular_bytes(locations_file)
    locations = parse_json(raw)
    need(set(locations) == {"schema", "paths", "runtime", "historical_inputs"} and
         locations["schema"] == "hepta.htp316.android-build-locations.v1", "explicit location schema")
    required = set(FILE_ROLES + TREE_ROLES)
    need(required <= set(locations["paths"]) <= required | {"jni_md_header"}, "exact build path roles")
    paths = {name: (Path(value).resolve(strict=True) if name in TREE_ROLES else Path(value).absolute())
             for name, value in locations["paths"].items()}
    need(set(locations["runtime"]) == {row[1] for row in RUNTIME_PINS}, "exact eight runtime locations")
    runtime = {name: Path(value).absolute() for name, value in locations["runtime"].items()}
    historical = Path(locations["historical_inputs"]).absolute()
    protected=[paths[name] for name in TREE_ROLES]
    protected += [value.resolve().parent for name,value in paths.items() if name not in TREE_ROLES]
    protected += [value.resolve().parent for value in runtime.values()]
    protected.append(historical.resolve().parent)
    output=separate_output(output,protected)
    # No compiler or shell is invoked during capture.
    checks = known_input_checks(paths, runtime, historical)
    files = {name: file_identity(paths[name]) for name in paths if name not in TREE_ROLES}
    for role in TOOL_ROLES:
        need(os.access(paths[role], os.X_OK), "executable declared tool: " + role)
    trees = {name: tree_snapshot(paths[name]) for name in TREE_ROLES}
    data = {"schema": SCHEMA, "scope": "NEW_HOST_INPUT_OBSERVATION_NOT_AN_ANDROID_BUILD",
            "created_unix_ns": time.time_ns(), "fresh_snapshot": True,
            "historical_complete_inventory_claimed": False, "sdk_build": SDK_BUILD,
            "target": TARGET, "model_sha256": STEM, "phone_head_sha256": HEAD,
            "locations_sha256": digest(raw), "files": files, "trees": trees,
            "known_pins": checks, "device_operations": 0, "commands_executed": 0,
            "host_system_libraries_fully_hermetic": False}
    # A changed tree/file during capture is rejected before publishing the descriptor.
    verify_descriptor(data)
    write_new(output, encoded(data))
    return {"descriptor": file_identity(output), "captured": True,
            "android_build_executed": False, "device_operations": 0}

def verify_descriptor(data):
    need(data["schema"] == SCHEMA and data["sdk_build"] == SDK_BUILD and
         data["target"] == TARGET and data["model_sha256"] == STEM and
         data["phone_head_sha256"] == HEAD, "descriptor fixed build identity")
    need(data.get("fresh_snapshot") is True and
         data.get("historical_complete_inventory_claimed") is False,
         "new observation must not claim historical complete identity")
    need(set(FILE_ROLES) <= set(data["files"]) <= set(FILE_ROLES) | {"jni_md_header"},
         "descriptor file roles")
    need(set(data["trees"]) == set(TREE_ROLES), "descriptor tree roles")
    paths = {}
    for name, expected in data["files"].items():
        actual = file_identity(expected["path"])
        need(actual == expected, "descriptor file changed: " + name)
        paths[name] = Path(expected["path"])
    for name, expected in data["trees"].items():
        actual = tree_snapshot(expected["root"])
        need(actual == expected, "descriptor SDK tree changed: " + name)
        paths[name] = Path(expected["root"])
    runtime = {item["name"]: Path(item["path"]) for item in data["known_pins"]["runtime"]}
    need(len(runtime) == len(RUNTIME_PINS), "descriptor runtime duplicate or absence")
    actual = known_input_checks(paths, runtime, data["known_pins"]["historical_manifest"]["path"])
    need(actual == data["known_pins"], "known pinned inputs changed since observation")
    return paths

def basic_elf(raw):
    need(len(raw) >= 52 and raw[:4] == b"\x7fELF" and raw[5] == 1 and raw[6] == 1,
         "little-endian ELF required")
    kind = raw[4]
    need(kind in (1, 2) and len(raw) >= (64 if kind == 2 else 52), "ELF class/header")
    return {"class": 64 if kind == 2 else 32, "type": struct.unpack_from("<H", raw, 16)[0],
            "machine": struct.unpack_from("<H", raw, 18)[0],
            "flags": struct.unpack_from("<I", raw, 48 if kind == 2 else 36)[0]}

def shared_elf(raw):
    info = basic_elf(raw)
    need(info["class"] == 64 and info["machine"] == 183 and info["type"] == 3,
         "new JNI must be ELF64 AArch64 shared object")
    need(struct.unpack_from("<Q", raw, 24)[0] == 0, "JNI cannot be a standalone executable")
    phoff = struct.unpack_from("<Q", raw, 32)[0]
    entry_size, count = struct.unpack_from("<HH", raw, 54)
    need(entry_size == 56 and 1 <= count <= 128 and phoff + entry_size*count <= len(raw),
         "bounded ELF program headers")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, phoff+i*entry_size) for i in range(count)]
    loads = []
    for kind, flags, offset, virtual, physical, filesz, memsz, alignment in programs:
        if kind == 1:
            need(filesz <= memsz and offset+filesz <= len(raw), "ELF load extent")
            need(alignment >= 16384 and alignment & (alignment-1) == 0 and
                 (virtual-offset) % alignment == 0, "all new JNI LOADs must support 16KiB")
            need(flags & 3 != 3, "writable executable LOAD refused")
            loads.append({"offset":offset,"vaddr":virtual,"filesz":filesz,
                          "memsz":memsz,"flags":flags,"alignment":alignment})
    need(loads and not any(p[0] == 3 for p in programs), "shared JNI without PT_INTERP")
    need(any(p["flags"] & 1 for p in loads), "executable JNI code segment required")
    need(any(p[0] == 0x6474e552 for p in programs), "GNU_RELRO required")
    stacks = [p for p in programs if p[0] == 0x6474e551]
    need(len(stacks) == 1 and stacks[0][1] & 1 == 0, "nonexecutable stack required")
    dynamics = [p for p in programs if p[0] == 2]
    need(len(dynamics) == 1 and dynamics[0][5] % 16 == 0, "one dynamic table")
    offset, size = dynamics[0][2], dynamics[0][5]
    need(offset+size <= len(raw), "dynamic table extent")
    tags = []
    for i in range(size // 16):
        tag, value = struct.unpack_from("<qQ", raw, offset+16*i)
        if tag == 0: break
        tags.append((tag, value))
    else: raise Refused("unterminated dynamic table")
    def one(tag):
        values = [v for t, v in tags if t == tag]
        need(len(values) == 1, "unique ELF dynamic tag " + str(tag))
        return values[0]
    address, size = one(5), one(10)
    maps = [p for p in loads if p["vaddr"] <= address and address+size <= p["vaddr"]+p["filesz"]]
    need(len(maps) == 1 and size <= len(raw), "mapped dynamic string table")
    start = maps[0]["offset"]+address-maps[0]["vaddr"]
    strings = raw[start:start+size]
    def string_at(index):
        need(index < len(strings), "ELF string index")
        end = strings.find(b"\0", index)
        need(end >= index, "terminated ELF name")
        return strings[index:end].decode("ascii")
    needed = [string_at(v) for t, v in tags if t == 1]
    need(len(needed) == len(set(needed)) and set(needed) <= {"libc.so","libdl.so","libm.so"}
         and "libc.so" in needed, "JNI direct dependencies must be Android C libraries only")
    need(string_at(one(14)) == SONAME, "exact new JNI SONAME")
    need(not any(t in (15,22,29) for t, v in tags), "no RPATH, RUNPATH or TEXTREL")
    need(not any(t == 30 and v & 4 for t, v in tags), "no dynamic text relocations")
    need(any(t == 24 or t == 30 and v & 8 or t == 0x6ffffffb and v & 1 for t, v in tags),
         "immediate binding required")
    info.update(soname=SONAME, needed=needed, load_segments=loads,
                all_loads_16k_compatible=True, executable_stack=False, relro=True)
    return info

def verify_java_abi(text, nested_text):
    found, pending = {}, None
    for line in text.splitlines():
        match = re.search(r"\bnative\s+\S+\s+(native\w+)\(", line)
        if match: pending = match.group(1)
        elif "descriptor:" in line and pending is not None:
            need(pending not in found, "duplicate native Java declaration")
            found[pending] = line.split("descriptor:",1)[1].strip()
            pending = None
    need(found == DESCRIPTORS, "actual javap JNI descriptors differ")
    need("descriptor: ([DLjava/lang/String;)V" in nested_text, "actual NativeDense constructor ABI")
    return found

class BuildRun:
    def __init__(self, output):
        self.root = Path(output).resolve()
        need(not self.root.exists(), "fresh isolated build output required")
        self.root.mkdir(parents=True, mode=0o700)
        self.record = {"schema": BUILD_SCHEMA, "passed": False, "commands": [],
            "device_operations":0, "actual_qnn_execution":False, "app_integration_qualified":False,
            "binary_executed":False, "model_sha256":STEM, "phone_head_sha256":HEAD}
        self.inputs = []
        write_new(self.root/"RUN-STARTED.json", encoded(self.record))
        self.tmp = self.root/"compiler-tmp"
        self.tmp.mkdir(mode=0o700)

    def retained_snapshot(self, identity, raw, relative):
        need(identity["bytes"]==len(raw) and identity["sha256"]==digest(raw),
             "retained source snapshot identity")
        need(file_identity(identity["path"])==identity,
             "original source changed after entry snapshot")
        self.inputs.append(identity)
        target=self.root/relative
        write_new(target,raw)
        return target,raw

    def snapshot(self, path, relative, pin=None, expected_git=None):
        raw = regular_bytes(path)
        if pin is not None: pin_bytes(raw, pin, str(path))
        if expected_git is not None: need(git_blob(raw) == expected_git, "exact source Git identity")
        identity = file_identity(path)
        need(identity["bytes"] == len(raw) and identity["sha256"] == digest(raw),
             "source changed between read and identity")
        return self.retained_snapshot(identity,raw,relative)

    def command(self, name, argv, timeout=120):
        row = {"name":name, "argv":[str(x) for x in argv], "rc":None,
               "timeout_seconds":timeout, "started_monotonic_ns":time.monotonic_ns()}
        self.record["commands"].append(row)
        stdout, stderr = self.root/(name+".stdout"), self.root/(name+".stderr")
        env = {"PATH":os.defpath,"LANG":"C","LC_ALL":"C","TMPDIR":str(self.tmp)}
        process = None
        try:
            with stdout.open("xb") as out, stderr.open("xb") as err:
                process = subprocess.Popen(row["argv"], cwd=self.root, env=env,
                    stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
                row["pid"] = process.pid
                try: row["rc"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    try: os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    row["rc"] = process.wait(timeout=10)
                    raise Refused("build command timeout: " + name)
        except BaseException:
            if process is not None and process.poll() is None:
                try: os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                row["rc"] = process.wait(timeout=10)
            raise
        finally:
            row["finished_monotonic_ns"] = time.monotonic_ns()
            for key, path in (("stdout",stdout),("stderr",stderr)):
                if path.is_file(): row[key] = file_identity(path)
        need(row["rc"] == 0, "actual build command failed: " + name)
        return regular_bytes(stdout, 32*1024*1024).decode("utf-8", "strict")

    def unchanged(self):
        for item in self.inputs:
            need(file_identity(item["path"]) == item, "source input changed during build")
        self.record["original_source_inputs_unchanged"] = True

def source_preflight(args):
    entries = []
    for relative, pin in NATIVE_PINS.items():
        path = args.native_root/relative
        raw = regular_bytes(path)
        pin_bytes(raw, pin, relative)
        entries.append((path, "source/"+path.name, pin, None))
    path = args.native_root/"drafts/htpa_jni.draft.c"
    need(git_blob(regular_bytes(path)) == JNI_GIT, "original reviewed 027 JNI implementation")
    entries.append((path,"source/htpa_jni.c",None,JNI_GIT))
    for name, pin in FROZEN_PINS.items():
        path = args.r4_source/name
        pin_bytes(regular_bytes(path), pin, name)
        entries.append((path,"source/"+name,pin,None))
    pin_bytes(regular_bytes(args.parameters), PARAMETERS, "frozen original 936d head parameters")
    entries.append((args.parameters,"source/lsq_parameters.c",PARAMETERS,None))
    pin_bytes(regular_bytes(args.native_java), JAVA_PIN, "exact Java native declarations")
    entries.append((args.native_java,
        "java/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative.java",JAVA_PIN,None))
    return entries

def custom_pins():
    rows = {row[1]:row for row in RUNTIME_PINS}
    prepare, dsp = rows["libHeptaFp32Prepare.so"], rows["libHeptaFp32Htp.so"]
    raw = ('#define HEPTA_PREPARE_SHA "'+prepare[3]+'"\n#define HEPTA_DSP_SHA "'+dsp[3]+
           '"\n#define HEPTA_PREPARE_BYTES '+str(prepare[2])+
           '\n#define HEPTA_DSP_BYTES '+str(dsp[2])+'\n').encode()
    pin_bytes(raw,(249,"c70774b022948190ef65fa0132541f64daee5afc0e8eb1b32ae61b49da4cabe1"),
              "unchanged frozen custom package pins")
    return raw

def recipe_entry_snapshot():
    path=Path(__file__).resolve()
    raw=regular_bytes(path)
    identity=file_identity(path)
    need(identity["bytes"]==len(raw) and identity["sha256"]==digest(raw),
         "recipe changed while taking entry snapshot")
    return identity,raw

def build_protected_roots(args,data):
    roots=[args.native_root.resolve(),args.r4_source.resolve(),
           args.parameters.resolve().parent,args.native_java.resolve().parent]
    roots += [Path(x["root"]).resolve() for x in data["trees"].values()]
    roots += [Path(x["resolved_path"]).parent for x in data["files"].values()]
    roots += [Path(x["resolved_path"]).parent for x in data["known_pins"]["runtime"]]
    roots.append(Path(data["known_pins"]["historical_manifest"]["resolved_path"]).parent)
    return roots

def build(args):
    recipe_identity,recipe_raw=recipe_entry_snapshot()
    descriptor_raw = regular_bytes(args.descriptor,128*1024*1024)
    need(re.fullmatch("[0-9a-f]{64}",args.descriptor_sha256) is not None and
         digest(descriptor_raw)==args.descriptor_sha256,"explicit descriptor SHA256")
    data=parse_json(descriptor_raw)
    paths=verify_descriptor(data)
    entries=source_preflight(args)
    output=args.out.resolve()
    output=separate_output(output,build_protected_roots(args,data))
    run=BuildRun(output)
    try:
        run.snapshot(args.descriptor,"INPUT-DESCRIPTOR.json",(len(descriptor_raw),args.descriptor_sha256))
        run.retained_snapshot(recipe_identity,recipe_raw,"recipe/build_android_jni.py")
        for path,relative,pin,expected_git in entries:
            run.snapshot(path,relative,pin,expected_git)
        source,headers,classes=output/"source",output/"headers",output/"classes"
        headers.mkdir();classes.mkdir()
        run.snapshot(paths["jni_header"],"headers/jni.h")
        if "jni_md_header" in paths:
            run.snapshot(paths["jni_md_header"],"headers/jni_md.h")
        need(b"jni_md.h" not in regular_bytes(headers/"jni.h") or
             (headers/"jni_md.h").is_file(),"actual JNI platform header required")
        write_new(source/"custom_package_pins.h",custom_pins())
        guard=b'''#include <jni.h>
#include "org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative.h"
#if !defined(__ANDROID__) || !defined(__aarch64__) || __ANDROID_API__ != 31
#error Real Android AArch64 API31 target required
#endif
_Static_assert(sizeof(void*)==8, "AArch64 pointers");
_Static_assert(sizeof(jint)==4 && sizeof(jlong)==8, "JNI integer ABI");
_Static_assert(sizeof(jfloat)==4 && sizeof(jdouble)==8, "JNI floating ABI");
_Static_assert(sizeof(jchar)==2 && sizeof(jboolean)==1, "JNI UTF16/boolean ABI");
'''
        write_new(source/"jni_abi_guard.c",guard)
        java=paths["java"]
        compiler=[java,"-m","jdk.compiler/com.sun.tools.javac.Main"]
        javap=[java,"-m","jdk.jdeps/com.sun.tools.javap.Main"]
        run.command("java-version",[java,"-version"])
        run.command("javac-version",compiler+["-version"])
        declaration=output/"java/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative.java"
        run.command("javac-jni-header",compiler+["-encoding","UTF-8","-proc:none",
            "-implicit:none","-Xlint:all","-Werror","-h",headers,"-d",classes,declaration])
        main_abi=run.command("javap-native",javap+["-private","-s","-classpath",classes,PACKAGE])
        dense_abi=run.command("javap-dense",javap+["-private","-s","-classpath",classes,PACKAGE+"$NativeDense"])
        run.record["actual_java_descriptors"]=verify_java_abi(main_abi,dense_abi)
        generated=headers/"org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative.h"
        need(generated.is_file(),"real javac-h header output")
        run.command("clang-version",[paths["android_clang"],"--version"])
        run.command("linker-version",[paths["android_ld"],"--version"])
        common=["--target="+TARGET,"--sysroot="+str(paths["android_sysroot"]),
            "-resource-dir="+str(paths["android_resource"]),"-std=c11","-O2",
            "-fno-fast-math","-ffp-contract=off","-fPIC","-fvisibility=hidden",
            "-Wall","-Wextra","-Werror","-Wno-misleading-indentation",
            "-I",source,"-I",headers,"-I",paths["qnn_headers"]]
        units=["htpa_scope.c","htpa_bridge.c","htpa_backend_qnn.c","htpa_jni.c",
               "lsq_qnn_bank.c","probe_runtime.c","lsq_parameters.c","lsq_precision.c",
               "lsq_output_guard.c","probe_integrity.c","jni_abi_guard.c"]
        staged=[file_identity(p) for directory in (source,headers) for p in sorted(directory.iterdir())]
        allowed_staged={Path(x["resolved_path"]) for x in staged}
        allowed_trees=[Path(data["trees"][name]["root"]) for name in TREE_ROLES]
        objects,dependencies=[],set()
        object_dir=output/"objects";object_dir.mkdir()
        for name in units:
            obj=object_dir/(name+".o");dep=object_dir/(name+".d")
            run.command("compile-"+name,[paths["android_clang"],*common,"-MD","-MF",dep,
                "-c",source/name,"-o",obj])
            objects.append(obj)
            deptext=regular_bytes(dep).decode().replace("\\\n"," ")
            need(": " in deptext,"actual compiler dependency rule")
            for value in shlex.split(deptext.split(": ",1)[1]):
                path=Path(value)
                if not path.is_absolute(): path=output/path
                path=path.resolve(strict=True)
                need(path in allowed_staged or any(path.is_relative_to(t) for t in allowed_trees),
                     "compiler consumed undeclared header: "+str(path))
                dependencies.add(path)
        exports=sorted(JNI_PREFIX+name for name in DESCRIPTORS)
        version_script=output/"jni-exports.map"
        write_new(version_script,("{\n global:\n"+"".join("  "+x+";\n" for x in exports)+
                                  " local: *;\n};\n").encode())
        library=output/SONAME
        run.command("link-android-jni",[paths["android_clang"],*common,
            "--ld-path="+str(paths["android_ld"]),*objects,"-shared","-Wl,--no-undefined",
            "-Wl,-z,relro,-z,now,-z,noexecstack","-Wl,-z,max-page-size=16384",
            "-Wl,-z,common-page-size=16384","-Wl,-soname,"+SONAME,
            "-Xlinker","--version-script="+str(version_script),
            "-Xlinker","-Map="+str(output/"android-link.map"),"-ldl","-lm","-pthread",
            "-o",library])
        raw_library=regular_bytes(library,8*1024*1024)
        elf=shared_elf(raw_library)
        elf_text=run.command("readelf-jni",[paths["readelf"],"-h","-l","-d","--wide",library])
        need("AArch64" in elf_text and SONAME in elf_text,"real readelf observation agrees")
        symbols=run.command("nm-jni",[paths["nm"],"-D","--defined-only",library])
        actual_exports=sorted(line.split()[-1] for line in symbols.splitlines() if line.strip())
        need(actual_exports==exports,"exact six JNI exports; no HOST test exports")
        for item in staged:
            need(file_identity(item["path"])==item,"staged compile source changed")
        verify_descriptor(data)
        run.unchanged()
        source_manifest={"schema":"hepta.htp316.native-source-manifest.v1",
            "model_sha256":STEM,"phone_head_sha256":HEAD,"sdk_build":SDK_BUILD,"target":TARGET,
            "descriptor_sha256":args.descriptor_sha256,"original_inputs":run.inputs,
            "staged_sources":staged,"compiled_translation_units":units,
            "compiler_observed_dependencies":[file_identity(p) for p in sorted(dependencies)],
            "generated_jni_header":file_identity(generated),
            "java_declaration_abi":run.record["actual_java_descriptors"],
            "cpu_dense_fallback":False,"java_f64_state_replaced":False,
            "runtime_weights_edited":False,"jni_host_test_sources_included":False}
        manifest_path=output/"NATIVE-SOURCE-MANIFEST.json"
        write_new(manifest_path,encoded(source_manifest))
        library_id=file_identity(library)
        artifact={"schema":BUILD_SCHEMA,"passed":True,"sdk_build":SDK_BUILD,
            "backend":"QNN237-HTP-custom-scalar-FP32","target":TARGET,
            "model_sha256":STEM,"phone_head_sha256":HEAD,
            "receipt_schema":"hepta.htp-dense-jni.receipt.v1",
            "source_manifest":file_identity(manifest_path),
            "descriptor_sha256":args.descriptor_sha256,
            "jni":{"name":SONAME,**library_id,"source_manifest_sha256":digest(encoded(source_manifest)),
                   "elf":elf,"exports":actual_exports},
            "sdk":data["known_pins"]["runtime"],
            "actual_android_target_link":True,"actual_javac_header_generation":True,
            "actual_readelf_observation":True,"new_jni_loads_16k_verified":True,
            "all_vendor_libraries_16k_qualified":False,"vendor_libraries_modified":False,
            "actual_qnn_execution":False,"app_uid_admission_qualified":False,
            "app_integration_qualified":False,"phone_operations":0,
            "android_app_java_compiled":False,"complete_marker_required":True}
        write_new(output/"BUILD-MANIFEST.json",encoded(artifact))
        run.record.update(passed=True,artifact_manifest=file_identity(output/"BUILD-MANIFEST.json"),
            jni=library_id,source_manifest=file_identity(manifest_path),
            native_architecture=elf,original_sdk_descriptor_reverified=True)
    except Exception as exc:
        run.record.update(passed=False,error_type=type(exc).__name__,error=str(exc))
    run.record["source_inputs"]=run.inputs
    run.record["finished_unix_ns"]=time.time_ns()
    write_new(output/"BUILD-RESULT.json",encoded(run.record))
    if run.record["passed"]:
        write_new(output/"BUILD-COMPLETE.json",encoded({
            "schema":"hepta.htp316.android-build-complete.v1","passed":True,
            "result":file_identity(output/"BUILD-RESULT.json"),
            "manifest":file_identity(output/"BUILD-MANIFEST.json"),
            "jni":run.record["jni"],"device_execution":False,"app_integration_qualified":False}))
    return {"passed":run.record["passed"],"result":file_identity(output/"BUILD-RESULT.json"),
            "device_operations":0,"actual_qnn_execution":False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    capture_parser=sub.add_parser("capture")
    capture_parser.add_argument("--locations",type=Path,required=True)
    capture_parser.add_argument("--out",type=Path,required=True)
    builder=sub.add_parser("build")
    for name in ("descriptor","native-root","r4-source","parameters","native-java","out"):
        builder.add_argument("--"+name,type=Path,required=True)
    builder.add_argument("--descriptor-sha256",required=True)
    args=parser.parse_args(argv)
    try:
        result=capture(args.locations,args.out) if args.action=="capture" else build(args)
        print(json.dumps(result,sort_keys=True))
        return 0 if result.get("captured") or result.get("passed") else 1
    except Exception as exc:
        print(json.dumps({"passed":False,"state":"REFUSED","error_type":type(exc).__name__,
                          "error":str(exc),"device_operations":0,"actual_qnn_execution":False},
                         sort_keys=True))
        return 1

if __name__=="__main__":
    raise SystemExit(main())
