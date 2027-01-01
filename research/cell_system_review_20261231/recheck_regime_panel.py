#!/usr/bin/env python3
"""Independent saved-record audit. Standard library only; never imports actors."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import time
import zipfile

ARCHIVE_SHA = "d3fae97045993bf4b274ae2d5de81f954fd51cc78360ac10668b1f41d8c340c2"
PROTOCOL_SHA = "c1fbf7dbf8530662aac9c026da5eda2682c0b582459d7a5d072af32e61385c3e"
INPUT_SHA = "da8aa4b6c864b5260bcc7d288b78c890cc5504779913729e4fefbdf5aac10617"
SOURCE_REF = "9e729709548e47714dac2fb6bd0cd24b0893f2f8"
ACTORS = frozenset(("base", "regime", "hcsn_fast", "hcsn_slow", "hcsn_mix",
    "hcsn_equal", "ewma_fast", "ewma_slow", "ewma_mix", "ewma_equal",
    "unknown_bayes", "last", "majority", "uniform"))
INPUT_FIELDS = ("family", "label", "mirror", "observations", "pair", "seed")
MEMBERS = frozenset(("PROTOCOL.json", "RECORDS.jsonl.gz", "RECOVERY_RECEIPT.json",
    "RESULT.json", "controller.py", "BUNDLE_MANIFEST.json"))
ROW_FIELDS = frozenset(INPUT_FIELDS + ("input_sha256", "scores",
    "prequential_log_loss", "historical_core_calls",
    "numeric_forecast_calls", "numeric_forward_calls"))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def canonical_line(row):
    return (json.dumps(row, sort_keys=True, allow_nan=False) + "\n").encode()

def audit(archive, source_readback):
    started = time.perf_counter()
    counters = Counter()
    def need(ok, group, detail=""):
        counters[group] += 1
        if not ok:
            raise AssertionError(group + (": " + detail if detail else ""))
    def close(actual, expected, group, tolerance=2e-14):
        need(math.isfinite(float(expected)) and abs(float(actual)-float(expected)) <= tolerance,
             group, repr((actual, expected)))
    raw = archive.read_bytes()
    need(len(raw) == 670011 and sha(raw) == ARCHIVE_SHA, "archive_identity")
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        need(len(infos) == len(MEMBERS) and {x.filename for x in infos} == MEMBERS,
             "unique_complete_member_set")
        need(z.testzip() is None, "archive_crc")
        data = {x.filename: z.read(x) for x in infos}
    manifest = json.loads(data["BUNDLE_MANIFEST.json"])
    need(set(manifest["files"]) == MEMBERS-{"BUNDLE_MANIFEST.json"}, "manifest_coverage")
    for name, digest in manifest["files"].items():
        need(sha(data[name]) == digest, "member_hashes", name)
    need(sha(data["controller.py"]) == manifest["controller_sha256"], "controller_identity")
    need(sha(data["PROTOCOL.json"]) == PROTOCOL_SHA == manifest["original_protocol_sha256"],
         "protocol_identity")
    protocol = json.loads(data["PROTOCOL.json"])
    result = json.loads(data["RESULT.json"])
    recovery = json.loads(data["RECOVERY_RECEIPT.json"])
    need(protocol["inputs_sha256"] == INPUT_SHA, "input_identity_contract")
    need(protocol["examples"] == 2560 and protocol["independent_pairs"] == 1280 and
         protocol["independent_pairs_per_family"] == 128, "sample_contract")
    need(protocol["seed_base"] == 91031000 and not protocol["promotion_eligible"] and
         not protocol["production_adoption"], "frozen_nonpromotion_contract")
    need(len(protocol["baseline_manifest"]["files"]) == 102, "declared_dependency_inventory")
    need(protocol["baseline_manifest"]["commit"] == protocol["historical_commit"] ==
         "589c5815f21d8612d0dcc931cd27a98addd58649", "declared_baseline_commit")
    source_rows = json.loads(source_readback.read_bytes())["sources"]
    need(len(source_rows) == 8 and len({r["path"] for r in source_rows}) == 8,
         "source_readback_coverage")
    need({r["path"] for r in source_rows} == set(protocol["source_hashes"]),
         "source_manifest_coverage")
    sources = []
    for row in source_rows:
        blob = row["content"].encode()
        need(row["ref"] == SOURCE_REF, "fixed_source_ref", row["path"])
        need(sha(blob) == protocol["source_hashes"][row["path"]], "source_sha256", row["path"])
        need(git_blob(blob) == row["git_blob_sha"], "source_git_blob", row["path"])
        sources.append(dict(path=row["path"], ref=row["ref"], bytes=len(blob),
            sha256=sha(blob), git_blob_sha=git_blob(blob)))
    expanded = gzip.decompress(data["RECORDS.jsonl.gz"])
    need(expanded.endswith(b"\n"), "complete_record_termination")
    lines = expanded.splitlines()
    need(len(lines) == 2560 and all(lines), "complete_record_count")
    rows = [json.loads(line) for line in lines]
    families = [r[0] for r in protocol["scenarios"]]
    need(len(families) == 10 and len(set(families)) == 10, "family_inventory")
    projected_inputs = b"".join(canonical_line({k: row[k] for k in INPUT_FIELDS}) for row in rows)
    need(sha(projected_inputs) == INPUT_SHA, "reconstructed_original_input_bytes")
    by_pair = defaultdict(dict)
    all_units = set()
    totals = Counter()
    observed_order = []
    max_mirror_score_residual = dict.fromkeys(ACTORS, 0.)
    base_bayes_terminal_disagreements = 0
    max_base_bayes_score_gap = 0.
    for index, row in enumerate(rows):
        family_index, local = divmod(index, 256)
        pair, mirror_index = divmod(local, 2)
        family, phases, _ = protocol["scenarios"][family_index]
        mirror = (1, -1)[mirror_index]
        need(set(row) == ROW_FIELDS, "row_schema", str(index))
        need(row["family"] == family and type(row["pair"]) is int and row["pair"] == pair and
             type(row["mirror"]) is int and row["mirror"] == mirror,
             "fixed_record_order", str(index))
        need(type(row["seed"]) is int and row["seed"] == 91031000+family_index*100000+pair,
             "fixed_seed_identity", str(index))
        need(type(row["label"]) is int and row["label"] in (-1, 1), "label_contract", str(index))
        obs = row["observations"]
        need(isinstance(obs, str) and len(obs) == phases[-1][0] and set(obs) <= {"+", "-"},
             "observation_contract", str(index))
        need(sha(obs.encode()) == row["input_sha256"], "observation_byte_identity", str(index))
        need(set(row["scores"]) == ACTORS and set(row["prequential_log_loss"]) == ACTORS,
             "complete_actor_inventory", str(index))
        need(all(math.isfinite(x) for x in row["scores"].values()) and
             all(math.isfinite(x) and x >= 0 for x in row["prequential_log_loss"].values()),
             "finite_actor_records", str(index))
        need(row["historical_core_calls"] == 2*(len(obs)+1), "historical_cost", str(index))
        need(row["numeric_forecast_calls"] == row["numeric_forward_calls"] == 2*len(obs),
             "numeric_cost", str(index))
        unit = (family, pair, mirror)
        need(unit not in all_units, "no_duplicate_member", str(index))
        all_units.add(unit)
        by_pair[(family, pair)][mirror] = row
        observed_order.append(unit)
        totals["observation_steps"] += len(obs)
        for key in ("historical_core_calls", "numeric_forecast_calls", "numeric_forward_calls"):
            totals[key] += row[key]
        base_bayes_terminal_disagreements += (row["scores"]["base"] > 0) != (row["scores"]["unknown_bayes"] > 0)
        max_base_bayes_score_gap = max(max_base_bayes_score_gap,
            abs(row["scores"]["base"]-row["scores"]["unknown_bayes"]))
    need(len(by_pair) == 1280, "unique_cluster_count")
    for (family, pair), members in by_pair.items():
        need(set(members) == {-1, 1}, "complete_mirror_pair")
        positive, negative = members[1], members[-1]
        need(positive["seed"] == negative["seed"] and positive["label"] == -negative["label"] and
             negative["observations"] == positive["observations"].translate(str.maketrans("+-", "-+")),
             "mirror_dependency_identity")
        for actor in ACTORS:
            max_mirror_score_residual[actor] = max(max_mirror_score_residual[actor],
                abs(positive["scores"][actor]+negative["scores"][actor]))
    first, remainder = set(observed_order[:362]), set(observed_order[362:])
    need(len(first) == 362 and len(remainder) == 2198 and not first & remainder and
         first | remainder == all_units, "recovery_partition_no_double_count")
    need(rows[361]["family"] == "markov_iid" and rows[361]["pair"] == 52 and
         rows[361]["mirror"] == -1 and rows[362]["pair"] == 53 and rows[362]["mirror"] == 1,
         "recovery_boundary")
    need(recovery["records"] == 2560 and recovery["start_index"] == 0 and
         recovery["stop_index"] == 2560 and recovery["kind"] == "complete_recovered_panel",
         "completion_receipt_range")
    need(recovery["original_protocol_sha256"] == PROTOCOL_SHA and
         recovery["controller_sha256"] == sha(data["controller.py"]), "completion_receipt_identity")
    need(recovery["new_independent_samples_from_retry"] == recovery["fitting_steps"] == 0 and
         recovery["production_adoption"] is False, "completion_receipt_nonadoption")
    need(result["records_sha256"] == sha(data["RECORDS.jsonl.gz"]) and
         result["original_protocol_sha256"] == PROTOCOL_SHA and result["inputs_sha256"] == INPUT_SHA,
         "result_input_binding")
    need(result["source_hashes"] == protocol["source_hashes"], "result_source_binding")
    need(result["retained_original_baseline_records"] == 362 and
         result["retry_added_independent_samples"] == 0 and result["recovered_execution"],
         "declared_recovery_metadata")
    with localcontext() as ctx:
        ctx.prec = 75
        alpha = Decimal(1)/220
        radii = {n: (Decimal(2)*Decimal(220).ln()/n).sqrt() for n in (128, 1280)}
        radius_strings = {str(n): str(v) for n, v in radii.items()}
    details = []
    all_deltas = []
    max_nll_summary_error = 0.
    novel_nll_deltas = []
    finite_old = finite_new = True
    for family_index, family in enumerate(families):
        selected = rows[family_index*256:(family_index+1)*256]
        counts = Counter()
        loss_sums = defaultdict(Fraction)
        pairsums = defaultdict(int)
        repairs = regressions = 0
        for row in selected:
            correct = {actor: int((1 if row["scores"][actor] > 0 else -1) == row["label"])
                       for actor in ACTORS}
            counts.update(correct)
            for actor in ACTORS:
                loss_sums[actor] += Fraction(row["prequential_log_loss"][actor])/len(row["observations"])
            delta = correct["regime"]-correct["base"]
            pairsums[row["pair"]] += delta
            repairs += delta == 1
            regressions += delta == -1
        differences = [Fraction(pairsums[i], 2) for i in range(128)]
        need(all(-1 <= d <= 1 for d in differences), "bounded_cluster_differences")
        mean = sum(differences, Fraction())/128
        all_deltas.extend(differences)
        delta_fast = Fraction(counts["regime"]-counts["hcsn_fast"], 256)
        family_lower = float(mean)-float(radii[128])
        loss_means = {actor: loss_sums[actor]/256 for actor in ACTORS}
        nll_gain = loss_means["base"]-loss_means["regime"]
        need(dict(counts) == result["counts_by_family"][family], "all_actor_correct_counts", family)
        for actor in ACTORS:
            expected = result["mean_per_observation_nll_by_family"][family][actor]
            err = abs(float(loss_means[actor])-expected)
            max_nll_summary_error = max(max_nll_summary_error, err)
            close(loss_means[actor], expected, "all_actor_nll_reaggregation")
        close(100*delta_fast, result["changes_pp_vs_hcsn_fast"][family], "hcsn_reference_deltas", 0.)
        published = result["paired_family_details"][family]
        need(published["independent_pairs"] == 128 and published["denominator"] == 256,
             "published_cluster_denominators")
        need(published["repairs_records"] == repairs and published["regressions_records"] == regressions,
             "repair_regression_counts")
        close(mean, published["paired_mean_delta_vs_base"], "cluster_exact_mean", 0.)
        close(alpha, published["alpha"], "simultaneous_alpha")
        close(radii[128], published["one_sided_radius"], "simultaneous_family_radius")
        close(max(-1., family_lower), published["one_sided_lower_delta"], "simultaneous_family_lower")
        threshold = Fraction(5 if family.startswith("static") else -2, 100)
        old_ok = delta_fast >= threshold if family_index < 6 else None
        new_ok = mean >= Fraction(-2, 100) if family_index >= 6 else None
        if old_ok is not None:
            finite_old &= old_ok
        if new_ok is not None:
            finite_new &= new_ok
            novel_nll_deltas.append(nll_gain)
        details.append(dict(family=family, records=256, pairs=128,
            correct=dict(sorted(counts.items())), regime_accuracy=str(Fraction(counts["regime"],256)),
            regime_minus_hcsn_fast=str(delta_fast), regime_minus_base=str(mean),
            repairs_vs_base=repairs, regressions_vs_base=regressions,
            mean_nll_base_minus_regime=float(nll_gain),
            one_sided_lower_vs_base=max(-1., family_lower),
            original_six_family_gate=old_ok, new_family_gate=new_ok,
            pair_delta_histogram=dict(sorted(Counter(str(d) for d in differences).items()))))
    overall = sum(all_deltas, Fraction())/1280
    overall_lower = max(-1., float(overall)-float(radii[1280]))
    novel_accuracy = sum((Fraction(d["regime_minus_base"]) for d in details[6:]),Fraction())/4
    novel_nll = sum(novel_nll_deltas,Fraction())/4
    novel_ok = novel_nll > 0 and novel_accuracy >= 0
    all_finite = finite_old and finite_new and novel_ok
    statistical = all_finite and overall_lower > 0 and all(
        d["one_sided_lower_vs_base"] >= -.02 for d in details)
    for name, actual in (("old_six_family_finite_gate",finite_old),
        ("new_four_family_finite_gate",finite_new),("novel_gain_finite_gate",novel_ok),
        ("all_finite_gates",all_finite),("statistical_adoption_gate",statistical)):
        need(result[name] is bool(actual), "original_gates_recomputed", name)
    close(overall, result["overall_paired_mean_delta_vs_base"], "overall_mean", 0.)
    close(overall_lower, result["overall_one_sided_lower"], "overall_lower")
    close(novel_accuracy, result["novel_mean_accuracy_gain"], "novel_mean_accuracy", 0.)
    close(novel_nll, result["novel_mean_nll_gain"], "novel_mean_nll")
    need(totals["observation_steps"] == result["original_observation_steps"] == 385024,
         "total_observation_cost")
    for key in ("historical_core_calls", "numeric_forecast_calls", "numeric_forward_calls"):
        need(totals[key] == result[key], "total_method_cost", key)
    need(result["production_adoption"] is False and result["promotion_eligible"] is False and
         result["end_to_end_runtime_comparable"] is False and
         result["failed_original_runtime_seconds"] is None, "retained_limits")
    return dict(schema="hepta.regime-panel.independent-saved-audit.v1", accepted=True,
        qualification_kind="saved_bytes_records_reaggregation_only",
        source_ref=SOURCE_REF, archive=dict(name=archive.name, bytes=len(raw),sha256=sha(raw)),
        members=[dict(name=n,bytes=len(data[n]),sha256=sha(data[n])) for n in sorted(data)],
        sources=sources, checks=sum(counters.values()), checks_by_group=dict(sorted(counters.items())),
        original_inputs_sha256=sha(projected_inputs), records=2560, independent_units=1280,
        recovery_partition=dict(prefix_records=362,remainder_records=2198,overlap=0,
            all_final_inputs_unique=True,
            original_failed_prefix_and_batch_raw_equality_independently_verified=False,
            reason="Completed archive omits original failed-prefix and recovery-batch archives."),
        simultaneous_bounds=dict(total_alpha="1/20",comparisons=11,alpha_each="1/220",
            family_radius=radius_strings["128"],overall_radius=radius_strings["1280"],
            cluster_range="[-1,1]",family_independent_units=128,overall_independent_units=1280,
            independence="Assumption about frozen distinct random-seed clusters; mirrors are dependent."),
        family_results=details, overall_mean_vs_base=str(overall),
        overall_one_sided_lower=overall_lower, novel_mean_accuracy_gain=str(novel_accuracy),
        novel_mean_nll_gain=float(novel_nll), gates=dict(original_six=finite_old,
            new_four=finite_new,novel_gain=novel_ok,all_finite=all_finite,
            statistical_adoption=statistical,promotion_eligible=False,production_adoption=False),
        saved_cost=dict(totals), max_nll_summary_rounding_difference=max_nll_summary_error,
        base_unknown_bayes_terminal_disagreements=base_bayes_terminal_disagreements,
        max_base_unknown_bayes_score_gap=max_base_bayes_score_gap,
        max_mirror_score_residual=dict(sorted(max_mirror_score_residual.items())),
        scope_limits=dict(actor_model_imports=0,actor_forward_calls=0,fit_calls=0,
            new_observations=0,provider_calls=0,original_dependency_files_reopened=0,
            frozen_latent_labels_regenerated=False,original_model_artifact_bytes_reopened=False,
            original_prefix_raw_opened=False,original_batch_raw_opened=False),
        elapsed_seconds=time.perf_counter()-started)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--source-readback",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=audit(args.archive,args.source_readback)
    result["checker_sha256"]=sha(Path(__file__).read_bytes())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as f:
        json.dump(result,f,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")
    print(json.dumps({k:result[k] for k in ("accepted","checks","records","independent_units",
        "gates","saved_cost","elapsed_seconds")},sort_keys=True))
if __name__=="__main__":
    main()

