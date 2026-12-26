from pathlib import Path
import ast
import base64
import hashlib
import io
import json
import zipfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
ORIGINAL = BASE / "hepta-private-ci/research/pft_boundary_solver_20261214/stats_only_import"
DRAFT = HERE.parent / "native-sdd-conformance-20261214/transport/kaggle-v2/kaggle_sdd_worker_flagfix.py"
template = DRAFT.read_text()
assert hashlib.sha256(DRAFT.read_bytes()).hexdigest() == "0712e34cd4e68ef62308bab0757d5b2bfc19eb66d3794509a4e4f42077705e68"
tree = ast.parse(template)
old_inputs = ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "EXPECTED_INPUTS"))
files = {
    "stats_conformance.py": (ORIGINAL / "stats_conformance.py").read_bytes(),
    "STATS_PROTOCOL.zh-CN.md": (ORIGINAL / "STATS_PROTOCOL.zh-CN.md").read_bytes(),
    **{name: (ORIGINAL / "fixture" / name).read_bytes() for name in [
        "native_input.json", "bad_asymmetric_input.json", "bad_sdd_input.json", "expected.json", "preparation.json"]},
    "head_sdd_compile.xz": (HERE / "head_sdd_compile.xz").read_bytes(),
    "COMPACT_PROTOCOL.zh-CN.md": (HERE / "COMPACT_PROTOCOL.zh-CN.md").read_bytes(),
    "STRIP_AND_SIZE.json": (HERE / "STRIP_AND_SIZE.json").read_bytes(),
    "LOADER_INPUT_READBACK.json": (HERE / "LOADER_INPUT_READBACK.json").read_bytes(),
}
for name, value in old_inputs.items():
    if name != "head_sdd_compile.xz":
        assert len(files[name]) == value["bytes"] and hashlib.sha256(files[name]).hexdigest() == value["sha256"], name
expected = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in files.items()}
assert expected["head_sdd_compile.xz"] == {"bytes": 502436, "sha256": "e915de93f735f19819d2722360a67262baa4dc72c346a0187eb37afd43c7a2bd"}
buffer = io.BytesIO()
with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for name, raw in sorted(files.items()):
        entry = zipfile.ZipInfo(name, date_time=(2026, 12, 14, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o100600 << 16
        archive.writestr(entry, raw)
payload = buffer.getvalue()
(HERE / "frozen_inputs.zip").write_bytes(payload)

def change(old, new):
    global template
    assert template.count(old) == 1, old[:80]
    template = template.replace(old, new)

change('import ctypes\n', 'import base64\nimport ctypes\nimport io\n')
change('REQUEST_ID = "pft-native-sdd-same-binary-kaggle-cpu-20261214-27970-v2"',
       'EXPERIMENT_ID = "pft-sdd-compact-elf-20261214-27970-v1"')
change('BINARY_SHA256 = "3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399"',
       'BINARY_SHA256 = "20f59dfcb902c08fb38bf7e319f4a14cc62103225dc932cd547f0fa223329cb1"')
change('BINARY_BYTES = 16461792', 'BINARY_BYTES = 2081896')
old_assignment = next(ast.get_source_segment(template, node) for node in ast.parse(template).body
                      if isinstance(node, ast.Assign) and node.targets[0].id == "EXPECTED_INPUTS")
change(old_assignment, "EXPECTED_INPUTS = " + repr(expected) + "\nPAYLOAD_SHA256 = "
       + repr(hashlib.sha256(payload).hexdigest()) + "\nPAYLOAD_BYTES = " + str(len(payload))
       + "\nPAYLOAD_BASE64 = " + repr(base64.b64encode(payload).decode("ascii")))
start = template.index('        mounted = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])')
end = template.index('        decode_started = time.perf_counter()', start)
template = template[:start] + '''        payload = base64.b64decode(PAYLOAD_BASE64, validate=True)
        if len(payload) != PAYLOAD_BYTES or sha(payload) != PAYLOAD_SHA256:
            raise ValueError("frozen complete input package mismatch")
        frozen = out / "frozen-inputs"
        frozen.mkdir(mode=0o700)
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or set(names) != set(EXPECTED_INPUTS):
                raise ValueError("fixed package member set mismatch")
            for name, expected in EXPECTED_INPUTS.items():
                if Path(name).name != name:
                    raise ValueError("input member is not a flat filename")
                data = archive.read(name)
                if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
                    raise ValueError("fixed input byte mismatch: " + name)
                (frozen / name).write_bytes(data)
                verified.append({"name": name, **expected, "matched": True})
        write_json(out / "input_verification.json", verified)
''' + template[end:]
template = template.replace('"request_id": REQUEST_ID', '"experiment_id": EXPERIMENT_ID')
template = template.replace('sdd_native', 'sdd_compact').replace('hepta.sdd-same-binary.', 'hepta.sdd-compact-elf.')
change('        "prepare_executed": False, "compiler_executed": False, "gpu_used": False,',
       '        "private_inputs_used": False, "original_strict_metadata_gate": False,\n'
       '        "original_binary_sha256": "3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399",\n'
       '        "prepare_executed": False, "compiler_executed": False, "gpu_used": False,')
change('Same frozen native binary and three stats-only fixtures on a second platform; no additional model or training experiment.',
       'New debug-stripped ELF identity and the same three frozen stats-only fixtures on ROG and cloud; the original binary private-input route remains blocked; no additional model or training experiment.')
template = template.replace('original binary identity mismatch', 'frozen compact binary identity mismatch')
template = template.replace('target ABI does not support the original binary', 'target ABI does not support the compact binary')
template = template.replace('Execute the frozen SDD native qualification with the original ROG binary.', 'Qualify the new compact ELF with the unchanged SDD driver and fixed inputs.')
assert "HEPTA_PRIVATE_INPUT" not in template and "REQUEST_ID" not in template
ast.parse(template)
raw = template.encode()
assert len(raw) < 2097152
worker = HERE / "compact_cloud_task.py"
with worker.open("xb") as handle:
    handle.write(raw)
manifest = {
    "schema": "hepta.sdd.compact-elf.freeze.v1", "worker": {
        "name": worker.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
    "input_package": {"name": "frozen_inputs.zip", "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()},
    "files": expected, "original_binary_sha256": "3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399",
    "new_binary_sha256": "20f59dfcb902c08fb38bf7e319f4a14cc62103225dc932cd547f0fa223329cb1",
    "new_binary_bytes": 2081896, "scientific_driver_and_three_fixtures_unchanged": True,
    "old_private_input_request_unchanged_and_blocked": True, "private_inputs_used": False,
    "native_runs_at_freeze": 0, "provider_wall_seconds": 300,
    "provider_artifacts": ["sdd_compact_package.zip", "sdd_compact_package_manifest.json", "sdd_compact_summary.json"],
    "official_kaggle_complete_envelope_limit": 2097152,
    "complete_execution_envelope_still_requires_official_size_check_before_runs": True,
}
(HERE / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps({"worker": manifest["worker"], "input_package": manifest["input_package"], "files": len(expected)}))
