"""Build review-only patches against the exact failed control and dc7 inputs."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path
import profile_contract as contract

PINS = {
    "OFFICIAL_BYTE_ABI.py": "65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39",
    "ORIGINAL_HIA_PROGRAM_NATIVE.py": "5bac6e889e87b82a1b5169908357e4fe582b3bdd76e8cae0f6bde70db3211066",
    "ORIGINAL_COMPILE_STAGE.py": "d979f817f1ca3a0bc2d8f53949917eb2ea8efe994b7340063c39678c5a1c6daa",
}
COMPILER_BASE = "dc7c2d68440cc030426054e19665b6f20a85290a"
CONTROL_BASE = "1123f069fb3cdad4713ba4300fa17ca32bd7518b"
CONTROL_PATH = ("research/cell_system_review_20261231/"
                "gaussian_prior_native78_github_r0/source/compile_stage.py")


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("candidate edit requires one exact original context")
    return text.replace(before, after, 1)


def function_text(name):
    source = Path(contract.__file__).read_text()
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == name)
    return "\n".join(source.splitlines()[node.lineno - 1:node.end_lineno]) + "\n"


def candidates(inputs):
    originals = {}
    for name, digest in PINS.items():
        raw = (inputs / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("candidate parent source identity mismatch: " + name)
        originals[name] = raw.decode("utf-8")
    abi = originals["OFFICIAL_BYTE_ABI.py"]
    new_constant = "BORROWED_ONLY_PROFILE = " + repr(contract.BORROWED_ONLY_PROFILE) + "\n\n\n"
    abi = replace_once(
        abi, "def _reference_normalize_exports(exports, program):",
        new_constant + function_text("_require_borrowed_only_profile") +
        "\n\ndef _reference_normalize_exports(exports, program, *, borrowed_export_profile=None):")
    abi = replace_once(abi, '''    if not exports:
        return ()
    document = program.as_dict()
    if program.structured_bytes is not None or "exports" in document:
        _reject("borrowed-byte profile cannot extend a nominal/scalar export contract", "E_HIA_BYTE_ABI")
''', '''    if borrowed_export_profile is None and not exports:
        return ()
    document = program.as_dict()
    if borrowed_export_profile is None:
        if program.structured_bytes is not None or "exports" in document:
            _reject("borrowed-byte profile cannot extend a nominal/scalar export contract", "E_HIA_BYTE_ABI")
    else:
        try:
            _require_borrowed_only_profile(
                borrowed_export_profile, exports, program.structured_bytes, document)
        except ValueError as error:
            _reject(str(error), "E_HIA_BYTE_ABI")
''')
    abi = replace_once(abi, "def normalize_exports(exports, program):",
                       "def normalize_exports(exports, program, *, borrowed_export_profile=None):")
    abi = replace_once(abi, '''    owner = selected_byte_wrapper(globals())
    if owner is not None:
        return owner.invoke('normalize_exports', (exports, program))
''', '''    owner = selected_byte_wrapper(globals())
    if borrowed_export_profile is not None:
        if owner is not None:
            from .hia_program_native import _reject
            _reject("selected byte wrapper has no borrowed-only profile qualification", "E_HIA_BYTE_ABI")
        return _reference_normalize_exports(
            exports, program, borrowed_export_profile=borrowed_export_profile)
    if owner is not None:
        return owner.invoke('normalize_exports', (exports, program))
''')
    native = originals["ORIGINAL_HIA_PROGRAM_NATIVE.py"]
    for name in ("emit_program_machine", "_emit_program_machine_with_encoding"):
        native = replace_once(
            native, f"def {name}(program, *, target=TARGET, machine_plan=None, foreign_buffer_exports=()):",
            f"def {name}(program, *, target=TARGET, machine_plan=None, foreign_buffer_exports=(),\n"
            "                         borrowed_export_profile=None):")
    native = replace_once(native, '''            program, target=target, machine_plan=machine_plan,
            foreign_buffer_exports=foreign_buffer_exports)
''', '''            program, target=target, machine_plan=machine_plan,
            foreign_buffer_exports=foreign_buffer_exports,
            borrowed_export_profile=borrowed_export_profile)
''')
    native = replace_once(native, '''    from .hia_native_byte_abi import normalize_exports, PROFILE as BYTE_PROFILE
    byte_exports = normalize_exports(foreign_buffer_exports, checked)
''', '''    from .hia_native_byte_abi import normalize_exports, PROFILE as BYTE_PROFILE, BORROWED_ONLY_PROFILE
    byte_exports = normalize_exports(
        foreign_buffer_exports, checked, borrowed_export_profile=borrowed_export_profile)
''')
    native = replace_once(native, '''    exports = tuple(sorted(emitter.exports))
    _inspect_object(obj, exports)
''', '''    exports = tuple(sorted(emitter.exports))
    if borrowed_export_profile is not None and exports != tuple(name for name, _ in byte_exports):
        _reject("borrowed-only profile emitted unexpected public symbols", "E_HIA_PROGRAM_ABI")
    _inspect_object(obj, exports)
''')
    native = replace_once(native, '''    return HIAProgramMachine(obj, text, sha256(obj).hexdigest(), checked.sha256,
                             before, exports, BYTE_PROFILE if byte_exports else PROFILE, target, checked.input_sha256,
''', '''    export_profile = (BORROWED_ONLY_PROFILE if borrowed_export_profile is not None
                      else BYTE_PROFILE if byte_exports else PROFILE)
    return HIAProgramMachine(obj, text, sha256(obj).hexdigest(), checked.sha256,
                             before, exports, export_profile, target, checked.input_sha256,
''')
    native = replace_once(native, '''    if not isinstance(image, HIAProgramMachine) or image != emit_program_machine(
            program, target=image.target, machine_plan=machine_plan,
            foreign_buffer_exports=image.foreign_buffer_exports):
''', '''    from .hia_native_byte_abi import BORROWED_ONLY_PROFILE
    if not isinstance(image, HIAProgramMachine) or image != emit_program_machine(
            program, target=image.target, machine_plan=machine_plan,
            foreign_buffer_exports=image.foreign_buffer_exports,
            borrowed_export_profile=(image.profile if image.profile == BORROWED_ONLY_PROFILE else None)):
''')
    native = replace_once(native, '''            "external_abi": ("SysV AMD64 scalar C functions plus explicit synchronous borrowed-byte pointer/length entrypoints"
                             if image.foreign_buffer_exports else
''', '''            "external_abi": ("SysV AMD64 explicit synchronous borrowed-byte pointer/length entrypoint; no scalar exports"
                             if image.profile == BORROWED_ONLY_PROFILE else
                             "SysV AMD64 scalar C functions plus explicit synchronous borrowed-byte pointer/length entrypoints"
                             if image.foreign_buffer_exports else
''')
    native = replace_once(native, '''                          command_log=None, bounded_resource_limits=None, foreign_buffer_exports=()):
''', '''                          command_log=None, bounded_resource_limits=None, foreign_buffer_exports=(),
                          borrowed_export_profile=None, parent_death_guard=False):
''')
    native = replace_once(native, '''    image = emit_program_machine(program, target=target, foreign_buffer_exports=foreign_buffer_exports)
''', '''    image = emit_program_machine(
        program, target=target, foreign_buffer_exports=foreign_buffer_exports,
        borrowed_export_profile=borrowed_export_profile)
''')
    native = replace_once(native, '''                                     linker=linker, command_log=command_log)
''', '''                                     linker=linker, command_log=command_log,
                                     parent_death_guard=parent_death_guard)
''')

    recipe = originals["ORIGINAL_COMPILE_STAGE.py"]
    recipe_constants = (
        "BORROWED_ONLY_PROFILE = " + repr(contract.BORROWED_ONLY_PROFILE) + "\n"
        "CORE_SOURCE_SHA256 = " + repr(contract.CORE_SOURCE_SHA256) + "\n"
        "CORE_SOURCE_BYTES = " + repr(contract.CORE_SOURCE_BYTES) + "\n"
        "CORE_HEADER = " + repr(contract.CORE_HEADER) + "\n\n\n")
    recipe = replace_once(recipe, "COUNTS = {}\n\n\n", "COUNTS = {}\n" + recipe_constants +
                          function_text("_close_scalar_exports_source") + "\n\n")
    recipe = replace_once(recipe, '''        program = assembly.assemble_program(source)
''', '''        compile_source = _close_scalar_exports_source(source)
        C.write_new(output / "COMPILE_INPUT.hepta", compile_source)
        C.save(output / "COMPILE_INPUT_DERIVATION.json", {
            "schema": "hepta.native78.borrowed-only-compile-input.v1",
            "original": {"bytes": len(source), "sha256": hashlib.sha256(source).hexdigest()},
            "derived": {"bytes": len(compile_source), "sha256": hashlib.sha256(compile_source).hexdigest()},
            "operation": "insert one exports() directive after the pinned header",
            "borrowed_export_profile": BORROWED_ONLY_PROFILE,
            "foreign_buffer_exports": [["f0", 21073]],
            "old_profile_qualification_reused": False})
        program = assembly.assemble_program(compile_source)
''')
    recipe = replace_once(recipe, '''        C.need(program.scalar_entrypoints == frozenset(), "only explicit borrowed export")
''', '''        C.need(document.get("exports") == [] and program.scalar_entrypoints == frozenset(),
               "explicitly empty scalar exports; only the named borrowed export")
''')
    recipe = replace_once(recipe, '''            command_log=commands, foreign_buffer_exports=(("f0", 21073),))
        C.save(output / "BUILD_RECEIPT.private.json", receipt)
''', '''            command_log=commands, foreign_buffer_exports=(("f0", 21073),),
            borrowed_export_profile=BORROWED_ONLY_PROFILE, parent_death_guard=True)
        C.save(output / "BUILD_RECEIPT.private.json", receipt)
        C.need(receipt.get("profile") == BORROWED_ONLY_PROFILE and
               receipt.get("exports") == ["f0"] and
               receipt.get("foreign_buffer_exports") == [["f0", 21073]],
               "the new receipt preserves the exact single borrowed export")
''')
    return (
        ("compiler", "hepta/hia_native_byte_abi.py", originals["OFFICIAL_BYTE_ABI.py"], abi),
        ("compiler", "hepta/hia_program_native.py", originals["ORIGINAL_HIA_PROGRAM_NATIVE.py"], native),
        ("control", CONTROL_PATH, originals["ORIGINAL_COMPILE_STAGE.py"], recipe),
    )


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def generate(inputs, destination, private_candidates):
    rows, patches = [], {"compiler": [], "control": []}
    for group, path, original, candidate in candidates(inputs):
        ast.parse(candidate)
        target = private_candidates / group / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(candidate)
        patches[group].extend(difflib.unified_diff(
            original.splitlines(keepends=True), candidate.splitlines(keepends=True),
            fromfile="a/" + path, tofile="b/" + path))
        rows.append({"group": group, "path": path,
                     "base_commit": COMPILER_BASE if group == "compiler" else CONTROL_BASE,
                     "original": identity(original.encode()), "candidate": identity(candidate.encode())})
    for group, lines in patches.items():
        (destination / (group.upper() + "_CANDIDATE.patch")).write_text("".join(lines))
    source = (inputs / "ORIGINAL_CORE.hepta").read_bytes()
    derived = contract._close_scalar_exports_source(source)
    manifest = {"schema": "hepta.native78.export-candidate.v1", "status": "review_only_not_qualified",
                "compiler_base": COMPILER_BASE, "control_base": CONTROL_BASE,
                "new_profile": contract.BORROWED_ONLY_PROFILE, "files": rows,
                "compile_source": {"original": identity(source), "derived": identity(derived),
                                   "insertion": "exports() followed by LF after exact header"},
                "execution": {"assemble": 0, "build": 0, "emit": 0, "compile": 0,
                              "vm": 0, "native": 0, "workflow_dispatch": 0}}
    (destination / "CANDIDATE_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--private-candidates", type=Path, required=True)
    options = parser.parse_args()
    manifest = generate(options.inputs, options.destination, options.private_candidates)
    print(json.dumps({"status": manifest["status"], "candidate_files": len(manifest["files"]),
                      "execution": manifest["execution"]}, sort_keys=True))
