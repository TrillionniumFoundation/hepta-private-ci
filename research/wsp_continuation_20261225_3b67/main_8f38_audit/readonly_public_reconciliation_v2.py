"""Read public retained records only. Never import or execute reviewed source."""
from pathlib import Path
from fractions import Fraction as F
import ast
import collections
import csv
import hashlib
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
BASE = SOURCE / "research/wsp_continuation_20261225_3b67"
sys.set_int_max_str_digits(20000)
REPORT = {"new_model_calls": 0, "new_bootstrap_runs": 0, "new_LP_or_DP_calls": 0,
          "private_input_reads": 0, "reviewed_source_imports": 0, "checks": {}}


def read(name):
    return json.loads((BASE / name).read_bytes())


def identity(path):
    b = path.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def fraction(value):
    if "numerator_hex" in value:
        n = int(value["numerator_hex"], 16)
        return F(-n if value["negative"] else n, int(value["denominator_hex"], 16))
    return F(int(value["numerator"]), int(value["denominator"]))


def encoded_fraction(value):
    n, d = abs(value.numerator), value.denominator
    nb = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    db = d.to_bytes(max(1, (d.bit_length() + 7) // 8), "big")
    return struct.pack(">BII", int(value < 0), len(nb), len(db)) + nb + db


def verify_q64(value, record):
    t = value * (1 << 64)
    assert record["Q64"] == [t.numerator // t.denominator,
                             -((-t.numerator) // t.denominator)]
    assert record["sha256"] == hashlib.sha256(encoded_fraction(value)).hexdigest()


def original_identities():
    manifest = json.loads((HERE / "BLOB_MANIFEST.json").read_bytes())
    assert len(manifest["paths"]) == 73
    syntax = []
    for row in manifest["paths"]:
        p = SOURCE / row["path"]
        b = p.read_bytes()
        assert identity(p) == {k: row[k] for k in ("bytes", "sha256")}
        assert hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == row["git_blob_sha"]
        assert row["mode"] == "100644"
        if p.suffix == ".py":
            ast.parse(b, filename=row["path"])
            compile(b, row["path"], "exec")
            syntax.append(row["path"])
        elif p.suffix == ".json":
            json.loads(b)
    assert {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob("*") if p.is_file()} == {r["path"] for r in manifest["paths"]}
    REPORT["checks"]["all_73_original_blobs"] = {
        "bytes": sum(r["bytes"] for r in manifest["paths"]),
        "status_counts": dict(collections.Counter(r["status"] for r in manifest["paths"])),
        "python_syntax_without_import": len(syntax), "all_hashes_modes_and_paths_match": True}


def source_links():
    checked = []
    def pin(relative, wanted):
        assert identity(BASE / relative) == wanted
        checked.append(relative)
    a = read("act64_unbounded_response/PROTOCOL.public.json")["scientific_protocol"]
    b = read("act_full256_anchor/PROTOCOL.public.json")
    for directory, protocol in [("act64_unbounded_response", a), ("act_full256_anchor", b)]:
        for name, wanted in protocol["source_files"].items():
            pin(directory + "/" + name, wanted)
    c = read("two_law_eta1_lp/FREEZE.json")
    for name, wanted in c["files"].items():
        pin("two_law_eta1_lp/" + name, wanted)
    d = read("diagnosis_record_replay/FREEZE.json")
    for key, name in [("source", "SOURCE.py"), ("protocol", "PROTOCOL.json"),
                      ("manifest", "UPSTREAM_MANIFEST.v2.json"),
                      ("independent_static_review", "INDEPENDENT_STATIC_REVIEW.json")]:
        pin("diagnosis_record_replay/" + name, d[key])
    m = read("diagnosis_record_replay/UPSTREAM_MANIFEST.v2.json")
    assert len(m["files"]) == m["count"] == 82
    assert sum(x["bytes"] for x in m["files"]) == m["bytes"] == 13082061
    lic = next(x for x in m["files"] if x["path"] == "LICENSE")
    pin("diagnosis_record_replay/UPSTREAM_LICENSE.txt", {k: lic[k] for k in ("bytes", "sha256")})
    REPORT["checks"]["source_pins"] = {"links": len(checked), "upstream_manifest_entries": 82,
        "upstream_checkpoint_paths": sum(x["path"].endswith(".pt") for x in m["files"]),
        "upstream_raw_82_files_independently_downloaded": False, "license_matches_retained_manifest": True}


def eta_mapping():
    m = read("all_eta_readonly_screen/PUBLIC_MAPPING.json")
    baseline = fraction(m["primary_baseline_J"])
    risk = fraction(m["primary_risk_cap"])
    other = fraction(m["secondary_risk_cap"])
    for value, rec in [(baseline, m["primary_baseline_J"]), (risk, m["primary_risk_cap"]), (other, m["secondary_risk_cap"])]:
        verify_q64(value, rec)
    assert len(m["rows"]) == 276
    classes = collections.Counter()
    origins = collections.Counter()
    retained, unresolved_excluded, etas = [], 0, []
    for index, row in enumerate(m["rows"]):
        assert row["ordinal"] == index
        eta = F(row["eta"]); etas.append(eta)
        diff = F(row["original_upper"]["Q64"][1], 1 << 64) - baseline
        rec = row["upper_ceiling_minus_primary_baseline"]
        verify_q64(diff, rec)
        expr = rec["exact_expression"]
        assert expr["subtract_baseline_sha256"] == m["primary_baseline_J"]["sha256"]
        assert expr["upper_numerator"] == row["original_upper"]["Q64"][1]
        assert expr["upper_denominator_power_of_two"] == 64
        classification = ("excluded_eta_above_risk_cap" if eta > risk else
                          "excluded_no_strict_primary_gain" if diff <= 0 else "retained_primary_eta")
        assert classification == row["classification"]
        assert row["original_numerical_status_used_as_proof"] is False
        classes[classification] += 1; origins[row["upper_origin"]] += 1
        if classification == "retained_primary_eta": retained.append(index)
        if classification == "excluded_no_strict_primary_gain" and row["original_numerical_status"] != 0:
            unresolved_excluded += 1
        if row["upper_origin"] == "retained_unconstrained_Bellman_Q48_upper":
            assert row["original_upper"] == row["upstream_inherited_upper"]
            assert F(row["upstream_family_score"]["Q48"][1], 1 << 48) == F(row["original_upper"]["Q64"][1], 1 << 64)
    assert etas == sorted(set(etas))
    assert retained == m["retained_primary_ordinals"] == [184] and etas[184] == 1
    assert classes == m["classifications"] and origins == m["upper_origins"]
    assert [(x["ordinal"], F(x["eta"])) for x in m["secondary_eta_grid_after_exact_risk_bound"]] == [(i, x) for i, x in enumerate(etas) if x <= other]
    REPORT["checks"]["public_eta_mapping"] = {"rows": 276, "classifications": dict(classes),
        "upper_origins": dict(origins), "numerically_unresolved_excluded_using_retained_upper": unresolved_excluded,
        "primary_retained": retained, "secondary_remaining": 192,
        "underlying_private_dual_certificates_reverified": False}


def public_geometry_and_dual():
    a = read("act64_unbounded_response/PUBLIC_RESULT.json")
    b = read("act64_unbounded_response/ROOT_ORIGINAL_COORDINATE_PUBLIC_RESULT.json")
    assert a["counts"]["LP_dispatches"] == a["counts"]["LP_returns"] == 3
    for item in b["audits"]:
        original = a["systems"][item["system"]]
        assert fraction(item["rhs_exact"]) == fraction(original["exact_positive_rhs"]) > 0
        assert item["source_indices"] == original["source_row_indices"]
        assert item["dual_nonnegative_sum_one"] and item["weighted_null_vector_exact_zero_in_64_coordinates"]
        assert fraction(item["necessary_PRICE_gap_Linf"]) > 0
        assert fraction(item["necessary_PRICE_gap_L2_squared"]) > 0
    full = read("act_full256_anchor/PUBLIC_RESULT.json")
    audit = read("act_full256_anchor/ROOT_AUDIT_RESULT.json")
    assert full["ranks"]["full_K"] == 72 and full["ranks"]["protected_ACT_response"] == 40
    for row, saved in zip(full["anchors"], audit["anchors"]):
        assert row["name"] == saved["name"]
        assert not row["inconsistent_rows"] and saved["all72_residuals_zero"]
        for key in ("raw_correct", "ideal_v2_inner_correct"):
            assert row["goal_checks"][key] == saved[key]
        for budget in row["budgets"]:
            assert fraction(budget["ideal_relative_distance"]["lower"]) > F(1, 200)
            assert budget["within_old_ideal_layer_ball"] is False
    two = read("two_law_eta1_lp/PUBLIC_RESULT.json")
    dual = read("two_law_eta1_lp/ROOT_INDEPENDENT_PUBLIC_AUDIT.json")
    assert two["dual"]["bound"]["Q64"] == [305462, 305463]
    assert two["final"]["joint_fixed_hinge_gain"]["Q64"] == [0, 0]
    assert two["final"]["joint_actual_CVaR_gain"]["Q64"] == [0, 0]
    assert two["final"]["all_396_rows_deterministic_SUBMIT0"] is True
    assert dual["passed"] and dual["matrix_columns_checked"] == 1469 and dual["baseline_rows_checked"] == 880
    REPORT["checks"]["public_geometry_and_dual_consistency"] = {
        "act64_public_certificate_summaries": 3, "full256_anchors": 3,
        "all6_anchor_budgets_fail_as_recorded": True,
        "private_Gram_or_dual_witness_reexecution": False, "fixed_eta_upper_Q64": [305462, 305463],
        "actual_common_gain": 0, "LP_iterations_recorded_total": sum(x["iterations"] for x in two["solver_runs"])}


def diagnosis_counts():
    prefix = "diagnosis_record_replay/results_q1/"
    result = read(prefix + "RESULT.json"); data = read(prefix + "EXACT_PREDICTION_POINTS.json")
    assert result["prediction_point_analysis_file"] == identity(BASE / prefix / "EXACT_PREDICTION_POINTS.json")
    calls = result["operation_counts"]
    assert calls["original_entry_points_run"] == 2
    for stem in ("original_reproduce", "original_bootstrap"):
        receipt = read(prefix + stem + ".receipt.json")
        assert receipt == result[stem] and receipt["returncode"] == 0 and receipt["timed_out"] is False
        for ext in ("stdout", "stderr"):
            assert receipt[ext] == identity(BASE / prefix / (stem + "." + ext))
    computed = {}
    per_method = collections.defaultdict(list)
    for cid, case in data["cases"].items():
        sizes = data["datasets"][case["dataset"]]["class_counts"]
        assert len(sizes) == 10 and sum(sizes) == 10000
        src = case["methods"][0]["recall_counts"]
        for row in case["methods"]:
            values = [F(n, size) for n, size in zip(row["recall_counts"], sizes)]
            delta = [100 * F(n - baseline, size) for n, baseline, size in zip(row["recall_counts"], src, sizes)]
            assert fraction(row["balanced_accuracy"]) == sum(values) / 10
            assert [fraction(x) for x in row["recall_deltas_pp"]] == delta
            assert fraction(row["gain_pp"]) == sum(delta) / 10
            assert fraction(row["worst_class_loss_pp_unclipped"]) == -min(delta)
            assert fraction(row["target_recall_gain_pp"]) == delta[case["target"]]
            assert row["heldout_success_recomputed"] == (row["accepted_record"] and sum(delta) > 0 and -min(delta) <= 2)
            computed[cid, row["method"]] = values
            per_method[row["method"]].append(row)
    with (BASE / prefix / "paired_bootstrap.csv").open(newline="") as stream:
        csv_rows = list(csv.DictReader(stream))
    lookup = {(r["group"], r["method"], r["reference"], r["metric"]): r for r in csv_rows}
    assert len(lookup) == len(csv_rows) == len(data["exact_stats"]) == 721
    for row in data["exact_stats"]:
        group = row["group"]
        if group in data["cases"]: ids = [group]
        elif group == "all nine": ids = list(data["cases"])
        elif group.endswith(" pooled"):
            ids = data["datasets"][group[:-7]]["case_ids"]
        else:
            ds, target = group.rsplit(" target ", 1)
            ids = [c for c, v in data["cases"].items() if v["dataset"] == ds and v["target"] == int(target)]
        assert len(ids) == row["n_checkpoints"]
        deltas = [[100 * (a - b) for a, b in zip(computed[c, row["method"]], computed[c, row["reference"]])] for c in ids]
        metric = row["metric"]
        if metric == "balanced_accuracy_difference_pp": value = sum(sum(v) / 10 for v in deltas) / len(ids)
        elif metric == "mean_worst_class_loss_pp": value = sum(-min(v) for v in deltas) / len(ids)
        else: value = sum(v[int(metric.split("_")[1])] for v in deltas) / len(ids)
        assert value == fraction(row["value"])
        key = tuple(row[k] for k in ("group", "method", "reference", "metric"))
        assert abs(value - F(lookup[key]["estimate"])) <= F(1, 10**9)
    for pair in result["transfer"]["validation_paired_comparisons"]:
        values = [fraction(v["difference_pp"]) for v in pair["paired_rows"]]
        assert len(values) == pair["n_sources"] == 15
        assert sum(values) / 15 == fraction(pair["mean_paired_gain_difference_pp"])
        assert sum(x > F(1, 10**6) for x in values) == pair["wins_above_1e_minus_6_pp"]
        assert sum(x < -F(1, 10**6) for x in values) == pair["losses_below_minus_1e_minus_6_pp"]
        assert sum(abs(x) <= F(1, 10**6) for x in values) == pair["ties_within_1e_minus_6_pp"]
    for name, field in [("paired_bootstrap.csv", "bootstrap_csv_comparison"), ("paired_seed_statistics.csv", "seed_csv_comparison")]:
        assert identity(BASE / prefix / name) == result[field]["actual"] == result[field]["expected"]
    REPORT["checks"]["diagnosis_public_counts_only"] = {
        "case_method_class_counts": 45 * 10, "exact_statistics_recomputed_from_saved_counts": 721,
        "paired_transfer_rows_reconciled": 90, "raw_boolean_matrices_read": 0,
        "bootstrap_repeated": 0, "method_summary": {k: {
            "mean_gain_pp": float(sum(fraction(x["gain_pp"]) for x in rows) / 9),
            "accepted": sum(x["accepted_record"] for x in rows),
            "heldout": sum(x["heldout_success_recomputed"] for x in rows)} for k, rows in per_method.items()}}


try:
    original_identities()
    source_links()
    eta_mapping()
    public_geometry_and_dual()
    diagnosis_counts()
    REPORT["passed"] = True
except BaseException as exc:
    REPORT["passed"] = False
    REPORT["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    raise
finally:
    with (HERE / "READONLY_PUBLIC_RECONCILIATION_V2.json").open("x") as out:
        out.write(json.dumps(REPORT, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
