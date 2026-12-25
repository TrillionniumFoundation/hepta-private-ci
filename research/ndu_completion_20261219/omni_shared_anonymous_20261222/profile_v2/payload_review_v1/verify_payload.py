"""Independent bytes/AST-only review of the already built fixed payload."""
import ast
import base64
import hashlib
import io
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-shared-anon-v2")
OUT = ROOT / "payload_review_v1/results"
PUBLICATION = "2946ab228c5cf3357a45c5f5b0670540214eecdf"
PINS = {
    "payload_v1/colab_full_checkpoint.py": (194451, "900cbedfc3b277d2ff05a48970232595f6fcc8cc07bc7c71fab76f7d217eda08"),
    "execution/build_payload.py": (5008, "a959c3ec642753208f7990a453e0087edeb7ab0dd382c0496fa453fe16084e45"),
    "execution/bootstrap_template.py": (10422, "0383f0b7bc48cc96e8ecd424c0c05610c52dee5b5bbd65c3bf693c463c186b76"),
    "stage_v1/source/SOURCE_FREEZE.json": (6183, "803d490fe0fd5a1a7c00b326b53284a9e9be44cfc79b7a13dba7089a5b6e1ca5"),
    "transport_v1/PUBLICATION_RECEIPT.json": (7984, "6a047a50b3d4c4127335b40a823f54294089119d8ee3578cc452227dce5945a0"),
}
CAPSULE_PIN = {"bytes": 131164, "sha256": "f932658344f0104ae4f6d209e3cabbf11554a2ed45456183c01f6def5f5154d7"}
started = time.monotonic_ns()
deadline = time.monotonic() + 45
checks, tracked, before, after = [], {}, {}, {}
result = {"schema": "hepta.omni.shared-anon-v2.payload-byte-review.v1", "passed": False,
          "candidate_imports": 0, "candidate_executions": 0, "model_calls": 0,
          "network_calls": 0, "cloud_operations": 0, "qualification_calls": 0}
OUT.mkdir(parents=True, exist_ok=False)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap=16777216):
    need(time.monotonic() < deadline, "review_absolute_deadline")
    path = Path(path)
    first = path.lstat()
    need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size <= cap,
         "bounded_single_link_regular_input:" + str(path))
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    last = path.lstat()
    need((first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns) ==
         (last.st_dev, last.st_ino, last.st_size, last.st_mtime_ns) and
         len(raw) == first.st_size <= cap, "stable_complete_read:" + str(path))
    return raw


def keep(path):
    path = Path(path)
    raw = read(path)
    tracked[str(path)] = path
    before[str(path)] = identity(raw)
    return raw


def check(ok, name):
    need(ok, name)
    checks.append(name)


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")) + "\n").encode()
    need(len(raw) <= 1048576, "small_review_output")
    with (OUT / name).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return identity(raw)


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "unique_json_key")
        value[key] = item
    return value


def decoded(raw):
    return json.loads(raw, object_pairs_hook=unique_object)

try:
    raw_pins = {}
    for name, (size, sha) in PINS.items():
        raw_pins[name] = keep(ROOT / name)
        check(identity(raw_pins[name]) == {"bytes": size, "sha256": sha}, "fixed:" + name)
    freeze = decoded(raw_pins["stage_v1/source/SOURCE_FREEZE.json"])
    receipt_raw = raw_pins["transport_v1/PUBLICATION_RECEIPT.json"]
    receipt = decoded(receipt_raw)
    check(freeze["schema"] == "hepta.omni.fulltext.freeze.v1" and
          len(freeze["sources"]) == 22 and len(freeze["inputs"]) == 30, "frozen_22_sources_30_inputs")
    expected = {"source/" + k: v for k, v in freeze["sources"].items()}
    expected.update({"inputs/" + k: v for k, v in freeze["inputs"].items()})
    expected["source/SOURCE_FREEZE.json"] = identity(raw_pins["stage_v1/source/SOURCE_FREEZE.json"])
    expected["publication/RECEIPT.json"] = identity(receipt_raw)
    check(receipt["schema"] == "hepta.omni.fulltext.publication.v1" and
          receipt["repository"] == "TrillionniumFoundation/hepta-private-ci" and
          receipt["source_publication"] == PUBLICATION and
          receipt["actual_ls_remote"] == {"exit_code": 0, "observed_commit": PUBLICATION},
          "fixed_actual_publication_receipt")
    check(set(receipt["files"]) == set(freeze["sources"]) | {"SOURCE_FREEZE.json"}, "receipt_exact_23_roles")
    contents, fetch = {}, {}
    main_url = "https://huggingface.co/lijiang/Omni-Diffusion/resolve/2233ee1ae2aa2b63e00466197afdeea0ca9e0901/"
    audio_url = "https://huggingface.co/FunAudioLLM/SenseVoiceSmall/resolve/b89267fa807589e4cdafce084da4ed022326d062/"
    for name, row in sorted(expected.items()):
        rel = PurePosixPath(name)
        need(not rel.is_absolute() and ".." not in rel.parts and str(rel) == name, "safe_role_path")
        raw = receipt_raw if name == "publication/RECEIPT.json" else keep(ROOT / "stage_v1" / name)
        check(identity(raw) == row, "role_identity:" + name)
        contents[name] = raw
        public = name.startswith("inputs/assets/audio/") or (name.startswith("inputs/assets/text/")
                  and not name.endswith("generation_config.json"))
        if public:
            fetch[name] = {**row, "url": (audio_url if "/audio/" in name else main_url) + rel.name}
        if name.startswith("source/"):
            entry = receipt["files"][name[7:]]
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
            check({k: entry[k] for k in ("bytes", "sha256")} == row and
                  entry["content_equal"] is True and entry["git_blob_equal"] is True and
                  entry["git_blob_sha"] == blob and
                  entry["git_path"] == "research/ndu_completion_20261219/omni_full_checkpoint_distribution_observer_20261222/" + name,
                  "receipt_bytes_blob:" + name)
    stage_set = set()
    for directory in ("source", "inputs"):
        for path in (ROOT / "stage_v1" / directory).rglob("*"):
            item = path.lstat()
            need(stat.S_ISDIR(item.st_mode) or stat.S_ISREG(item.st_mode), "ordinary_stage_tree")
            if stat.S_ISREG(item.st_mode):
                stage_set.add(str(path.relative_to(ROOT / "stage_v1")))
    check(stage_set == set(expected) - {"publication/RECEIPT.json"}, "stage_exact_53_files")
    check(decoded(contents["source/INPUT_BINDINGS.json"])["files"] == freeze["inputs"], "original_input_bindings_exact")
    spec_expected = {"schema": "hepta.omni.fulltext.normal-runner-inputs.v1", "files": expected,
                     "fetch": fetch, "source_freeze_sha256": PINS["stage_v1/source/SOURCE_FREEZE.json"][1],
                     "source_publication": PUBLICATION, "publication_receipt_sha256": identity(receipt_raw)["sha256"],
                     "checkpoint_tensor_payload_included": False}
    payload = raw_pins["payload_v1/colab_full_checkpoint.py"]
    tree = ast.parse(payload.decode("utf-8"), filename="observed_payload.py")
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name not in ("SPEC", "CAPSULE_SHA256", "CAPSULE_B64", "ARTIFACTS"):
                continue
            need(name not in values, "single_literal_assignment:" + name)
            if name == "SPEC":
                call = node.value
                need(isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and
                     isinstance(call.func.value, ast.Name) and call.func.value.id == "json" and
                     call.func.attr == "loads" and len(call.args) == 1 and not call.keywords,
                     "literal_json_loads_only")
                values[name] = decoded(ast.literal_eval(call.args[0]))
            else:
                values[name] = ast.literal_eval(node.value)
    spec = values["SPEC"]
    check(spec == spec_expected and len(expected) == 54 and len(fetch) == 8, "literal_spec_complete_54_roles")
    check(values["ARTIFACTS"] == ("ndu_full_bootstrap.json", "ndu_full_summary.json", "ndu_full_evidence.tar.xz"), "three_artifact_names")
    packed = base64.b64decode(values["CAPSULE_B64"], validate=True)
    check(identity(packed) == CAPSULE_PIN and values["CAPSULE_SHA256"] == CAPSULE_PIN["sha256"]
          and base64.b64encode(packed).decode() == values["CAPSULE_B64"], "fixed_capsule_canonical_base64")
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    expanded = decoder.decompress(packed, max_length=(4 << 20) + 1)
    check(decoder.eof and not decoder.unused_data and len(expanded) <= 4 << 20, "complete_bounded_single_xz")
    wanted = set(expected) - set(fetch)
    member_rows, logical, tar_end = {}, 0, 0
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as bundle:
        for item in bundle:
            need(time.monotonic() < deadline and len(member_rows) < 46, "bounded_member_iteration")
            name = item.name
            need(item.isfile() and name in wanted and name not in member_rows and not item.pax_headers,
                 "unique_exact_regular_capsule_member")
            need(item.mode == 0o600 and item.mtime == 0 and item.uid == item.gid == 0 and
                 item.uname == item.gname == "", "deterministic_member_header")
            logical += item.size
            need(item.size == expected[name]["bytes"] and logical <= 2097152, "capsule_member_byte_limits")
            with bundle.extractfile(item) as stream:
                raw = stream.read(item.size + 1)
            check(raw == contents[name] and identity(raw) == expected[name], "capsule_member:" + name)
            member_rows[name] = identity(raw)
            tar_end = max(tar_end, item.offset_data + ((item.size + 511) // 512) * 512)
    check(set(member_rows) == wanted and len(member_rows) == 46, "all_46_capsule_members")
    check(len(expanded) % 10240 == 0 and len(expanded) - tar_end >= 1024 and
          not any(expanded[tar_end:]), "complete_zero_tar_trailer")
    template = raw_pins["execution/bootstrap_template.py"].decode("utf-8")
    check(all(template.count(token) == 1 for token in ("__SPEC_JSON__", "__CAPSULE_SHA256__", "__CAPSULE_B64__")),
          "single_template_substitution_sites")
    reconstructed = template.replace("__SPEC_JSON__", json.dumps(spec_expected, sort_keys=True, separators=(",", ":")))
    reconstructed = reconstructed.replace("__CAPSULE_SHA256__", CAPSULE_PIN["sha256"]).replace(
        "__CAPSULE_B64__", base64.b64encode(packed).decode())
    check(reconstructed.encode() == payload and len(payload) <= 262144, "exact_template_reconstruction_and_payload_limit")
    check(decoded(keep(ROOT / "payload_v1/INPUTS.json")) == spec_expected, "builder_inputs_json_exact")
    build_result = decoded(keep(ROOT / "payload_v1/BUILD_RESULT.json"))
    expected_build = {"schema": "hepta.omni.fulltext.normal-runner-byte-build.v1", "passed": True,
                      "payload": identity(payload), "capsule": CAPSULE_PIN,
                      "template": identity(raw_pins["execution/bootstrap_template.py"]),
                      "source_freeze_sha256": PINS["stage_v1/source/SOURCE_FREEZE.json"][1],
                      "publication_receipt": identity(receipt_raw), "source_publication": PUBLICATION,
                      "all_members_reverified": 46, "public_asset_count": 8,
                      "public_asset_bytes": sum(row["bytes"] for row in fetch.values()),
                      "candidate_imports": 0, "network_calls": 0, "model_calls": 0}
    check(build_result == expected_build, "builder_report_independently_reconstructed")
    write("MEMBERS.json", member_rows)
    write("ROLES.json", expected)
    result.update(passed=True, source_publication=PUBLICATION, payload=identity(payload), capsule=CAPSULE_PIN,
                  source_count=22, input_count=30, roles=54, capsule_members=46, fixed_urls=8,
                  logical_capsule_bytes=logical, expanded_tar_bytes=len(expanded), checks=checks,
                  meaning="bytes/AST only; no provider, native ABI, model, or generation qualification")
except BaseException:
    result.update(passed=False, first_error=traceback.format_exc(), checks=checks)
finally:
    try:
        after = {name: identity(read(path)) for name, path in tracked.items()}
        need(after == before, "all_reviewed_inputs_unchanged")
    except BaseException:
        result.update(passed=False, identity_after_error=traceback.format_exc())
    result.update(before=before, after=after, checked_input_count=len(before), elapsed_ns=time.monotonic_ns() - started,
                  checker=identity(Path(__file__).read_bytes()))
    write("RESULT.json", result)
    manifest = {path.name: identity(path.read_bytes()) for path in sorted(OUT.iterdir()) if path.is_file()}
    write("MANIFEST.json", {"schema": "hepta.byte-review.manifest.v1", "files": manifest})
print(json.dumps({"passed": result["passed"], "checks": len(checks), "inputs": len(before),
                  "roles": result.get("roles"), "members": result.get("capsule_members"),
                  "candidate_executions": 0}, sort_keys=True, separators=(",", ":")))
raise SystemExit(0 if result["passed"] else 1)
