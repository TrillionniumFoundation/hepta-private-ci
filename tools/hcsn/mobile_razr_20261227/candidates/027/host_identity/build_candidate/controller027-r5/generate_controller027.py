#!/usr/bin/env python3
"""Derive a separate 027 controller from exact 026 sources; never edit 026.

Preview output is deliberately unbound. A deployable output requires the actual
signed-product binder result. This program performs no device, lock or Git I/O.
"""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys
import types

ORIGINAL = {
    "ordinary_task_driver026.original.py": (423090, "c5ba1d95e8e2de71bff64bc80fd4b76b879af3a718f726602e86ce942ee79a6f"),
    "ordinary_activation_consumer.py": (33939, "f7a7b59e3bc17d9f2ee1040f08166a0421ce56a8e26fbbc305c1f351167e5f91"),
    "ordinary_start_refusal.py": (103802, "1f97e9aa6d80f6c639c6f85c3e96965a715adc8b4bc7c1aacff5e3be13da3f0b"),
    "ordinary_leased316_start_preparation.py": (48759, "5ed17e94721bc9ec224ef8516b5663c88a7344239c924d527589968eaa9045a3"),
    "ordinary_notally_workflow.py": (176693, "abc5b7347b65694ec7debe0349479a705d350bbf51c440c54ff52a5921c4085a"),
}
ROUTE_PINS = {
    "htp316_route.py": (3458, "5fa51f4d908fcb1f966f04fe6910e8ac47a0c5c1acf2827eedb6cc79bf564d37"),
    "htp316_receipt_contract.py": (17192, "2f15f87993edc615859189b48bb569480d99238f85acf777730fb62cda6a3323"),
    "htp316_native_journal.py": (19456, "ec544947164d6c73865e3040d54e54e2c97d94dcc02a50f8af529f51b56116e7"),
    "ordinary_htp316_note_workflow.py": (61620, "20a8a93e4708af0e09ac1ef846cdd187666b9c8b6b1cdddcccb8bb6aafb11553"),
}
SUPPORT_PIN = (9601, "a6ea7eccd0ab6d5178429db71552f427d4a510bc758df422ad65f7e7d31f2138")
FRAGMENT_PIN = (4981, "323ddd64d8ffd9dd2d386c933177c8e3f20f1a86f279f4d785c0ef6a50001ca2")
ALIASES = {
    "leased316_contract_api": "htp316_contract_api", "leased316_note_api": "htp316_note_api",
    "leased316_selected": "htp316_selected", "leased316_readiness_visible": "htp316_readiness_visible",
    "leased316_original": "htp316_original", "invalid_leased316": "invalid_htp316",
    "LEASED316_START_PREPARATION_PIN": "HTP316_START_PREPARATION_PIN",
    "LEASED316_PRODUCT_BINDING": "HTP316_PRODUCT_BINDING", "LEASED316_PROFILE": "HTP316_PROFILE",
}


def need(ok, message):
    if not ok:
        raise ValueError("HTP027_GENERATE_" + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def read(path, expected):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_file() and not path.is_symlink(),
         "CANONICAL_SOURCE")
    raw = path.read_bytes()
    need((len(raw), sha(raw)) == expected, "EXACT_SOURCE_" + path.name)
    return raw


def exact(text, old, new, count=1):
    need(text.count(old) == count, "UNIQUE_REPLACEMENT_" + old[:80])
    return text.replace(old, new)


def function(text, name):
    nodes = [node for node in ast.parse(text).body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name]
    need(len(nodes) == 1, "UNIQUE_TOP_LEVEL_" + name)
    node = nodes[0]
    return "".join(text.splitlines(True)[node.lineno - 1:node.end_lineno])


def replace_function(text, name, replacement):
    return exact(text, function(text, name), replacement.rstrip() + "\n")


def constant(text, name, value):
    nodes = [n for n in ast.parse(text).body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    need(len(nodes) == 1, "UNIQUE_CONSTANT_" + name)
    node = nodes[0]
    before = "".join(text.splitlines(True)[node.lineno - 1:node.end_lineno])
    return exact(text, before, name + " = " + repr(value) + "\n")


def module(raw, path, name):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value


def derive_activation(raw, product):
    text = raw.decode()
    text = constant(text, "MIGRATION_UNBOUND", product is None)
    text = constant(text, "APK_SHA", None if product is None else product["apk_sha256"])
    text = exact(text, "VERSION_CODE, VERSION_NAME = 568766026, '0.568766026.0-hcsn-local-bg'",
                 "VERSION_CODE, VERSION_NAME = 568766027, '0.568766027.0-hcsn-local-bg'")
    return text.encode()


def derive_start(raw, contract):
    text = raw.decode()
    text = constant(text, "PROTOCOL", "hepta.ordinary-start-attempt-htp316-027.v1")
    text = constant(text, "PRODUCT_VERSION", 568766027)
    text = constant(text, "PRODUCT_NAME", "0.568766027.0-hcsn-local-bg")
    normalized = {"model_profile": contract.PROFILE, "model_sha256": contract.STEM_SHA,
                  "compute": "npu", "context_tokens": 0, "threads": 1,
                  "visual_observation_only": False, "minimum_available_bytes": 268435456}
    replacement = '''def require_hcsn_configuration(config,runtime):
    # Exact producer metadata for this separate 027 HTP profile, not inference proof.
    source = __SOURCE__
    normalized = __NORMALIZED__
    need(type(runtime) is dict and set(runtime) == set(source)
         and all(type(runtime[k]) is type(v) and runtime[k] == v for k,v in source.items()),
         'exact HTP316 source/configuration/cancellation ABI required')
    need(type(config) is dict and set(config) == CONFIG_FIELDS == set(normalized)
         and all(type(config[k]) is type(v) and config[k] == v for k,v in normalized.items()),
         'original StartAttempt metadata differs from HTP316 producer')
    return {'source_abi_bound':True,'producer_metadata_bound':True,
        'embedded_weight_bytes_verified':False,'gpu_inference_verified':False,
        'npu_inference_verified':False,'asset_verification_required_independently':True}
'''.replace("__SOURCE__", repr(contract.RUNTIME)).replace("__NORMALIZED__", repr(normalized))
    return replace_function(text, "require_hcsn_configuration", replacement).encode()


def derive_preparation(raw, contract):
    text = raw.decode()
    old_runtime = ast.literal_eval(next(n.value for n in ast.parse(text).body if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "RUNTIME" for t in n.targets)))
    old_wire = json.dumps(old_runtime, ensure_ascii=False, indent=2).encode()
    need((len(old_wire), sha(old_wire)) == (738, "245ecf3417354c9897823be950272e60e4b2129146a7c900d9116c2e1e9893d7"),
         "ORIGINAL_JSONOBJECT_SERIALIZATION_REPRODUCED")
    new_wire = json.dumps(contract.RUNTIME, ensure_ascii=False, indent=2).encode()
    need((len(new_wire), sha(new_wire)) == (899, "9259afae6285dd48392b09524b4429f3282e48cf664b6c1071845632c4694f36"),
         "REVIEWED_EXPECTED_HTP_SERIALIZATION")
    text = constant(text, "DOMAIN", "hepta.c27.htp316-ui-preparation-refusal.v1")
    text = constant(text, "VERSION", 568766027)
    text = constant(text, "VERSION_NAME", "0.568766027.0-hcsn-local-bg")
    text = constant(text, "RUNTIME", contract.RUNTIME)
    text = exact(text, "hepta-leased-stem-gles31-f64-state316-notally", contract.PROFILE, 2)
    text = exact(text, "'gpu'", "'npu'", 3)
    text = exact(text, "hepta.local-runtime.leased-stem-phone.v1", contract.SCHEMA)
    text = exact(text, "134217728", "268435456")
    text = exact(text, "== 738", "== 899")
    text = exact(text, "738-byte", "899-byte")
    text = exact(text, "245ecf3417354c9897823be950272e60e4b2129146a7c900d9116c2e1e9893d7", sha(new_wire))
    text = exact(text, "state.get('expected_compute') == 'npu',",
        "state.get('expected_compute') == 'npu'\n"
        "         and state.get('controller_protocol') == 'hepta.ordinary-owned-ui.htp316-027.v1'\n"
        "         and state.get('controller_evidence_route') == 'hepta.htp316.controller-evidence-route.v1',")
    # Only explanatory product labels change below; timing, history, process,
    # independent absence, held-file and original release algorithms stay intact.
    text = text.replace("bound026", "bound027").replace("to026", "to027").replace("not026", "not027")
    text = text.replace("original026", "original027").replace("two026", "two027").replace("installed026", "installed027")
    text = text.replace("producer-tested026", "explicit027").replace("/316 GPU", "/316 HTP")
    first = ast.parse(text).body[0]
    need(isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant), "PREPARATION_DOCSTRING")
    prior = "".join(text.splitlines(True)[:first.end_lineno])
    doc = ('"""Separate 027 HTP preparation-refusal consumer derived from frozen C26.\n\n'
           'The original history, clock, process, marker and two-absence release\n'
           'algorithms are retained. Only exact product/profile/runtime identities\n'
           'change. Expected 899-byte runtime serialization is a source-derived pin;\n'
           'the actual saved phone file must independently match it. This source\n'
           'does not establish a successful phone run or HTP execution.\n"""\n')
    text = exact(text, prior, doc)
    return text.encode(), new_wire


def derive_driver(raw, activation, start, preparation, support_raw, fragment, build_binding, support):
    text = raw.decode()
    expected_sha = None if build_binding is None else sha(support.encoded(build_binding))
    product = None if build_binding is None else support.product(build_binding, expected_sha)
    for key, value in {"__BUILD_BINDING__": build_binding, "__BUILD_BINDING_SHA256__": expected_sha,
                       "__PRODUCT_BINDING__": product, "__SUPPORT_PIN__": pin(support_raw)}.items():
        fragment = exact(fragment, key, repr(value))
    begin = text.index("LEASED316_SOURCE_PINS=")
    end = text.index("def npu_business_api():", begin)
    text = text[:begin] + fragment + "\n\n" + text[end:]
    for old, new in ALIASES.items():
        text = re.sub(r"\b" + re.escape(old) + r"\b", new, text)
    text = constant(text, "ACTIVATION_CONSUMER_SHA", sha(activation))
    text = constant(text, "START_REFUSAL_PIN", pin(start))
    text = constant(text, "HTP316_START_PREPARATION_PIN", pin(preparation))
    text = exact(text, "/ 'ordinary_activation_consumer.py'", "/ 'ordinary_activation_consumer027.py'")
    text = exact(text, "/ 'ordinary_start_refusal.py'", "/ 'ordinary_start_refusal027.py'")
    text = exact(text, "/ 'ordinary_leased316_start_preparation.py'", "/ 'ordinary_htp316_start_preparation.py'")
    text = exact(text, "value.PRODUCT_VERSION == 568766026 and value.PRODUCT_NAME == '0.568766026.0-hcsn-local-bg'",
                 "value.PRODUCT_VERSION == 568766027 and value.PRODUCT_NAME == '0.568766027.0-hcsn-local-bg'")
    text = exact(text, "'026 preparation consumer source changed'", "'027 HTP preparation consumer source changed'")
    text = exact(text, "'hepta_026_preparation_consumer_pinned'", "'hepta_027_htp_preparation_consumer_pinned'")
    runtime = '''def runtime_configuration(value):
    try:
        return htp316_contract_api().runtime_configuration(value)
    except ValueError as error:
        need(False,str(error))
'''
    text = replace_function(text, "runtime_configuration", runtime)
    readiness = '''def start_readiness_visible(node, state):
    return htp316_readiness_visible(node, state)
'''
    text = replace_function(text, "start_readiness_visible", readiness)
    workflow = '''def tool_workflow_consumer(terminal):
    need(type(terminal) is dict and terminal.get('model_profile') == HTP316_PROFILE
         and htp316_note_api().applies(terminal), '027 terminal cannot fall back to a retired or foreign model')
    return htp316_note_api()
'''
    text = replace_function(text, "tool_workflow_consumer", workflow)
    text = exact(text, "else native_tool_origin.maximum if native_tool_read else 262144 if moto_note_read else 4194304)",
        "else native_tool_origin.maximum if native_tool_read else 262144 if moto_note_read\n"
        "                   else htp316_support_api().read_limit(relative, self.state, htp316_note_api())\n"
        "                   if htp316_selected(self.state) and htp316_note_api().allowed_path(relative, self.state)\n"
        "                   else 4194304)")
    collector = function(text, "collect_general_observation")
    begin = collector.index("        if terminal is not None and htp316_selected(state):")
    end = collector.index("        elif terminal is not None and (hcsn_note_api()", begin)
    replacement = '''        if terminal is not None and htp316_selected(state):
            try:
                htp316_support_api().collect(terminal['value'], state, data, capture, htp316_note_api())
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_htp316:
                data['htp316_linked_evidence_error'] = str(invalid_htp316)
'''
    updated = collector[:begin] + replacement + collector[end:]
    text = exact(text, collector, updated)
    text = exact(text, "    args = parser.parse_args()\n", "    args = parser.parse_args()\n"
        "    htp316_require_build()  # Before any protocol, session, lock or Phone operation.\n"
        "    if args.command == 'create':\n"
        "        need(args.ordinary_main_vd is True, '027 HTP requires a new ordinary Main virtual display')\n")
    text = exact(text, "args.version_code == 568766026", "args.version_code == 568766027")
    text = exact(text, "'explicit expected version code 150 or later required'", "'exact explicit 027 product version required'")
    text = exact(text, "0\\\\.568766026\\\\.0\\\\-hcsn\\\\-local\\\\-bg", "0\\\\.568766027\\\\.0\\\\-hcsn\\\\-local\\\\-bg", 2)
    text = exact(text, "'host_boot': Path('/proc/sys/kernel/random/boot_id').read_text().strip(), 'phone_boot': None,",
        "'controller_protocol': CONTROLLER_PROTOCOL, 'controller_evidence_route': CONTROLLER_EVIDENCE_ROUTE,\n"
        "                'controller_product_binding_sha256': HTP316_BUILD_BINDING_SHA256,\n"
        "                'host_boot': Path('/proc/sys/kernel/random/boot_id').read_text().strip(), 'phone_boot': None,")
    text = exact(text, "        ordinary_main_mode(state)\n", "        htp316_require_state(state)\n        ordinary_main_mode(state)\n")
    compile(text, "ordinary_task_driver027.py", "exec")
    return text.encode()


def functions(text):
    lines = text.splitlines(True)
    result = {}
    def walk(nodes, prefix=""):
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                result[prefix + node.name] = "".join(lines[node.lineno - 1:node.end_lineno])
            elif isinstance(node, ast.ClassDef):
                walk(node.body, prefix + node.name + ".")
    walk(ast.parse(text).body)
    return result


def driver_preservation(original, successor):
    old = functions(original.decode())
    new = functions(successor.decode())
    changed = {"activation_api", "start_refusal_api", "leased316_contract_api", "leased316_note_api",
               "leased316_selected", "leased316_readiness_visible", "hcsn_profile_admitted",
               "tool_workflow_consumer", "runtime_configuration", "start_readiness_visible", "Phone.private", "collect_general_observation", "main"}
    preserved = []
    modified = []
    for name, value in old.items():
        next_name = ALIASES.get(name, name)
        need(next_name in new, "INHERITED_FUNCTION_REMOVED_" + name)
        candidate = new[next_name]
        normalized = candidate
        for before, after in ALIASES.items():
            normalized = re.sub(r"\b" + re.escape(after) + r"\b", before, normalized)
        if name not in changed:
            need(value == normalized, "UNREVIEWED_INHERITED_FUNCTION_CHANGE_" + name)
            preserved.append({"name": name, "original_sha256": sha(value.encode()),
                              "successor_sha256": sha(candidate.encode()), "route_identifier_rename_only": value != candidate})
        else:
            modified.append({"name": name, "successor_name": next_name, "original_sha256": sha(value.encode()),
                             "successor_sha256": sha(candidate.encode())})
    required = ["load_protocol", "Phone.lock_check", "Phone.wire", "Phone.command", "Phone.installed",
                "physical", "create", "release", "tap", "operation_lock_deadline", "acquire_operation_lock",
                "operation_lock_identity", "general_journal_identity", "general_start_settings"]
    for name in required:
        need(name in old and name in new, "REQUIRED_GUARD_PRESENT_" + name)
        value = new[name]
        for before, after in ALIASES.items():
            value = re.sub(r"\b" + re.escape(after) + r"\b", before, value)
        need(value == old[name], "ORIGINAL_GUARD_ALGORITHM_" + name)
    return {"schema": "hepta.027-controller-original-function-preservation.v1",
            "original": pin(original), "successor": pin(successor), "preserved": preserved,
            "explicit_route_and_identity_changes": modified, "required_guard_functions": required,
            "old_state_edited": False, "old_lease_reused": False, "phone_execution_claimed": False}


def function_preservation(original, successor, allowed):
    before, after = functions(original.decode()), functions(successor.decode())
    need(set(before) == set(after), "DEPENDENCY_FUNCTION_INVENTORY")
    changes = []
    for name in before:
        if before[name] != after[name]:
            need(name in allowed, "DEPENDENCY_UNDECLARED_FUNCTION_CHANGE_" + name)
            changes.append({"name": name, "original_sha256": sha(before[name].encode()),
                            "successor_sha256": sha(after[name].encode())})
    return {"original": pin(original), "successor": pin(successor), "function_count": len(before),
            "unchanged_count": len(before) - len(changes), "changed": changes}


def file_ref(path, maximum=512 * 1024 * 1024):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_file()
         and not path.is_symlink() and path.stat().st_nlink == 1 and 0 <= path.stat().st_size <= maximum,
         "BOUNDED_CANONICAL_REFERENCE")
    first = path.stat()
    raw = path.read_bytes()
    second = path.stat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(first) == fields(second) and len(raw) == first.st_size, "REFERENCE_CHANGED_DURING_READ")
    return {"path": str(path), **pin(raw)}, raw


def read_ref(ref, maximum=512 * 1024 * 1024):
    need(type(ref) is dict and {"path", "bytes", "sha256"}.issubset(ref), "COMPLETE_REFERENCE")
    actual, raw = file_ref(ref["path"], maximum)
    need(all(type(ref[k]) is type(actual[k]) and ref[k] == actual[k] for k in actual), "REFERENCE_IDENTITY")
    return raw


def actual_binding(complete_path, support, binder_path):
    complete_ref, raw = file_ref(complete_path, 1048576)
    complete = json.loads(raw)
    need(complete.get("schema") == "hepta.027-controller-product-binding-build.v1.complete"
         and complete.get("passed") is True and complete.get("installation_observed") is False
         and complete.get("business_success_claimed") is False, "ACTUAL_BINDER_COMPLETION")
    result = json.loads(read_ref(complete["result"], 32 * 1024 * 1024))
    need(result.get("schema") == "hepta.027-controller-product-binding-build.v1" and result.get("passed") is True
         and result.get("apk_installed") is False and result.get("business_success_claimed") is False,
         "ACTUAL_BINDER_RESULT")
    binder_ref, unused = file_ref(binder_path, 131072)
    need(all(result["builder"].get(k) == v for k, v in binder_ref.items()), "EXACT_BINDER_ENTRY")
    need(complete["binding"] == result["binding"], "COMPLETE_BINDING_REFERENCE")
    raw = read_ref(complete["binding"], 1048576)
    value = json.loads(raw)
    need(raw == support.encoded(value), "CANONICAL_PRODUCT_BINDING")
    support.binding(value, sha(raw))
    need(result.get("signed_apk", {}).get("sha256") == value["deployment"]["apk_sha256"], "ACTUAL_SIGNED_APK_BINDING")
    read_ref(result["signed_apk"])
    commands = result.get("commands")
    need(type(commands) is list and len(commands) == 1 and commands[0].get("name") == "verify-existing-apk-signature"
         and commands[0].get("returncode") == 0 and commands[0].get("timed_out") is False,
         "ACTUAL_SIGNATURE_COMMAND")
    for key in ("stdout", "stderr"):
        stream = read_ref(commands[0][key], 32 * 1024 * 1024)
        need(pin(stream) == value["signature_verification"][key], "SIGNATURE_STREAM_PIN")
    source_root = Path(complete["binding"]["path"]).parent
    models = {}
    for name, expected in value["model_payloads"].items():
        model_ref, raw = file_ref(source_root / "model" / name, 1048576)
        need(pin(raw) == expected, "BINDER_MODEL_PAYLOAD")
        models[name] = raw
    return value, models, complete_ref


def write(root, name, raw):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(raw)
    need(path.read_bytes() == raw, "OUTPUT_READBACK")
    return {"path": str(path), **pin(raw)}


def source_inputs(driver_path, originals_dir, route_dir, entry_dir):
    originals = {"ordinary_task_driver026.original.py": read(driver_path, ORIGINAL["ordinary_task_driver026.original.py"])}
    for name, expected in ORIGINAL.items():
        if name != "ordinary_task_driver026.original.py":
            originals[name] = read(originals_dir / name, expected)
    route = {name: read(route_dir / name, expected) for name, expected in ROUTE_PINS.items()}
    support_raw = read(entry_dir / "htp316_controller_support.py", SUPPORT_PIN)
    fragment = read(entry_dir / "driver_htp_block.py.inc", FRAGMENT_PIN).decode()
    support = module(support_raw, entry_dir / "htp316_controller_support.py", "controller_support_027")
    contract = module(route["htp316_receipt_contract.py"], route_dir / "htp316_receipt_contract.py", "controller_contract_027")
    return originals, route, support_raw, fragment, support, contract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver026", type=Path, required=True)
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--route", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--original-controller-dir", type=Path)
    parser.add_argument("--binding-complete", type=Path)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    need(args.preview != (args.binding_complete is not None), "EXACT_PREVIEW_OR_ACTUAL_BINDING_MODE")
    need(args.preview or args.original_controller_dir is not None, "COMPLETE_ORIGINAL_CONTROLLER_DEPENDENCIES_REQUIRED")
    entry = Path(__file__).resolve(strict=True).parent
    paths = {key: getattr(args, key).resolve(strict=True) for key in ("driver026", "originals", "route", "protocol")}
    out = args.out
    need(out.is_absolute() and out.resolve() == out and not out.exists(), "NEW_CANONICAL_OUTPUT")
    protected = [entry, *paths.values()]
    if args.original_controller_dir is not None:
        protected.append(args.original_controller_dir.resolve(strict=True))
    if args.binding_complete is not None:
        protected.append(args.binding_complete.resolve(strict=True).parent)
    need(all(out != source and out not in source.parents and source not in out.parents for source in protected),
         "OUTPUT_OVERLAPS_INPUT")
    original, route, support_raw, fragment, support, contract = source_inputs(
        paths["driver026"], paths["originals"], paths["route"], entry)
    build_binding, models, binding_ref = (None, {}, None) if args.preview else actual_binding(
        args.binding_complete.resolve(strict=True), support, entry / "bind_product027.py")
    product = None if build_binding is None else support.product(build_binding, sha(support.encoded(build_binding)))
    activation = derive_activation(original["ordinary_activation_consumer.py"], product)
    start = derive_start(original["ordinary_start_refusal.py"], contract)
    preparation, expected_runtime = derive_preparation(original["ordinary_leased316_start_preparation.py"], contract)
    driver = derive_driver(original["ordinary_task_driver026.original.py"], activation, start, preparation,
                           support_raw, fragment, build_binding, support)
    driver_text = driver.decode()
    nodes = ast.parse(original["ordinary_task_driver026.original.py"]).body
    protocol_pins = ast.literal_eval(next(node.value for node in nodes if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "MODULE_PINS" for t in node.targets)))
    protocol = {name: read(paths["protocol"] / name, (expected["bytes"], expected["sha256"]))
                for name, expected in protocol_pins.items()}
    guard_pin = ast.literal_eval(next(node.value for node in nodes if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "_PRECREATE_BUSY_GUARD" for t in node.targets)))
    busy_guard = read(paths["protocol"] / "CURRENT_DOMAIN_GUARD.py", (guard_pin["bytes"], guard_pin["sha256"]))
    new_guard = {**guard_pin, "path": str(out / "controller/deps/admission/CURRENT_DOMAIN_GUARD.py")}
    driver = constant(driver_text, "_PRECREATE_BUSY_GUARD", new_guard).encode()
    audits = {"driver": driver_preservation(original["ordinary_task_driver026.original.py"], driver),
              "activation": function_preservation(original["ordinary_activation_consumer.py"], activation, set()),
              "start": function_preservation(original["ordinary_start_refusal.py"], start, {"require_hcsn_configuration"}),
              "preparation": function_preservation(original["ordinary_leased316_start_preparation.py"], preparation,
                  {"require_product", "historical_times", "validate_structure", "CompleteConsumer.release_admission", "bind"})}
    outputs = {"controller/ordinary_task_driver027.py": driver,
               "controller/ordinary_activation_consumer027.py": activation,
               "controller/ordinary_start_refusal027.py": start,
               "controller/ordinary_htp316_start_preparation.py": preparation,
               "controller/ordinary_notally_workflow.py": original["ordinary_notally_workflow.py"],
               "controller/htp316_controller_support.py": support_raw,
               "controller/deps/admission/CURRENT_DOMAIN_GUARD.py": busy_guard,
               "EXPECTED-HTP-RUNTIME.json": expected_runtime}
    outputs.update({"controller/htp316/" + name: raw for name, raw in route.items()})
    outputs.update({"controller/protocol/" + name: raw for name, raw in protocol.items()})
    outputs.update({"deps/htp316/" + name: raw for name, raw in models.items()})
    copied = []
    if args.original_controller_dir is not None:
        directory = args.original_controller_dir.resolve(strict=True)
        for path in sorted(directory.glob("*.py")):
            name = "controller/" + path.name
            if name in outputs or path.name in ("ordinary_activation_consumer.py", "ordinary_start_refusal.py",
                "ordinary_leased316_start_preparation.py", "ordinary_task_driver.py", "ordinary_task_driver026.py"):
                continue
            reference, raw = file_ref(path, 2 * 1024 * 1024)
            outputs[name] = raw
            copied.append(reference)
    required = {node.value for node in ast.walk(ast.parse(driver)) if isinstance(node, ast.Constant)
                and type(node.value) is str and re.fullmatch(r"(?:ordinary|hcsn)_[A-Za-z0-9_]+\.py", node.value)}
    missing = sorted(name for name in required if "controller/" + name not in outputs)
    need(args.preview or not missing, "MISSING_ORIGINAL_LAZY_DEPENDENCIES_" + ",".join(missing))
    out.mkdir(mode=0o700)
    files = [write(out, name, raw) for name, raw in sorted(outputs.items())]
    for name, audit in audits.items():
        files.append(write(out, "reviews/" + name + "-preservation.json", encoded(audit)))
    for old_name, new_name in [("ordinary_task_driver026.original.py", "controller/ordinary_task_driver027.py"),
        ("ordinary_activation_consumer.py", "controller/ordinary_activation_consumer027.py"),
        ("ordinary_start_refusal.py", "controller/ordinary_start_refusal027.py"),
        ("ordinary_leased316_start_preparation.py", "controller/ordinary_htp316_start_preparation.py")]:
        diff = "".join(difflib.unified_diff(original[old_name].decode().splitlines(True), outputs[new_name].decode().splitlines(True),
                                           fromfile="original/" + old_name, tofile=new_name))
        files.append(write(out, "diffs/" + old_name + ".patch", diff.encode()))
    again = source_inputs(paths["driver026"], paths["originals"], paths["route"], entry)
    need(again[:4] == (original, route, support_raw, fragment), "ORIGINAL_INPUT_CHANGED")
    report = {"schema": "hepta.027-explicit-controller-source-generation.v1", "passed": True,
              "preview_unbound": args.preview, "phone_operations": 0, "actual_phone_business_verified": False,
              "actual_product_binding": binding_ref, "controller_entry": str(out / "controller/ordinary_task_driver027.py"),
              "files": files, "copied_original_dependencies": copied, "missing_original_dependencies": missing,
              "source_generation_complete": True, "device_execution_claimed": False,
              "binding_generation_required": args.preview, "old_controller_edited": False,
              "runtime_json_status": "EXPECTED_SERIALIZATION_FROM_FIXED_PRODUCER_SOURCE_NOT_PHONE_OBSERVATION",
              "expected_runtime": pin(expected_runtime), "maximum_htp_linked_files": 2686,
              "inherited_aggregate_linked_byte_ceiling": 67108864, "binder_entry": file_ref(entry / "bind_product027.py")[0]}
    write(out, "RESULT.json", encoded(report))
    print(json.dumps({"passed": True, "output": str(out), "preview_unbound": args.preview,
                      "missing_original_dependencies": len(missing), "phone_operations": 0}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
