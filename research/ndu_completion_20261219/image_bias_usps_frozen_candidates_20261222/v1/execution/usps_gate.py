"""Pre-import source, runtime and candidate-byte gate; metadata collection remains stdlib only."""
import json
from pathlib import Path
import sys
from bootstrap import frozen, need
from legacy_gate import runtime_check
from usps_upstream import upstream
import runtime_extra

SCIENCE = ("forward_ledger", "row_ops", "directed_path", "exact_law", "pinned_inputs", "row_metrics",
           "row_evidence", "bias_fit", "bias_edit", "endpoint_law", "endpoint_row", "endpoint_metrics",
           "usps_admission", "usps_inputs", "usps_summary", "usps_work", "usps_phases", "usps_io", "usps_driver")
REFERENCES = ("model", "positive_midpoint", "interval_math")


def literal_plan(root):
    plan = json.loads((root / "PLAN.json").read_bytes())
    need(plan["schema"] == "hepta.usps.evaluation-plan.v1", "new_evaluation_contract")
    p, limits = plan["planned"], plan["limits"]
    need(p["seeds"] == [7103, 8207, 9301] and p["rows_per_seed"] == 2007 and p["roles"] == ["baseline", "candidate"]
         and p["paired_rows"] == 6021 and p["volumes"] == 189 and p["volume_rows"] == 32
         and p["final_volume_rows"] == 23 and p["npz_opens"] == 12 and p["role_copies"] == 24087
         and p["fit_calls"] == p["optimizer_steps"] == p["explicit_sampler_draws"] == 0
         and p["candidate_count_per_seed"] == p["source_data_decode_calls"] == 1
         and p["science_files"] == 395 and p["outer_and_science_files"] == 401
         and p["gzip_streams"] == 192 and p["paired_trace_records"] == p["ce_records"] == 6021
         and p["total_jsonl_records"] == 12042, "fixed_complete_domain_before_import")
    keys = ("child_seconds", "owner_seconds", "final_seconds", "supervisor_seconds", "output_limit_bytes",
            "start_free_bytes", "keep_free_bytes", "cpu_percent", "memory_limit_bytes")
    need(set(limits) == set(keys) and all(type(limits[k]) is int and limits[k] > 0 for k in keys),
         "actual_frozen_budget_required")
    need(limits["child_seconds"] < limits["owner_seconds"] < limits["final_seconds"] < limits["supervisor_seconds"]
         and limits["cpu_percent"] == 200 and limits["memory_limit_bytes"] == 1 << 31
         and (1 << 26) <= limits["output_limit_bytes"] <= (1 << 32) and limits["keep_free_bytes"] >= 1 << 26
         and limits["start_free_bytes"] >= limits["output_limit_bytes"] + limits["keep_free_bytes"],
         "new_budget_not_inherited_from_512")
    return plan


def check_modules(root, complete):
    observed = {}
    for names, directory in ((SCIENCE, root / "source"), (REFERENCES, root / "source/references")):
        for name in names:
            if not complete and name not in sys.modules:
                continue
            need(name in sys.modules and Path(sys.modules[name].__file__).resolve(strict=True)
                 == directory / (name + ".py"), "scientific_module_location:" + name)
            observed[name] = str(directory / (name + ".py"))
    return observed


def snapshot(root, freeze_sha, publication, receipt, receipt_sha, cache, science_loaded=False):
    f, source = frozen(root, freeze_sha, publication, receipt, receipt_sha)
    need(f["plan"] == literal_plan(root) and f["limits"] == f["plan"]["limits"], "frozen_usps_contract")
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir())
         and sys.pycache_prefix == str(cache), "unused_fresh_bytecode_cache")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_bytes()))
    extra = runtime_extra.check(json.loads((root / "execution/RUNTIME_EXTRA.json").read_bytes()), root, science_loaded)
    bindings = json.loads((root / "INPUT_BINDINGS.json").read_bytes())
    prior = upstream(root, bindings)
    return dict(source=source, runtime=runtime, extra=extra, previous=prior), bindings, f
