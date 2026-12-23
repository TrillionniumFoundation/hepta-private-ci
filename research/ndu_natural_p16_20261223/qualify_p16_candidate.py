"""Offline source, bootstrap and SideData-expression checks; no media execution."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from types import SimpleNamespace

import build_p16_candidate as builder


def masked_shim(text):
    tree = ast.parse(text)
    for node in tree.body:
        if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in {"BASE", "SELF", "CLOSURE", "STAGES"}):
            node.value = ast.Constant("qualified assignment change")
    return ast.dump(tree, include_attributes=False)


def side_expression(raw):
    nodes = [node for node in ast.walk(ast.parse(raw)) if isinstance(node, ast.ListComp)
             and "chosen.side_data" in ast.unparse(node)]
    if len(nodes) != 1:
        raise ValueError("Expected exactly one original side-data comprehension")
    return compile(ast.Expression(nodes[0]), "actual_side_data_comprehension", "eval")


class MappingLikeSideData:
    """Model the documented mapping/slice distinction; not a native PyAV test."""
    def __iter__(self):
        return iter(["DUPLICATE_TYPE", "OTHER_TYPE"])

    def __getitem__(self, key):
        if not isinstance(key, slice) or (key.start, key.stop, key.step) != (None, None, None):
            raise ValueError("Only the full positional slice is expected")
        return [SimpleNamespace(type=value) for value in ["DUPLICATE_TYPE", "DUPLICATE_TYPE", "OTHER_TYPE"]]


def qualify(input_dir, package):
    values = builder.read_inputs(input_dir)
    original, pins = builder.restore(values)
    source = package/"source"
    receipt = json.loads((package/"BUILD_RECEIPT.json").read_text())
    checks = []

    def need(name, ok):
        checks.append(dict(name=name, passed=bool(ok)))
        if not ok:
            raise ValueError(name)

    actual = {path.name: path.read_bytes() for path in source.iterdir() if path.is_file()}
    need("All ten source and fixed input members", set(actual) == set(receipt["candidate_source_sha256"]))
    for name, expected in receipt["candidate_source_sha256"].items():
        need("Fixed package identity: "+name, builder.identity(actual[name])["sha256"] == expected)
    closure = json.loads(actual["SOURCE_MANIFEST.json"])
    for name, pin in closure["sources"].items():
        need("Complete five-source manifest: "+name,
             all(builder.identity(actual[name])[key] == pin[key] for key in ("bytes", "sha256", "git_blob")))
    for name in actual:
        if name not in {"SOURCE_MANIFEST.json", "epic_media_windows.py"}:
            need("Original V10 bytes unchanged: "+name, actual[name] == original[name])
    need("Exact three-byte published fix", actual["epic_media_windows.py"] ==
         original["epic_media_windows.py"].replace(b"for s in chosen.side_data]", b"for s in chosen.side_data[:]]", 1))
    old_closure = json.loads(original["SOURCE_MANIFEST.json"])
    for key in ("fixed_input_sources", "transport_definitions", "metadata_input_budget", "normative_target_contract"):
        need("Original admission and semantic contract: "+key, closure[key] == old_closure[key])
    shim_name = next(name for name in original if name.startswith("ndu-epic16-bank-affinity-exec-"))
    shim = (package/"p16_affinity_exec.py").read_bytes()
    need("Only four declared shim assignment changes", masked_shim(original[shim_name]) == masked_shim(shim))
    stages = next(ast.literal_eval(node.value) for node in ast.parse(shim).body
                  if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                  and node.targets[0].id == "STAGES")
    need("This new launcher permits P only", set(stages) == {"P"})
    old_binding = json.loads(values["P_PROCESS.json"]["stdin"])
    binding = json.loads((package/"P_BINDING.private.json").read_text())
    for key in ("schema", "stage", "memory_max_bytes", "metadata_input_budget"):
        need("Original P resource binding: "+key, binding[key] == old_binding[key])
    for key in ("original-root", "assembly-receipt-sha256", "assembly-status-sha256", "assembly-job-id"):
        need("Original successful assembly identity: "+key,
             binding["arguments"][key] == old_binding["arguments"][key])
    request = json.loads((package/"P_PROCESS.private.json").read_text())
    need("Fresh request and output", request["idempotency_key"] != values["P_PROCESS.json"]["idempotency_key"]
         and binding["arguments"]["output-dir"] != old_binding["arguments"]["output-dir"])
    need("Bound shim and stdin identities", request["args"][-2] == builder.identity(shim)["sha256"]
         and request["args"][-1] == hashlib.sha256(request["stdin"].encode()).hexdigest())
    names = ("epic_bank_support", "neural_media_codecs", "epic_media_windows")
    old_modules = {name: sys.modules.get(name) for name in names}
    try:
        namespace = runpy.run_path(str(source/"prepare_epic16.py"), run_name="qualification_only")
        _, raw, loaded, _ = namespace["bootstrap"](receipt["source_manifest_sha256"])
        need("Actual V10 bootstrap accepts the new five-source closure", raw == actual["SOURCE_MANIFEST.json"]
             and set(loaded) == set(closure["sources"]))
        with tempfile.TemporaryDirectory(prefix="p16-closure-rejection-") as directory:
            copied = Path(directory)/"source"
            shutil.copytree(source, copied)
            with (copied/"epic_media_windows.py").open("ab") as handle:
                handle.write(b"\n# intentionally altered qualification copy\n")
            candidate = runpy.run_path(str(copied/"prepare_epic16.py"), run_name="qualification_only")
            rejected = False
            try:
                candidate["bootstrap"](receipt["source_manifest_sha256"])
            except ValueError as error:
                rejected = str(error) == "source identity"
            need("Unrecorded worker alteration is rejected", rejected)
    finally:
        for name, module in old_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
    chosen = SimpleNamespace(side_data=MappingLikeSideData())
    old_failed = False
    try:
        eval(side_expression(original["epic_media_windows.py"]), {"chosen": chosen})
    except AttributeError:
        old_failed = True
    need("Old expression fails on mapping keys", old_failed)
    new_result = eval(side_expression(actual["epic_media_windows.py"]), {"chosen": chosen})
    need("Patched expression preserves duplicate types and order",
         new_result == ["DUPLICATE_TYPE", "DUPLICATE_TYPE", "OTHER_TYPE"])
    return dict(schema="hepta.ndu.p16-source-qualification.v1", passed=True, checks=checks,
        check_count=len(checks), source_manifest_sha256=receipt["source_manifest_sha256"],
        builder_sha256=hashlib.sha256(Path(builder.__file__).read_bytes()).hexdigest(),
        qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        candidate_dispatched=False, native_PyAV_execution=False, media_decoding=False,
        model_execution=False, fake_mapping_check_is_not_native_decoder_qualification=True,
        environment_admission_and_complete_actual_P16_remain_required=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.input_dir, args.package)
    args.output.write_bytes(builder.canonical(result))
    print(json.dumps({key: value for key, value in result.items() if key != "checks"}, indent=2))
