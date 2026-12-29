"""AUTHOR ONLY: bytes, AST/compile, fixed-count metadata and source packaging.

Never imports a candidate, executes a numerical helper, or reads new targets.
All outputs are create-only; a failed freeze is preserved, never overwritten.
"""
from pathlib import Path
import ast
import base64
import gzip
import hashlib
import io
import json
import sys
import warnings
import zipfile

ROOT = Path(__file__).resolve().parent
RUNTIME = "/home/qian-qi/work/ndu-absorbing-poisson-finite-horizon-29c21622-20261227-v1"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def write(name, raw):
    p = ROOT / name
    with p.open("xb") as f:
        f.write(raw)
    if p.read_bytes() != raw:
        raise IOError(name)
    return {"path": str(p), **pin(raw)}


def main():
    inherited = json.loads((ROOT/"metadata/INHERITED_SOURCE_PINS.json").read_bytes())
    for row in inherited["files"]:
        body = (ROOT/row["name"]).read_bytes()
        if body != Path(row["original_path"]).read_bytes() or pin(body) != {
                "bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("Inherited member changed: "+row["name"])
    raw_input = (ROOT/"inputs/B2_RESULT.original.json").read_bytes()
    if pin(raw_input) != {"bytes": 1311551,
            "sha256": "1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a"}:
        raise ValueError("Original development input identity")
    tree = ast.parse((ROOT/"source/fh_experiment.py").read_bytes())
    declaration = next(n for n in tree.body if isinstance(n, ast.Assign)
        and any(isinstance(x, ast.Name) and x.id == "CALL_UPPER" for x in n.targets))
    roles = ast.literal_eval(declaration.value)
    backend = ("risk", "original_qp", "sqrt", "exp")
    exact = {k: v for k, v in roles.items() if k not in backend}
    record_bound = 2*sum(roles.values())+8+660+20+8+2+48+1
    if sum(roles.values()) != 6048 or sum(exact.values()) != 168 or record_bound != 12843:
        raise ValueError("Predeclared static call/record arithmetic")
    write("metadata/FIXED_MATRIX.json", encoded({
        "schema": "ndu.modal4.absorbing-poisson.fixed-horizon-matrix.v1",
        "cases": [{"row": 0, "episode": "P18_08"}, {"row": 1, "episode": "P31_06"}],
        "old_phase": "shared", "input": pin(raw_input),
        "horizon": "1/4", "steps": 4, "step": "1/16",
        "new_optimal_box": ["-1/4", "1"], "new_common_policy_box": ["-13/16", "1"],
        "loss_mode": "dissipative", "rate_k_u_d": ["1"]*4, "rate_budget": "1",
        "coefficient_caps": {"rho": "1/8", "kappa": "1/16", "A": "1/4"},
        "new_local_oracles": 20, "distinct_points_each_row": [1, 3, 3, 3],
        "grid_nodes_positive_energy": 33, "grid_nodes_zero_energy": 1,
        "nominal_representation_bits": 24, "risk_and_time_outward_bits": 192,
        "QP_input_bits_unchanged": 256, "exact_formula_input_bits_unchanged": 4096,
        "payoff_stop_common_word_bits": 512, "normalized_law_word_bits": 128,
        "dyadic_coefficient_word_bits": 64,
        "ordinary_success_checks": 48, "named_upper_by_role": roles,
        "success_exact_by_role": exact, "total_named_upper": 6048,
        "success_journal_records_upper": record_bound, "expected_exception_count": 0,
        "internal_Python_Fraction_instruction_counts_not_claimed": True,
        "model_native_codec_target_H_Git_calls": 0,
        "new_clock_sampling": False, "automatic_refinement_retry_or_adoption": False,
        "actual_new_numerical_results": None}))
    names = sorted(p.relative_to(ROOT).as_posix() for folder in ("source", "reference", "inputs", "metadata")
                   for p in (ROOT/folder).rglob("*") if p.is_file())
    names += ["THEORY_ZH.md", "PROTOCOL_ZH.md", "API_MAP_ZH.md"]
    names = sorted(names)
    if len(names) > 48 or len(names) != len(set(names)):
        raise ValueError("Bounded source closure namespace")
    py, warning_rows = [], []
    for name in names:
        if name.endswith(".py"):
            with warnings.catch_warnings(record=True) as got:
                warnings.simplefilter("always")
                syntax = ast.parse((ROOT/name).read_bytes(), filename=name)
                compile(syntax, name, "exec", dont_inherit=True)
            warning_rows.extend({"name": name, "message": str(w.message),
                                 "category": w.category.__name__} for w in got)
            py.append(name)
    if warning_rows:
        raise ValueError(("Author AST warnings", warning_rows))
    members = [{"name": name, **pin((ROOT/name).read_bytes())} for name in names]
    manifest = encoded({"schema": "ndu.modal4.absorbing-poisson.source-manifest.v1",
        "members": members, "source_only": True, "old_inputs_immutable": True,
        "actual_numerical_execution_authorized_only_by_root": True})
    mp = write("SOURCE_MANIFEST.json", manifest)
    all_names = sorted(names+["SOURCE_MANIFEST.json"])
    packet = encoded({"schema": "ndu.modal4.absorbing-poisson.source-packet.v1",
        "source_manifest_sha256": mp["sha256"],
        "files": [{"name": name, **pin((ROOT/name).read_bytes()),
                   "base64": base64.b64encode((ROOT/name).read_bytes()).decode()} for name in all_names]})
    pp = write("SOURCE_PACKET.json", packet)
    compressed = gzip.compress(packet, compresslevel=6, mtime=0)
    gp = write("SOURCE_PACKET.json.gz", compressed)
    if len(packet) > 4 << 20 or sum(x["bytes"] for x in members)+len(manifest) > 3 << 20:
        raise ValueError("Fixed source preparer packet cap")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in all_names:
            info = zipfile.ZipInfo(name, date_time=(2026,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100600 << 16
            z.writestr(info, (ROOT/name).read_bytes())
    zipped = stream.getvalue()
    zp = write("SOURCE.original.zip", zipped)
    with zipfile.ZipFile(io.BytesIO(zipped)) as z:
        if z.namelist() != all_names:
            raise ValueError("Source ZIP complete namespace")
        for name in all_names:
            if z.read(name) != (ROOT/name).read_bytes():
                raise ValueError("Whole source ZIP bytes/CRC/EOF")
    return finish(names, py, members, inherited, roles, mp, pp, gp, zp, compressed, warning_rows)


def finish(names, py, members, inherited, roles, mp, pp, gp, zp, compressed, warning_rows):
    prep = (ROOT/"PREPARE_SOURCE.template.py").read_text()
    for a, b in (("__PACKET_SHA__", pp["sha256"]), ("__MANIFEST_SHA__", mp["sha256"]),
                 ("__EXPECTED_FILES__", str(len(names)+1)), ("__EXPECTED_AST__", str(len(py)))):
        prep = prep.replace(a, b)
    compile(ast.parse(prep), "metadata/PREPARE_SOURCE.py", "exec", dont_inherit=True)
    prep_pin = write("metadata/PREPARE_SOURCE.py", prep.encode())
    wire = base64.b64encode(compressed).decode()
    if len(wire.encode()) > 1 << 20:
        raise ValueError("Source-only normal stdin cap")
    request = {"host": "rog", "cwd": "/home/qian-qi", "executable": "/usr/bin/python3.14",
        "args": ["-I", "-B", "-u", "-c", prep], "stdin": wire,
        "timeout_seconds": 120, "cpu_quota_percent": 100,
        "memory_max_bytes": 512 << 20, "nice": 15,
        "idempotency_key": "ndu-absorbing-poisson-horizon-source-29c21622-20261227-v1"}
    rp = write("metadata/NORMAL_SOURCE_PREPARATION_REQUEST.json", encoded(request))
    actual = {"host": "rog", "cwd": RUNTIME, "executable": "/usr/bin/python3.14",
        "args": ["-I", "-B", "-u", RUNTIME+"/source_package/source/run_once.py",
                 "--output", RUNTIME+"/first_finite_horizon_v1", "--expected-manifest-sha", mp["sha256"]],
        "timeout_seconds": 600, "cpu_quota_percent": 100,
        "memory_max_bytes": 512 << 20, "nice": 15,
        "idempotency_key": "ndu-absorbing-poisson-horizon-first-29c21622-20261227-v1"}
    ap = write("metadata/NORMAL_ACTUAL_REQUEST.template.json", encoded(actual))
    stat = write("STATIC_REPORT.json", encoded({"passed_AST_and_identity_only": True,
        "python": sys.version, "source_manifest": mp, "AST_compile_only_members": py,
        "AST_count": len(py), "installer_AST_count": 1, "warnings": warning_rows,
        "source_count_including_manifest": len(names)+1,
        "source_payload_bytes": sum(r["bytes"] for r in members),
        "inherited_exact_member_count": len(inherited["files"]),
        "inherited_members": inherited["files"], "all_source_zip_members_full_bytes_CRC_EOF": True,
        "static_role_count": len(roles), "static_named_upper": sum(roles.values()),
        "static_success_records_upper": 12843, "ordinary_success_checks": 48,
        "candidate_imports": 0, "candidate_or_math_function_calls": 0,
        "H_Git_native_model_target_or_Rust_calls": 0, "actual_numeric_result": None}))
    h = {"schema": "ndu.modal4.absorbing-poisson.finite-horizon.handoff.v1",
        "status": "FROZEN_SOURCE_ONLY_PENDING_ROOT", "root": str(ROOT),
        "source_manifest": mp, "source_packet": pp, "gzip": gp, "source_ZIP": zp,
        "source_count_including_manifest": len(names)+1, "AST_only": len(py),
        "static_report": stat, "preparer": prep_pin, "source_only_request": rp,
        "actual_request_template": ap, "runtime_root": RUNTIME,
        "cases": 2, "horizon": "1/4", "fixed_steps": 4, "step": "1/16",
        "new_local_global_solves": 20, "named_upper": 6048, "ordinary_success_checks": 48,
        "fixed_optimal_box": ["-1/4", "1"], "fixed_all_policy_box": ["-13/16", "1"],
        "J_rounding_Euler_rounding_and_loss_rounding_bits": 192,
        "original_representation_risk_QP_bits": [24, 192, 256],
        "fixed_cpu_soft_hard": [440, 470], "fixed_math_final_absolute_normal_wall": [480, 60, 540, 600],
        "AS_MiB": 512, "raw_journal_ZIP_plus_receipt_export_MiB": [96, 72, 98, 200],
        "minimum_free_disk_MiB": 384, "actual_success_under_resource_caps_not_promised": True,
        "local_parent_manifest_sha256": "c95a7fda58a93b1e8803b8362e1110ae8283f5b63708849d643bc8fcfd69ece4",
        "theory_parent_manifest_sha256": "c880f01ed69a4abaa48320ffb53bab336436e2de59f57ea058d9bc60e6d4fc18",
        "same_old_B2_rows": ["P18_08", "P31_06"],
        "new_original_generator_native_codec_target_or_clock_sampling": 0,
        "author_new_numeric_runs": 0, "root_sole_actual_execution": True,
        "original_tight_contract_and_preintersection_intervals_retained": True,
        "real_held_policy_witness_shared_with_its_gap_for_every_cell": True,
        "calendar_policy_reverses_remaining_time_cells": True,
        "immediate_Stop_not_in_ODE_control_set": True,
        "new_model_not_original_discrete_or_Brownian_NDU": True,
        "old_profiles_inputs_or_results_modified": False,
        "full_original_old_journal_and_payload_reaudit_not_claimed": True,
        "success_gate": "complete numerical body + all typed returns + source-after + full ZIP + receipt + normal",
        "next": ["root and source peer review", "root publication", "optional unique source-only materialization",
                 "root-only unique finite-horizon numerical run", "independent saved-return readback"]}
    hp = write("HANDOFF.json", encoded(h))
    files = [{"name": p.relative_to(ROOT).as_posix(), **pin(p.read_bytes())}
             for p in sorted(ROOT.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    write("DELIVERY_INDEX.json", encoded({"files": files, "source_only": True,
        "entry_source_not_imported": True, "actual_scientific_execution": False}))
    print(json.dumps({"handoff": hp, "manifest": mp, "packet": pp, "gzip": gp,
        "source_count": len(names)+1, "AST": len(py), "source_prep_request": rp,
        "new_math_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
