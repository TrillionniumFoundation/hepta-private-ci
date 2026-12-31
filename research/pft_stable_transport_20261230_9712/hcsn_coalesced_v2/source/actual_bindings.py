"""Fixed clean_d2 metadata and deferred centered-only graph loading."""
from fractions import Fraction as F
from pathlib import Path
import importlib
import re
import time
import types

from hcsn_io import need, identity, parse_json
from exact_endpoint_codec import decimal_fraction
from observed_point import OBSERVATIONS

TARGET_PATH = "TARGETS_ORIGINAL.json"
RESULT_PATH = "fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/RESULTS.json"
CENTERED_PATH = "fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/centered.py"
DESIGN_PATH = "fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json"
MODEL_PATH = "fixture_root/tools/hcsn/feature_identifiability_20261230_r2/model.py"
AD_PATH = "fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/interval_ad.py"

PINS = {
 TARGET_PATH: {"bytes":3439,"sha256":"eea5e5c13e87d747af4d698e2242011da357cd2526b4afdca002fbd4bf34e405"},
 RESULT_PATH: {"bytes":152699,"sha256":"7c0f8c1bd612019106fc2ad21723ec2781afa869e7f922d6dd74e9a789f5f75d"},
 CENTERED_PATH: {"bytes":12226,"sha256":"2b72560e5639040a0dcdc9ba9a47a60f14a3674db6fc3a213f695f6399ddd232"},
 MODEL_PATH: {"bytes":9106,"sha256":"8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0"},
 DESIGN_PATH: {"bytes":6214,"sha256":"1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7"},
 AD_PATH: {"bytes":7964,"sha256":"2af4792223a24714dd19fa3ec0b625cffd7b0f82e4d40d7e9f7c8b39dbaf5009"},
 "proof_snapshots/RAW_Q_AUDIT_V1.json":{"bytes":2405,"sha256":"45f203676f1bc15d80d73f7bd4490bd45d0ea966f0888ad4886c741e9454bd1d"},
 "proof_snapshots/BRIDGE_THEORY_V1_ZH.md":{"bytes":10082,"sha256":"0add85ee05bf742e608dd671e1e453a0772381beefb7afe934d818d6328a8967"},
 "proof_snapshots/FORMATTER_STATIC_SOURCE_EXCERPTS_V1.json":{"bytes":7400,"sha256":"73ca319e61d8a54d5991c0754a36ad9f70a1f3eb951b94d0cbf36b073712bebe"},
 "proof_snapshots/NEXT_EXPERIMENT_PROTOCOL_DRAFT_V1_ZH.md":{"bytes":9142,"sha256":"d25f6c446ea7b8df72d04ef7f881b4db0b9fc2805eccefff99c963c78ba9c0e9"}
}
TARGET = [
 "0.408938564708678416945013017217521546595066687",
 "0.17346945944785179116619160925970589397886441",
 "0.353312459495435145705085630969144177292133776",
 "0.587721363246548184370389096204433511223219384",
 "0.393501473394829749613909125136236359485769113",
 "0.128677029269619820729543350965928245654081319",
 "0.0670923666787028664084822249599717348849881457"]
CENTER = [".08", ".02", ".23", ".6", ".27", ".01", "61.68"]
SCALES = [".01", ".01", ".1", ".1", ".1", ".01", "10"]


def fraction_pair(value):
    need(type(value) is list and len(value) == 2 and
         all(type(x) is str and len(x) <= 2500 for x in value), "rational pair")
    result = F(int(value[0]), int(value[1]))
    need([str(result.numerator), str(result.denominator)] == value, "canonical rational pair")
    return result


def metadata_contract(raw, progress):
    """All inputs are already byte-bound; this performs no graph import/evaluation."""
    for name, pin in PINS.items():
        need(name in raw and identity(raw[name]) == pin, "fixed dependency/proof identity: " + name)
    manifest = parse_json(raw["FIXED_DEPENDENCIES_V1.json"])
    need(manifest["schema"] == "hepta.hcsn.async.fixed-dependencies.v1" and
         manifest["repository"] == "TrillionniumFoundation/hepta-private-ci" and
         manifest["ref"] == "020b83f3208b06d1413e1da5642c6003ea6dd35f", "original dependency manifest")
    entries = {row["path"]: {key: row[key] for key in ("bytes", "sha256")} for row in manifest["files"]}
    need(len(manifest["files"]) == len(entries) == 6 and
         entries == {key: PINS[key] for key in
          (TARGET_PATH, RESULT_PATH, CENTERED_PATH, MODEL_PATH, DESIGN_PATH, AD_PATH)},
         "six exact original dependencies")
    inputs = parse_json(raw[TARGET_PATH])
    need(type(inputs) is dict and set(inputs) == {"schema", "targets"} and
         type(inputs["targets"]) is list, "original target-file shape")
    selected = [row for row in inputs["targets"] if row.get("name") == "clean_d2"]
    need(len(selected) == 1 and set(selected[0]) == {"name", "target"} and
         selected[0]["target"] == TARGET, "only exact original clean_d2 selected")
    design = parse_json(raw[DESIGN_PATH])
    need(design["schema"] == "hepta.hcsn.finite-window-inverse.design.v1" and
         design["center"] == CENTER and design["coordinate_scales"] == SCALES and
         design["fixed_maturity"] == "1" and design["fixed_coupon"] == "6.39",
         "original chart, scales, maturity and coupon")
    need(tuple((x["asset"], x["channel"]) for x in design["observations"]) == OBSERVATIONS,
         "ordered seven observations")
    coefficients = design["preconditioner"]
    need(type(coefficients) is list and len(coefficients) == 7 and
         all(type(row) is list and len(row) == 7 for row in coefficients), "7 by 7 preconditioner")
    codec = progress.setdefault("metadata_codec", {})
    matrix = tuple(tuple(decimal_fraction(x, codec) for x in row) for row in coefficients)
    target = tuple(decimal_fraction(x, codec) for x in selected[0]["target"])
    need(all(value != 0 for row in matrix for value in row), "all 49 nonzero terms retained")
    prior = parse_json(raw[RESULT_PATH])
    need(prior["schema"] == "hepta.hcsn.centered-finite-inverse.v1" and prior["accepted"] is True and
         prior["fixed_design_sha256"] == PINS[DESIGN_PATH]["sha256"] and
         prior["selected_radius_z"] == "1e-5" and
         all(x is True for x in prior["selected_centered_checks"].values()) and
         all(x is True for x in prior["checks"].values()), "original accepted whole-box result")
    for name in (CENTERED_PATH, MODEL_PATH, DESIGN_PATH, AD_PATH):
        source_name = name.removeprefix("fixture_root/")
        need(prior["source_sha256"][source_name] == PINS[name]["sha256"], "old source chain")
    chosen = [x for x in prior["radius_attempts"] if x["radius_z"] == "1e-5"]
    need(len(chosen) == 1 and chosen[0]["accepted"] is True and
         all(x is True for x in chosen[0]["checks"].values()), "selected radius record")
    guard = parse_json(raw["proof_snapshots/RAW_Q_AUDIT_V1.json"])
    display = chosen[0]["q_upper"]
    need(display == guard["raw_q_display"] and prior["environment"]["mpmath"] == "1.3.0",
         "old displayed bound and library-version assumption")
    match = re.fullmatch(r"\[([0-9.eE+-]+), ([0-9.eE+-]+)\]", display)
    need(match is not None, "two finite displayed endpoints")
    low, high = (decimal_fraction(x, codec) for x in match.groups())
    need(low == high and fraction_pair(guard["display_guard"]) == F(1, 10**70),
         "explicit displayed-singleton widening")
    upper = high + F(1, 10**70)
    need(upper == fraction_pair(guard["guarded_q_upper"]) and upper < F(3, 10) and
         F(3, 10)-upper == fraction_pair(guard["strict_slack_to_new_q"]),
         "exact guarded q below three tenths")
    progress["metadata_binding"] = {"selected_target": "clean_d2", "selected_rows": 1,
        "A_exact_nonzeros": 49, "original_full_target_file": PINS[TARGET_PATH],
        "q": ["3", "10"], "guarded_q_upper": guard["guarded_q_upper"],
        "q_assumption": guard["guard_assumption"], "graph_imports": 0}
    context = {"fixed_repository_ref": manifest["ref"], "fixed_files": PINS,
        "center": CENTER, "coordinate_scales": SCALES, "fixed_maturity": "1", "fixed_coupon": "6.39",
        "observation_order": [list(x) for x in OBSERVATIONS], "target_name": "clean_d2",
        "target_exact_decimals": TARGET, "A_exact_decimals": coefficients,
        "mpmath_required": "1.3.0", "iv_dps": 80, "endpoint_codec": "exact _mpi_ binary tuples",
        "input_codec": "exact finite decimal of the dyadic grid point",
        "q_inference_assumption": guard["guard_assumption"]}
    return matrix, target, context


def load_centered(base, raw_source, progress):
    counts = progress.setdefault("import_counts", {"numeric_library_attempted": 0,
        "numeric_library_completed": 0, "centered_module_attempted": 0, "centered_module_completed": 0})
    costs = progress.setdefault("import_cost", {})
    start, cpu = time.perf_counter(), time.process_time()
    try:
        need(identity(raw_source) == PINS[CENTERED_PATH], "centered source identity")
        counts["numeric_library_attempted"] += 1
        mp = importlib.import_module("mpmath")
        counts["numeric_library_completed"] += 1
        need(mp.__version__ == "1.3.0", "fixed mpmath version; no automatic installation or retry")
        mp.iv.dps = 80
        progress["numeric_library"] = {"version": mp.__version__, "iv_dps": mp.iv.dps,
            "iv_prec": mp.iv.prec, "backend": str(mp.libmp.BACKEND),
            "formal_library_verification": False}
        path = base / CENTERED_PATH
        module = types.ModuleType("hcsn_async_frozen_centered")
        module.__file__ = str(path)
        counts["centered_module_attempted"] += 1
        exec(compile(raw_source, str(path), "exec"), module.__dict__)
        counts["centered_module_completed"] += 1
        need(Path(module.M.__file__).resolve() == (base / AD_PATH).resolve() and
             Path(module.REF.__file__).resolve() == (base / MODEL_PATH).resolve(),
             "only the fixed centered graph dependencies were loaded")
        return module
    except BaseException as error:
        costs.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        costs.update(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu)

