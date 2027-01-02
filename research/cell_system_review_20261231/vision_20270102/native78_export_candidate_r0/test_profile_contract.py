"""Bounded pure checks; never import or execute either compiler candidate."""
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

import build_candidate as builder
import profile_contract as contract


def node(source, name, kind=ast.FunctionDef):
    return next(item for item in ast.parse(source).body
                if isinstance(item, kind) and item.name == name)


def tree(value):
    if isinstance(value, list):
        return [tree(item) for item in value]
    return ast.dump(value, include_attributes=False)


def checks(inputs):
    passed = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        passed.append(name)

    def refuses(name, function, *args):
        try:
            function(*args)
        except ValueError:
            passed.append(name)
        else:
            raise AssertionError(name)

    source = (inputs / "ORIGINAL_CORE.hepta").read_bytes()
    derived = contract._close_scalar_exports_source(source)
    h = len(contract.CORE_HEADER)
    check("exact_single_directive_insertion", derived == source[:h] + b"exports()\n" + source[h:])
    check("original_restored_byte_for_byte", derived[:h] + derived[h + 10:] == source)
    check("derived_length_is_original_plus_10", len(derived) == len(source) + 10)
    for index, bad in enumerate((source.decode(), bytearray(source), None, True, 1,
                                 source + b"\n", source[:-1], derived,
                                 source[:h] + b"X" + source[h + 1:], b"X" + source[1:])):
        refuses("reject_changed_source_" + str(index), contract._close_scalar_exports_source, bad)
    profile, manifest, document = contract.BORROWED_ONLY_PROFILE, (("f0", 21073),), {"exports": []}
    contract._require_borrowed_only_profile(profile, manifest, None, document)
    passed.append("admit_exact_new_profile_shape")
    for index, bad in enumerate((None, True, 1, "", profile + ".unknown", profile.encode())):
        refuses("reject_profile_" + str(index), contract._require_borrowed_only_profile,
                bad, manifest, None, document)
    for index, bad in enumerate((None, True, [], list(manifest), (), manifest * 2)):
        refuses("reject_manifest_shape_" + str(index), contract._require_borrowed_only_profile,
                profile, bad, None, document)
    for index, bad in enumerate(({}, {"exports": ["add64"]}, {"exports": ()},
                                 {"exports": None}, {"exports": False}, [], None)):
        refuses("reject_scalar_contract_" + str(index), contract._require_borrowed_only_profile,
                profile, manifest, None, bad)
    for index, bad in enumerate((b"", b"nominal", False, {}, 0)):
        refuses("reject_nominal_" + str(index), contract._require_borrowed_only_profile,
                profile, manifest, bad, document)

    rows = builder.candidates(inputs)
    old_abi, abi = rows[0][2:]
    old_native, native = rows[1][2:]
    old_recipe, recipe = rows[2][2:]
    for group, path, _original, candidate in rows:
        ast.parse(candidate)
        passed.append("parse_only_" + group + "/" + path)
    reference = node(old_abi, "_reference_normalize_exports")
    candidate = node(abi, "_reference_normalize_exports")
    start_old = next(i for i, n in enumerate(reference.body)
                     if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "functions" for t in n.targets))
    start_new = next(i for i, n in enumerate(candidate.body)
                     if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "functions" for t in n.targets))
    check("common_name_extent_loan_return_checks_unchanged",
          tree(reference.body[start_old:]) == tree(candidate.body[start_new:]))
    old_guard = next(n for n in reference.body if isinstance(n, ast.If)
                     and isinstance(n.test, ast.BoolOp) and isinstance(n.test.op, ast.Or)
                     and "structured_bytes" in ast.dump(n.test))
    new_guard = next(n for n in candidate.body if isinstance(n, ast.If)
                     and ast.unparse(n.test) == "borrowed_export_profile is None")
    check("legacy_nominal_and_explicit_exports_refusal_unchanged", tree(new_guard.body) == tree([old_guard]))
    check("original_common_tuple_bound_unchanged", tree(reference.body[3]) == tree(candidate.body[3]))
    check("emitted_wrapper_implementation_unchanged",
          tree(node(old_abi, "_reference_emit_wrapper")) == tree(node(abi, "_reference_emit_wrapper")))
    check("selected_emit_wrapper_unchanged", tree(node(old_abi, "emit_wrapper")) == tree(node(abi, "emit_wrapper")))
    check("legacy_selected_owner_invocation_unchanged",
          tree(node(old_abi, "normalize_exports").body[-2:]) == tree(node(abi, "normalize_exports").body[-2:]))
    selection_gate = next(n for n in node(abi, "normalize_exports").body
                          if isinstance(n, ast.If) and ast.unparse(n.test) == "borrowed_export_profile is not None")
    check("new_profile_refuses_selected_owner_before_reference",
          isinstance(selection_gate.body[0], ast.If)
          and ast.unparse(selection_gate.body[0].test) == "owner is not None"
          and "_reject" in ast.dump(selection_gate.body[0])
          and isinstance(selection_gate.body[1], ast.Return))
    check("executed_new_gate_matches_candidate_ast",
          tree(node(Path(contract.__file__).read_text(), "_require_borrowed_only_profile"))
          == tree(node(abi, "_require_borrowed_only_profile")))
    check("executed_source_derivation_matches_candidate_ast",
          tree(node(Path(contract.__file__).read_text(), "_close_scalar_exports_source"))
          == tree(node(recipe, "_close_scalar_exports_source")))
    for name, kind in (("HIAProgramMachine", ast.ClassDef), ("_Emitter", ast.ClassDef),
                       ("_inspect_object", ast.FunctionDef), ("_implementation_hash", ast.FunctionDef),
                       ("_run_logged", ast.FunctionDef)):
        check("immutable_or_closed_boundary_unchanged_" + name,
              tree(node(old_native, name, kind)) == tree(node(native, name, kind)))
    check("no_verified_program_replacement", "dataclass.replace" not in native and "dataclasses.replace" not in native)
    check("scalar_entrypoint_source_remains_verified_core", "_Emitter(checked.as_dict(), checked.scalar_entrypoints," in native)
    check("exact_object_and_shared_inspections_retained",
          "_inspect_object(obj, exports)" in native
          and "inspect_owned_shared_elf(data, image.exports) if kind == \"shared\" else _inspect_object(data, image.exports)" in native)
    check("image_profile_bound_by_independent_reemission",
          "image != emit_program_machine(" in native
          and "borrowed_export_profile=(image.profile if image.profile == BORROWED_ONLY_PROFILE else None)" in native)
    check("new_emit_whitelist_is_exact_single_manifest",
          "exports != tuple(name for name, _ in byte_exports)" in native)
    check("profile_propagated_through_build_and_emit", native.count("borrowed_export_profile=borrowed_export_profile") == 3)
    build = node(native, "build_program_machine")
    defaults = {arg.arg: default for arg, default in zip(build.args.kwonlyargs, build.args.kw_defaults)}
    check("build_guard_default_retains_legacy_false", ast.literal_eval(defaults["parent_death_guard"]) is False)
    compile_call = next(n for n in ast.walk(build) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Name) and n.func.id == "compile_program_machine")
    check("build_forwards_guard_without_substitution",
          any(k.arg == "parent_death_guard" and isinstance(k.value, ast.Name)
              and k.value.id == "parent_death_guard" for k in compile_call.keywords))
    build_call = next(n for n in ast.walk(node(recipe, "main")) if isinstance(n, ast.Call)
                      and isinstance(n.func, ast.Attribute) and n.func.attr == "build_program_machine")
    check("control_explicitly_requires_guard_true",
          any(k.arg == "parent_death_guard" and isinstance(k.value, ast.Constant)
              and k.value.value is True for k in build_call.keywords))
    check("recipe_preserves_call_caps", tree(node(old_recipe, "main").body[5]) == tree(node(recipe, "main").body[5]))
    check("recipe_retains_explicit_empty_scalar_assertion",
          'document.get("exports") == [] and program.scalar_entrypoints == frozenset()' in recipe)
    check("recipe_exact_foreign_whitelist_and_new_receipt",
          'receipt.get("exports") == ["f0"]' in recipe and
          'receipt.get("foreign_buffer_exports") == [["f0", 21073]]' in recipe and
          'receipt.get("profile") == BORROWED_ONLY_PROFILE' in recipe)
    check("receipt_retained_before_postbuild_assertion",
          recipe.index('C.save(output / "BUILD_RECEIPT.private.json", receipt)') < recipe.index('receipt.get("profile")'))
    check("entire_old_postcompile_verification_unchanged",
          old_recipe[old_recipe.index("    for name, count in wanted.items():"):] ==
          recipe[recipe.index("    for name, count in wanted.items():"):])
    widths = {"i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64", "isize", "usize", "bool", "unit"}
    headers = re.findall(r"^fn ([A-Za-z_][A-Za-z_0-9]*)\(([^)\n]*)\) -> \(([^)\n]*)\) effects\([^\n]*\) entry\([^\n]*\)$", source.decode(), re.M)
    check("static_header_count_27", len(headers) == 27)
    scalar = []
    for name, params, returns in headers:
        ptypes = [item.strip().split(":")[-1].strip() for item in params.split(",") if item.strip()]
        rtypes = [item.strip() for item in returns.split(",") if item.strip()]
        if all(t in widths for t in ptypes + rtypes):
            scalar.append(name)
    expected = ["add64", "mish_log32_shrjam_r46_v1", "mul64", "multiply_high", "pack64", "shrjam",
                "gp_div_normal", "gm_history_valid", "gm_sum_valid", "gm_term"]
    check("static_scalar_helpers_exact_10", sorted(scalar) == sorted(expected))
    return {"schema": "hepta.native78.profile-contract-checks.v1", "all_passed": True,
            "checks": passed, "count": len(passed), "static_scalar_helpers": sorted(scalar),
            "source_derivation": {"original_sha256": hashlib.sha256(source).hexdigest(),
                                  "derived_sha256": hashlib.sha256(derived).hexdigest(),
                                  "original_bytes": len(source), "derived_bytes": len(derived)},
            "executed": "new pure admission and source derivation helpers only",
            "original_or_candidate_compiler_imported": False,
            "actual_saved_scalar_set_available": False,
            "new_compile_or_native_qualification": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    options = parser.parse_args()
    result = checks(options.inputs)
    options.result.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"all_passed": result["all_passed"], "checks": result["count"],
                      "new_compile_or_native_qualification": False}, sort_keys=True))
