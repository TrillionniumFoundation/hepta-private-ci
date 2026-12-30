"""Construct one official HIA request from original bytes and root-filled refs.

Metadata only: no networking, HIA imports, compiler, solver, native calls, or
state mutation beyond a new local request directory. It cannot qualify a proof
or manufacture a capability. Root must verify the actual original responses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "ndu-exact-joint-law-hia-v1"
CATALOG = "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9"
ROLES = ("grid56_decode", "mask_top", "compare128_fold", "cdf_rank_step",
         "adc64", "sbb64", "mul32", "pack32", "octet64", "pack_octets32")
STEPS = ("artifact", "context", "candidate", "core", "emit", "native", "evaluate", "adopt")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,191}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
URI = re.compile(r"hia://artifacts/[A-Za-z0-9][A-Za-z0-9._~-]{0,191}\Z")
U64 = re.compile(r"(?:0|[1-9][0-9]{0,19})\Z")
PROFILES = {
    "artifact": ("hia-artifact-v1", "446331ac5e87a161a49a3df0330aabf3d38273b481c4637ebc15ff28635c1d1a"),
    "compiler": ("hia-compiler-v1", "d182764194579f7a23cb78f88c245dfe15dd5f3fe993ff237dc5cc95b23ff31f"),
    "target": ("hia-target-v1", "1b899b87637db6848c49d31e6df0b66cde994ee3d2a5a426141bc2468d080dd7"),
    "backend": ("hia-backend-v1", "18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76"),
    "lowering": ("hia-lowering-v1", "863aec21c079762f40f6d77bf4bda1b05a7e4b5c0a90893b82044f7cc5a8723a"),
    "validation": ("hia-validation-v1", "df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def pairs(values):
    out = {}
    for key, value in values:
        require(key not in out, "No duplicate JSON object keys")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON token")))


def encode(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False,
                       sort_keys=True, separators=(",", ":")) + "\n").encode()


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap, "Bounded regular original")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(cap + 1)
        def token(value):
            return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                    value.st_uid, value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        require(len(raw) == before.st_size and token(os.fstat(fd)) == token(before), "Complete stable original bytes/EOF")
        require(token(os.stat(path, follow_symlinks=False)) == token(before), "Descriptor/path identity")
        return raw
    finally:
        os.close(fd)


def descriptor(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def reference(value, *, context=False):
    keys = {"id", "sha256"} if context else {"id", "sha256", "uri"}
    require(type(value) is dict and set(value) == keys, "Actual complete opaque reference")
    require(type(value["id"]) is str and ID.fullmatch(value["id"]), "Actual reference id")
    require(type(value["sha256"]) is str and SHA.fullmatch(value["sha256"]), "Actual full digest")
    if not context:
        require(type(value["uri"]) is str and URI.fullmatch(value["uri"]), "Actual HIA artifact URI")
    return value


def original_artifact(binding, name, manifest):
    path = ("data/OBJECTIVE.json" if name == "objective" else
            "data/COST_POLICY.json" if name == "cost" else
            ("cores/" + name[:-5] + ".json" if name.endswith("_core") else
             "workloads/" + name[:-9] + ".json" if name.endswith("_workload") else ""))
    require(path and path in manifest, "Known exact source artifact")
    raw = read(ROOT / path, 65536)
    require(descriptor(raw) == manifest[path], "Frozen artifact complete bytes")
    return raw


def current(binding):
    require(binding.get("schema") == "ndu.exact-joint-law.hia.actual-bindings.v1", "Binding schema")
    require(binding.get("request_namespace") == PREFIX, "Exact new request namespace")
    require(binding.get("root_current_capability_review") is True,
            "Root must first review fresh real discovery; saved profiles alone are insufficient")
    discovery = binding.get("discovery")
    require(type(discovery) is dict and discovery.get("catalog_sha256") == CATALOG,
            "Fresh installed catalog equals the reviewed catalog")
    for label in ("describe_original", "backend_original"):
        pin = discovery.get(label)
        require(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
                type(pin["bytes"]) is int and 0 < pin["bytes"] <= (8 << 20) and
                type(pin["sha256"]) is str and SHA.fullmatch(pin["sha256"]),
                "Fresh complete discovery original descriptor")
    actual = discovery.get("profiles")
    require(type(actual) is dict and set(actual) == set(PROFILES), "Every actual profile is explicit")
    for key, (ident, digest) in PROFILES.items():
        require(actual[key] == {"id": ident, "sha256": digest}, "Changed installed profile requires separate review")
    require(discovery.get("ordinary_hosted_x86_scalar_refinement") is True,
            "Root must verify the exact ordinary hosted scalar refinement route")
    enabled = binding.get("enabled_roles")
    require(type(enabled) is list and enabled and len(set(enabled)) == len(enabled) and
            set(enabled) <= set(ROLES), "Explicit bounded role subset")
    return actual, enabled


def build(binding, step, role, artifact_name, manifest):
    profiles, enabled = current(binding)
    require(step in STEPS, "Exact official stage")
    if step == "artifact":
        allowed = {"objective", "cost"} | {name + suffix for name in enabled for suffix in ("_core", "_workload")}
        require(artifact_name in allowed and role is None, "One declared source artifact")
        raw = original_artifact(binding, artifact_name, manifest)
        return {"tool": "hia_artifact", "arguments": {
            "catalog_sha256": CATALOG, "request_key": PREFIX + "/artifact/" + artifact_name,
            "artifact_profile": profiles["artifact"], "source": {"kind": "utf8", "text": raw.decode("utf-8")}}}
    require(role in enabled and artifact_name is None, "One explicitly enabled kernel")
    row = binding["roles"][role]
    artifacts = binding["artifacts"]

    def source_ref(name):
        ref = reference(artifacts.get(name))
        raw = original_artifact(binding, name, manifest)
        require(ref["sha256"] == hashlib.sha256(raw).hexdigest(), "Actual retained source artifact digest")
        return ref

    base = {"catalog_sha256": CATALOG, "request_key": PREFIX + "/" + role + "/" + step}
    if step == "context":
        base.update(compiler_profile=profiles["compiler"], target_profile=profiles["target"],
            baseline_program=None, workload=source_ref(role + "_workload"), objective=source_ref("objective"),
            budget={"max_candidates": 1, "max_model_tokens": 0, "max_total_wall_ms": 7200000,
                    "max_native_wall_ms": 30000, "max_memory_bytes": "536870912", "cost_policy": source_ref("cost")})
        return {"tool": "hia_context", "arguments": base}
    base["context"] = reference(row.get("context"), context=True)
    require(row.get("root_context_open") is True, "Actual context identity/lifetime checked by root")
    if step == "candidate":
        base["change"] = {"kind": "import", "format": "core-json", "source": source_ref(role + "_core")}
        return {"tool": "hia_candidate", "arguments": base}
    candidate = reference(row.get("candidate"))
    if step == "core":
        base.update(candidate=candidate, base_program=None, validation_profile=profiles["validation"],
                    subject={"kind": "core"}, claims=["core_admission"])
        return {"tool": "hia_verify", "arguments": base}
    require(row.get("root_core_admission_proved") is True, "Actual Core proof must already be admitted")
    core_receipt = reference(row.get("core_receipt"))
    if step == "emit":
        base.update(candidate=candidate, backend_profile=profiles["backend"], output_kind="shared",
                    codegen={"kind": "canonical", "lowering_profile": profiles["lowering"]},
                    verification_receipts=[core_receipt])
        return {"tool": "hia_emit", "arguments": base}
    native, build_receipt = reference(row.get("native_artifact")), reference(row.get("build_receipt"))
    if step == "native":
        base.update(candidate=candidate, base_program=None, validation_profile=profiles["validation"],
                    subject={"kind": "native_artifact", "backend_profile": profiles["backend"],
                             "native_artifact": native, "build_receipt": build_receipt},
                    claims=["encoding_check", "lowering_refinement"])
        return {"tool": "hia_verify", "arguments": base}
    require(row.get("root_encoding_and_refinement_proved") is True, "Both actual native claims must be proved")
    native_receipt = reference(row.get("native_receipt"))
    if step == "evaluate":
        base.update(baseline_artifact=native, candidate_artifact=native, build_receipt=build_receipt,
                    verification_receipts=[core_receipt, native_receipt])
        return {"tool": "hia_evaluate", "arguments": base}
    require(row.get("root_evaluation_unchanged_and_complete") is True,
            "Actual complete self-comparison and all cases admitted, without a speedup claim")
    require(row.get("root_explicit_adoption_authorized") is True, "Root must explicitly authorize this exact new slot")
    expected = row.get("expected_current")
    require(type(expected) is dict and set(expected) == {"generation", "epoch"}, "Actual slot snapshot required")
    for value in expected.values():
        require(type(value) is str and U64.fullmatch(value) and int(value) < (1 << 64), "Actual u64 slot version")
    base.update(target_slot="nonproduction/" + PREFIX + "/" + role, expected_current=expected,
                candidate_artifact=native, evaluation_receipt=reference(row.get("evaluation_receipt")),
                verification_receipts=[core_receipt, native_receipt])
    return {"tool": "hia_adopt", "arguments": base}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--step", choices=STEPS, required=True)
    parser.add_argument("--role", choices=ROLES)
    parser.add_argument("--artifact")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    binding_raw = read(Path(args.binding), 2 << 20)
    source_raw = read(ROOT / "SOURCE_MANIFEST.json", 2 << 20)
    source = parse(source_raw)
    rows = source["files"]
    manifest = {row["path"]: {"bytes": row["bytes"], "sha256": row["sha256"]} for row in rows}
    require(len(manifest) == len(rows), "Unique source paths")
    request = build(parse(binding_raw), args.step, args.role, args.artifact, manifest)
    output = Path(args.output)
    output.mkdir(parents=False, exist_ok=False)
    written = []
    for name, raw in (("BINDING.original.json", binding_raw), ("REQUEST.json", encode(request)),
                      ("SOURCE_MANIFEST.original.json", source_raw)):
        path = output / name
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        require(read(path, 2 << 20) == raw, "Complete saved metadata readback")
        written.append({"path": name, **descriptor(raw)})
    for path in (output, output.parent):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    print(json.dumps({"metadata_only": True, "tool_dispatched": False, "files": written}, sort_keys=True))


if __name__ == "__main__":
    main()
