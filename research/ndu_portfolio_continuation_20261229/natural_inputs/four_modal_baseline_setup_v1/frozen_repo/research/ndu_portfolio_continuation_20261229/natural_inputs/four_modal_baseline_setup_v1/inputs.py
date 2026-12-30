"""Bounded actual-artifact identity checks; no model or native execution."""
import hashlib
import json
from pathlib import Path

FILE_KEYS = {"a_qualification","a_normal","a_states","a_native_input","a_native_output",
    "a_entry","a_transport_receipt","a_source_freeze","a_dependency_inputs","a_environment",
    "finite_binary","finite_source_freeze","finite_qualification","finite_seal"}
KNOWN = {
    "a_source_freeze": (12964,"bd237009b1c0d552080c0d95e118901d81063a76a41a9c0e1b876017c9e1bada"),
    "a_environment": (2694,"41eed8dc7705a455775f7a5a9ca0dcd74756c39131cb6f334259cbfad4a9cd94"),
    "finite_binary": (23645016,"ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321"),
    "finite_source_freeze": (27821,"4cae52500c74400c72fc023c50389639d987b6018707b3796453ea879465f2da"),
    "finite_qualification": (6642,"12c4c12a184af5bb32d43dcbb1550c9ddfae001227f57aa645251dfb6a4c6f52"),
    "finite_seal": (19269,"8e1e1b7feef9bb54bd23538608a134f534a62cf19fc145f48ad6c95436b7dd17")}
MACRO_PIN = dict(binary_sha256="cd732feaf4d8dc832e2da074b73c6af3ab1149eabea8a23882e2dfc8e47768c4",
    binary_bytes=23773000,source_freeze_sha256="c83f28b583e166c15c06148aa7141050a07e82b9ff9772068b3ca66c985acddf",
    qualification_sha256="0fbf97580dee967cf070f3ee1c27850df2e3333be8ef8f115c470638d7fa16cb",
    native_seal_sha256="49326d6edfd23be9915b2754c20758fb11ddad8140af41446f75a1167168fbea")


def read(path, maximum):
    path = Path(path)
    if path.is_symlink() or not path.is_absolute() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded absolute original regular artifact required")
    raw = path.read_bytes()
    return raw,dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def verify(manifest_path, manifest_sha):
    raw,identity = read(manifest_path,131072)
    if identity["sha256"] != manifest_sha:
        raise ValueError("actual-input manifest identity")
    document = json.loads(raw)
    if (set(document) != {"schema","status","files"} or document["schema"] != "hepta.four-baseline-actual-inputs.v1"
            or document["status"] != "actual_inputs_frozen" or set(document["files"]) != FILE_KEYS):
        raise ValueError("fourteen actual artifacts must be frozen, never pending placeholders")
    paths,observed,parsed = {},{},{}
    for key,row in document["files"].items():
        if set(row) != {"path","bytes","sha256"}:
            raise ValueError("exact actual-artifact identity row")
        maximum = 32*1024**2 if key == "finite_binary" else 4*1024**2 if key == "a_states" else 16*1024**2
        content,actual = read(row["path"],maximum)
        if actual != {k:row[k] for k in actual}:
            raise ValueError("actual original artifact changed: "+key)
        if key in KNOWN and (actual["bytes"],actual["sha256"]) != KNOWN[key]:
            raise ValueError("previously qualified source/binary/environment identity differs")
        paths[key],observed[key] = Path(row["path"]),actual
        if key not in ("a_states","a_native_input","a_native_output","finite_binary"):
            parsed[key] = json.loads(content)
    report,entry = parsed["a_qualification"],parsed["a_entry"]
    if (report.get("schema") != "hepta.four-modal-ndu-joint-qualification.v1"
            or report.get("execution_complete") is not True or report.get("core_functional_passed") is not True
            or report.get("source_freeze_sha256") != KNOWN["a_source_freeze"][1]
            or report.get("dependency_inputs_sha256") != observed["a_dependency_inputs"]["sha256"]
            or report.get("native_identity") != MACRO_PIN or report.get("training_updates") != 0
            or report.get("parameters_unchanged") is not True or report.get("global_rng_unchanged") is not True
            or report.get("normal") != parsed["a_normal"] or report["normal"].get("native_launches") != 1):
        raise ValueError("complete successful original A qualification is required for reuse")
    old = parsed["a_dependency_inputs"]
    if (old.get("schema") != "hepta.four-ndu-actual-dependencies.v1"
            or old.get("status") != "actual_dependencies_frozen" or old.get("native_identity") != MACRO_PIN
            or report["actual_prerequisite_identities"] != {k:{n:v[n] for n in ("bytes","sha256")} for k,v in old["files"].items()}):
        raise ValueError("original seven-artifact historical prerequisite binding")
    if (entry.get("mode") != "full" or entry.get("sources_unchanged") is not True
            or entry.get("prerequisites_unchanged") is not True or entry.get("training_updates") != 0
            or entry.get("source_freeze_sha256") != KNOWN["a_source_freeze"][1]
            or entry.get("native_launches") != 3 or entry.get("torch_threads") != 2
            or entry.get("interop_threads") != 1 or entry.get("per_process_rlimit_as") != [2147483648,2147483648]):
        raise ValueError("original successful A entry and exact model execution configuration")
    q,seal = parsed["finite_qualification"],parsed["finite_seal"]
    expected_binary = dict(zip(("bytes","sha256"),KNOWN["finite_binary"]))
    if (q.get("passed") is not True or q.get("authority") != "DENY_ALL" or q.get("binary") != expected_binary
            or seal.get("binary") != expected_binary
            or [q.get(k) for k in ("valid_cases","malformed_cases","exact_policy_evaluations","decimal_policy_evaluations")] != [20,12,264,256]):
        raise ValueError("qualified unchanged finite deterministic audit binary")
    return paths,observed,parsed


def environment_match(entry, observed, torch, python_version):
    current = dict(python_version=python_version,torch_version=str(torch.__version__),
        torch_git_version=torch.version.git_version,torch_build_config=torch.__config__.show(),
        torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads())
    version_file = Path(torch.__file__).with_name("version.py")
    content = version_file.read_bytes()
    current["torch_version_source"] = dict(bytes=len(content),sha256=hashlib.sha256(content).hexdigest())
    if (observed.get("schema") != "hepta.four-ndu-readonly-torch-build-observation.v1"
            or observed.get("torch_model_calls") != 0 or observed.get("rust_native_invocations") != 0
            or observed.get("scientific_source_changed") is not False
            or entry["python"] != observed["python_version"] or entry["torch"] != observed["torch_version"]
            or any(current[k] != observed[k] for k in ("python_version","torch_version","torch_git_version","torch_build_config"))
            or current["torch_version_source"] != {k:observed["torch_version_source"][k] for k in ("bytes","sha256")}
            or current["torch_threads"] != entry["torch_threads"] or current["interop_threads"] != entry["interop_threads"]):
        raise ValueError("actual observed A model environment differs; comparison is not silently relaxed")
    return dict(current=current,original_observation_timing=observed["observation_timing"],
        build_evidence_is_separate_pre_execution_observation=True,
        complete_shared_library_binary_identity_claim=False,device="cpu",dtype="float32",text_generator_seed=2991)
