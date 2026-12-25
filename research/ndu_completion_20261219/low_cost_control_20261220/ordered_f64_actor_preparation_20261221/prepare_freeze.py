"""Prepare immutable byte-only freezes and bounded transfer parts; never import candidates."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

REMOTE = "/home/qian-qi/.cache/ndu-ordered-f64-qualification-282018167c22-v1"
REL = "hepta-private-ci/research/ndu_completion_20261219/low_cost_control_20261220"
SCIENCE = "ordered_f64_actor_qualification_20261221"
EXECUTION = "ordered_f64_actor_execution_20261221"
KERNEL = "ordered_f64_actor_20261221"
STAGES = {
    "STAGE_A_MANIFEST.json": "bd3215fa5d2553396a106edbaaecee316104fbe4d543f08abd68683786e44b9c",
    "STAGE_B_MANIFEST.json": "e0080f04bcc7baccee512578494791aba86570303c429839c0055f7bc62ceadb",
    "STAGE_C_MANIFEST.json": "37f66018ced453e932c2b16d47488cee135470ff7a1023a25d27df521429d9a3",
    "STAGE_D_V2_MANIFEST.json": "4308f07973060316909131a6cdeef4b4d9f209823271e4bf9ca244932435a77f",
    "STAGE_E_MANIFEST.json": "7f85eb2c359d331dd8a00b59f58aa4c8eb4e7decd01d15898106c2c3a50d09f9",
    "STAGE_F_MANIFEST.json": "cadafd6de1bcac479ab658b4a4d4d8306f398e528d2c3bff4d5daa870e78ee46",
}
KERNEL_PINS = {
    "hia_builder.py": dict(bytes=2696, sha256="09ae8565d4e57c96a65f5d7f904a588e256c826ef805e171cf4989ff72e2f9c1"),
    "ordered_actor_codegen.py": dict(bytes=5303, sha256="6e45eafcb4d0844fa0a7528f0a9ad5c943cdf8350d88a35eb16e8abd5b90a94d"),
    "PROTOCOL_CANDIDATE_ZH.md": dict(bytes=5161, sha256="1668650d4f587ab6ce60e90331a8013d77d62c676177f578e66e96fe7345efa8"),
}
OWNER = dict(bytes=7343, sha256="a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372")
PIN_SHA = "dc98070457a5e58d42da86df71f197a47cfa74ca150bbd26979649244f9c3316"
HOST_SHA = "d56e558ca2e9435fa47ca6e5c0f3fc7961d9cdae62c9d8b68d2f6259906d4d4e"
HOST_MANIFEST_SHA = "7b150fe63b269c506eb07564999c6876214bf9daddd4b05b082558a8f6da92a5"
HOST_TERMINAL_SHA = "91bfd4292affb435044b68530d99aef6a1c62a23a5e101095de6e4d305c295d5"
COMPILER_OLD_ROOT = PurePosixPath("/tmp/wsp0b80-hia-residual-native-v2/compiler")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    path = Path(path)
    need(path.is_file() and all(not p.is_symlink() for p in (path, *path.parents)), "Ordinary unlinked input")
    return path.read_bytes()


def serial(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode()


def safe(name):
    p = PurePosixPath(name)
    need(str(p) == name and not p.is_absolute() and ".." not in p.parts and name not in ("", "."), "Safe relative path")
    return p


def inventory(root, expected):
    root = Path(root)
    actual = {}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()), "Ordinary directory members")
        if p.is_file():
            actual[p.relative_to(root).as_posix()] = identity(read(p))
    need(actual == expected, "Closed byte inventory: " + str(root))
    return actual


def assignment(path, name):
    nodes = [n.value for n in ast.parse(read(path), filename=str(path)).body
             if isinstance(n, ast.Assign) and len(n.targets) == 1
             and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name]
    need(len(nodes) == 1, "Exactly one static assignment " + name)
    node = nodes[0]
    if isinstance(node, ast.Call):
        need(name == "PLAN" and isinstance(node.func, ast.Name) and node.func.id == "dict"
             and not node.args and all(k.arg is not None for k in node.keywords), "Only literal dict PLAN")
        pairs = [(k.arg, ast.literal_eval(k.value)) for k in node.keywords]
        need(len({k for k, _ in pairs}) == len(pairs), "Unique PLAN keys")
        return dict(pairs)
    return ast.literal_eval(node)


def closed_retained(root, count, digest, completed):
    raw = read(root / "MANIFEST.json")
    need(identity(raw)["sha256"] == digest, "Original manifest identity")
    m = json.loads(raw)
    need(len(m["files"]) == count, "Original closed member count")
    for name in m["files"]:
        safe(name)
    inventory(root, dict(m["files"], **{"MANIFEST.json": identity(raw)}))
    if completed:
        need(m["output_complete"] is True, "Original completed stage")
    return identity(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    base, output = Path(args.workspace).resolve(), Path(args.output).absolute()
    need(not output.exists() and all(not p.is_symlink() for p in (output, *output.parents)), "Fresh preparation output")
    root = base / REL
    review = base / "ordered_f64_actor_qualification_source_review_20261221"
    science, execution = {}, {}
    for name, digest in STAGES.items():
        raw = read(review / name)
        need(identity(raw)["sha256"] == digest, "Reviewed stage bytes " + name)
        items = json.loads(raw)["files"]
        items = {x["path"]: x for x in items} if isinstance(items, list) else items
        target = execution if name.startswith("STAGE_F_") else science
        for key, item in items.items():
            safe(key)
            need(key not in target, "No duplicate scientific member")
            target[key] = {field: item[field] for field in ("bytes", "sha256")}
    need(len(science) == 16 and len(execution) == 3, "Exact reviewed 16 plus 3 sources")
    inventory(root / SCIENCE, science)
    inventory(root / EXECUTION, execution)
    inventory(root / KERNEL, KERNEL_PINS)
    plan = assignment(root / SCIENCE / "qualification_common.py", "PLAN")
    need(all(type(v) is int for v in plan.values()) and plan["total_native_calls"] == 532
         and plan["micro_native_calls"] == 232 and plan["retained_native_calls"] == 300
         and plan["whole_job_seconds"] == 600, "Unchanged integer plan")
    compiler_root = base / "hia_fp64_backend_source_review_20261221/qualified_compiler_snapshot"
    pin_raw = read(base / "hia_fp64_backend_source_review_20261221/COMPILER_INPUT_IDENTITIES.original.json")
    need(identity(pin_raw)["sha256"] == PIN_SHA, "Original 52-source pin document")
    compiler = {}
    for entry in json.loads(pin_raw):
        name = PurePosixPath(entry["path"]).relative_to(COMPILER_OLD_ROOT).as_posix()
        safe(name)
        need(name not in compiler, "Unique compiler member")
        compiler[name] = {k: entry[k] for k in ("bytes", "sha256")}
    need(len(compiler) == 52 and sum(x["bytes"] for x in compiler.values()) == 695781, "52 source closure")
    inventory(compiler_root, compiler)
    host_root = base / "ordered_f64_host_readonly_20261221/evidence"
    hmanifest = json.loads(read(host_root / "MANIFEST.json"))
    need(identity(read(host_root / "MANIFEST.json"))["sha256"] == HOST_MANIFEST_SHA, "Original host closure")
    inventory(host_root, dict(hmanifest["files"], **{"MANIFEST.json": identity(read(host_root / "MANIFEST.json"))}))
    host_raw = read(host_root / "HOST_FREEZE_CANDIDATE.json")
    need(identity(host_raw)["sha256"] == HOST_SHA, "Actual host pins")
    host, metadata = json.loads(host_raw), json.loads(read(host_root / "METADATA.json"))
    terminal_raw = read(host_root / "TOOL_TERMINAL.json")
    need(identity(terminal_raw)["sha256"] == HOST_TERMINAL_SHA, "Original actual host terminal bytes")
    terminal = json.loads(terminal_raw)
    terminal = json.loads(terminal["content"][0]["text"]) if "content" in terminal else terminal
    need(terminal["job_id"] == "1a29a05f803-d253-54ad" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["output_complete"] is True
         and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True
         and terminal["timed_out"] is False, "Actual successful metadata read only")
    need(host == dict(python_version=metadata["python_version"],
         tools={k: {j: v[j] for j in ("bytes", "sha256")} for k, v in metadata["tools"].items()},
         headers={k: {j: v[j] for j in ("bytes", "sha256")} for k, v in metadata["headers"].items()}),
         "Host metadata and path-free pins agree")
    owner_path = root / "hia_wrapper_v2_20261221/ownership.py"
    need(identity(read(owner_path)) == OWNER, "Unchanged owned-process implementation")
    retained = base / "raw_f64_wholepath_qualification_run_20261221"
    pins = assignment(root / SCIENCE / "retained_gate.py", "PINS")
    for name, (size, digest) in pins.items():
        need(identity(read(retained / name)) == dict(bytes=size, sha256=digest), "Old fixed byte input " + name)
    old_manifests = [closed_retained(retained, 21, pins["MANIFEST.json"][1], False),
        closed_retained(retained / "run", 9, pins["run/MANIFEST.json"][1], True),
        closed_retained(retained / "run/inner", 3, pins["run/inner/MANIFEST.json"][1], True)]
    profiles = assignment(root / SCIENCE / "retained_gate.py", "PROFILES")
    profile_paths = {seed: base / ("quantized_actor_native_run_20261221/qualification/artifacts/build/"
        + "pre_" + str(seed) + "_confidence/profile.json") for seed in profiles}
    for seed, p in profile_paths.items():
        need(identity(read(p)) == profiles[seed], "Original profile bytes; no parameter decoding")
    fixed = REMOTE + "/fixed"
    locations = dict(schema="hepta.ordered-f64-actor.locations.v1", source=fixed + "/science",
        kernel_source=fixed + "/kernel", compiler=fixed + "/compiler", retained=fixed + "/retained",
        profiles={str(s): fixed + "/profiles/pre_" + str(s) + "_confidence.json" for s in profiles},
        tools={k: v["path"] for k, v in metadata["tools"].items()},
        headers={k: v["path"] for k, v in metadata["headers"].items()}, ownership=fixed + "/ownership/ownership.py")
    frozen = dict(schema="hepta.ordered-f64-actor.qualification-freeze.v1", sources=science,
        kernel_sources=KERNEL_PINS, compiler_sources=compiler, compiler_pin_source_sha256=PIN_SHA,
        host=host, plan=plan, retained_manifests=old_manifests,
        actual_host_metadata_terminal_sha256=HOST_TERMINAL_SHA)
    science_freeze = serial(frozen)
    execution_freeze = serial(dict(schema="hepta.ordered-f64-actor.execution-freeze.v1", files=execution,
        science_freeze=identity(science_freeze), owner=OWNER))
    payload = {}
    def add(name, raw):
        safe(name)
        need(name not in payload, "Unique transfer target")
        payload[name] = dict(path=name, identity=identity(raw), data_base64=base64.b64encode(raw).decode())
    for folder, actual in (("science", root / SCIENCE), ("execution", root / EXECUTION),
                          ("kernel", root / KERNEL), ("compiler", compiler_root), ("retained", retained)):
        for p in sorted(actual.rglob("*")):
            if p.is_file():
                add(folder + "/" + p.relative_to(actual).as_posix(), read(p))
    for seed, p in profile_paths.items():
        add("profiles/pre_" + str(seed) + "_confidence.json", read(p))
    add("ownership/ownership.py", read(owner_path))
    add("science/SOURCE_FREEZE.json", science_freeze)
    add("execution/SOURCE_FREEZE.json", execution_freeze)
    add("control/LOCATIONS.json", serial(locations))
    add("control/COMPILER_INPUT_IDENTITIES.original.json", pin_raw)
    add("control/HOST_FREEZE_CANDIDATE.json", host_raw)
    add("control/HOST_TERMINAL.json", terminal_raw)
    need(len(payload) == 106, "Exact transfer file count")
    for folder, expected in (("science", science), ("execution", execution),
                             ("kernel", KERNEL_PINS), ("compiler", compiler)):
        copied = {k[len(folder) + 1:]: v["identity"] for k, v in payload.items()
                  if k.startswith(folder + "/") and not k.endswith("/SOURCE_FREEZE.json")}
        need(copied == expected, "Transfer source bytes still equal their reviewed freeze")
    for seed in profiles:
        need(payload["profiles/pre_" + str(seed) + "_confidence.json"]["identity"] == profiles[seed],
             "Profile bytes unchanged while preparing transfer")
    need(payload["ownership/ownership.py"]["identity"] == OWNER, "Owner bytes unchanged")
    for nested, count, key, complete in (("", 21, "MANIFEST.json", False),
            ("run", 9, "run/MANIFEST.json", True), ("run/inner", 3, "run/inner/MANIFEST.json", True)):
        closed_retained(retained / nested, count, pins[key][1], complete)
    for name, expected in json.loads(read(retained / "MANIFEST.json"))["files"].items():
        need(payload["retained/" + name]["identity"] == expected, "Retained payload unchanged")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    written = {}
    def put(name, raw):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        need(read(path) == raw, "Preparation readback")
        written[name] = identity(raw)
    put("science/SOURCE_FREEZE.json", science_freeze)
    put("execution/SOURCE_FREEZE.json", execution_freeze)
    put("LOCATIONS.json", serial(locations))
    groups, group = [], []
    for entry in payload.values():
        proposal = group + [entry]
        if group and len(serial(proposal)) > 524288:
            groups.append(group); group = []
        group.append(entry)
    if group:
        groups.append(group)
    for i, group in enumerate(groups):
        need(len(serial(group)) <= 1 << 20, "Bounded transport part")
        put("parts/part_" + str(i).zfill(3) + ".json", serial(group))
    index = dict(schema="hepta.ordered-f64-actor.byte-staging.v1", target_root=fixed,
        receipt_root=REMOTE + "/staging_v1", parts={k: v for k, v in written.items() if k.startswith("parts/")},
        files={k: v["identity"] for k, v in payload.items()}, science_freeze=identity(science_freeze),
        execution_freeze=identity(execution_freeze), publication_required_before_science=True,
        candidate_imports=0, compiler_invocations=0, native_calls=0)
    put("TRANSFER_INDEX.json", serial(index))
    put("PREPARATION.json", serial(dict(schema="hepta.ordered-f64-actor.freeze-preparation.v1",
        stage_manifests=STAGES, science_freeze=identity(science_freeze), execution_freeze=identity(execution_freeze),
        retained_manifests=old_manifests, profiles={str(k): v for k, v in profiles.items()},
        compiler_files=52, compiler_bytes=695781, planned_calls=532, source_only=True,
        profile_decoding=False, gzip_decoding=False, native_calls=0)))
    put("MANIFEST.json", serial(dict(files=dict(written), source_only=True)))
    print(json.dumps(dict(output=str(output), science_freeze=identity(science_freeze),
        execution_freeze=identity(execution_freeze), index=written["TRANSFER_INDEX.json"],
        parts=len(groups), transfer_files=len(payload), source_only=True), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()

