"""Offline receipt consistency, including failures. No model execution or admission."""
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SIZES = {"0.1B": (24, 1024), "0.5B": (30, 2048), "1B": (38, 2560)}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(path):
    return sha256((HERE / path).read_bytes()).hexdigest()


def strict(obj):
    d = dict(obj)
    require(len(d) == len(obj), "duplicate JSON key")
    return d


def finite(value):
    raise ValueError("non-finite JSON value " + value)


def check():
    lock = (HERE / "SHA256SUMS").read_text().splitlines()
    records = {}
    links = 0
    tracked = set()
    for line in lock:
        digest, name = line.split("  ", 1)
        path = (HERE / name).resolve()
        require(path.is_relative_to(HERE) and name not in tracked, name)
        require(sha(name) == digest, "changed " + name)
        tracked.add(name)
        if name.endswith(".json"):
            records[name[:-5]] = json.loads(path.read_text(), object_pairs_hook=strict,
                                             parse_constant=finite)
    require(set(p.relative_to(HERE).as_posix() for p in HERE.glob("**/*.json")
                if p.parent == HERE or p.is_relative_to(HERE / "results") or p.is_relative_to(HERE / "weights")) == {k + ".json" for k in records},
            "untracked or missing receipt, write local results outside the source folder")
    for name in tracked:
        if name.endswith(".md"):
            path = HERE / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if link.startswith(("https://", "http://", "#")):
                    continue
                dest = (path.parent / link.split("#")[0]).resolve()
                if dest.is_dir() and dest.is_relative_to(HERE):
                    # GitHub directory links in frozen reports must resolve to tracked content.
                    prefix = dest.relative_to(HERE).as_posix() + "/"
                    require(any(p.startswith(prefix) for p in tracked), name + " -> " + link)
                else:
                    require(dest.is_file() and (not dest.is_relative_to(HERE)
                            or dest.relative_to(HERE).as_posix() in tracked), name + " -> " + link)
                links += 1
    a = records["coverage"]
    require(a["scanned_paths"] == 983 and a["scanned_blobs"] == 925 and
            a["python_ast"]["parsed"] == 415 and not a["python_ast"]["failures"], "census")
    require(len(records["branch_heads"]["heads"]) == 258, "snapshot")
    total = 0
    compact = records["weights/compact"]
    for size, entry in compact.items():
        ident = sha("weights/" + size + ".json")
        m = records["weights/" + size]
        require(m["preset"] == size and entry["manifest_sha256"] == ident, size)
        require(m["device"] == "cpu" and all(m[k] == 0 for k in
                ("fitted_samples", "gradient_steps", "optimizer_steps")), "construction")
        for source, digest in m["source"].items():
            path = source + ".py" if source in ("forge", "ink") else "../direct_stem_20261227/" + source
            require(sha(path) == digest, path)
        rows = list(m["tensors"].values())
        require(len(rows) == entry["tensors"] and entry["scalars"] == m["total"]["count"], size)
        for key, val in m["total"].items():
            require(sum(t[key] for t in rows) == val, size + " " + key)
        if size == "smoke":
            continue
        layers, width = SIZES[size]
        require(4*layers*width*(width+1)+537*width == entry["scalars"], "parameter count")
        total += len(rows)
        dense = records["results/dense-" + size]
        edit = records["results/edit-" + size]
        fast = records["results/fast-" + size]
        require(dense["manifest_sha256"] == edit["parent_sha256"] == ident and
                dense["tensors_used"] == edit["parent_tensors_read"] == len(rows), size)
        require(dense["scores"]["dense"]["correct"] == 1082 and not dense["changed"] and
                fast["preset"] == size and not fast["changed"], "dense baseline")
        require({k:v["correct"] for k,v in edit["scores"].items()} ==
                dict(parent=1082, child=1569, bypass=1569, no_latent=1572, no_edges=1561),
                "PERC ablations")
        require(edit["vs_parent"] == dict(won=501,lost=14,changed=622) and
                edit["vs_bypass"]["changed"] == 0, "PERC changes")
        rec = next(r for r in records["pft_child"] if r["size"] == size)
        require(rec["parent"] == ident and rec["rejected"] == 15 and not rec["production_admission"]
                and rec["parameters"] == 8640*320+32*width
                and sha256(bytes.fromhex(rec["manifest_hex"])).hexdigest() == rec["manifest_sha256"],
                "transport")
        for h in ("hia_forward", "hia_forward_10"):
            r = records[h]
            row = next(z for z in r["results"] if z["preset"] == size)
            require(row["manifest_sha256"] == ident and not row["different_top1"]
                    and row["verified_active_integer_state_and_carry_words"] ==
                    8 * layers * width * r["samples"] and
                    r["runner_sha256"] == sha("hia_forward.py"), "recurrence")
        split = next(z for z in records["hia_split"]["results"] if z["source"]["preset"] == size)
        require(split["source"]["manifest_sha256"] == ident and
                split["tail_digest"] == split["cold_subprocess"]["restored_trace_sha256"], "restart")
        for control, c in split["comparisons"].items():
            expected = None if control in ("keep_pairs", "remote_ready") else 65
            require(c["first_difference_event_1based"] == expected, control)
    require(set(compact) == set(SIZES) | {"smoke"} and total == 745, "weights")
    for name, obj in records.items():
        if isinstance(obj, dict) and "assembly_sha256" in obj:
            require(obj["assembly_sha256"] == sha("hia_q38.hepta") and
                    obj["elf_sha256"] == records["hia_check"]["elf_sha256"], name)
    h = records["hia_readout"]
    q = h["q24_native"]
    e = records["results/edit-0.1B"]
    require(h["runtime"]["runner_sha256"] == sha("hia_readout.py")
            and h["builds"]["q24"]["source_sha256"] == sha("hia_readout.hepta")
            and all(h["identity"][k] == e[k] for k in ("parent_sha256","decoder_sha256","field_sha256")),
            "readout identity")
    require(q["exact_decisions"] == q["certified_vs_real_input_field"] == 1797 and
            q["correct"] == 1569 and 2*q["bound_max"] < q["gap_min"] and
            q["changed_vs_f32"] == q["changed_vs_f64"] == 0, "native readout")
    joint = records["hia_joint"]
    parent = records["weights/0.1B"]["tensors"]
    require(all(sha(name) == val for name, val in joint["sources"].items()) and
            joint["identity"]["tensor_file_sha256"] ==
            {k:v["sha256"] for k,v in parent.items() if k != "ink.weight"}, "joint sources")
    require(joint["recurrence"]["legacy_ten_trace_equal"] and
            joint["recurrence"]["exact_active_words"] == 8 * 24 * 1024 * 1797 and
            joint["q24_native"]["correct"] == 1569 and
            joint["bridge"]["changed_q24_components_vs_no_layers"] == 1797*64 and
            joint["comparisons"]["fp64_no_layers"]["changed_vs_joint"] == 0, "joint ablation")
    speech = records["temporal_extra_result"]
    require(speech["files_scored"] == 120 and speech["packets"] == 591 and
            sha("temporal_extra.py") == speech["source_sha256"] and
            sha("temporal_extra_index.json") == speech["index_sha256"], "FSDD")
    redraw = records["redraw"]["arms"]
    require(redraw["targeted"]["reads"] == redraw["random"]["reads"] == 3603 and
            [redraw[k]["correct"]["32"] for k in ("single","identical","targeted","random","three")]
            == [0,0,29,6,28] and records["redraw_variation"]["first_draw_native_check"], "redraw")
    lang = records["results/language"]
    blind_text = records["results/language_blind"]
    require(lang["script"] == sha("language_cell.py") and
            lang["sealed_sha256"] == sha("results/language_blind.json") and
            lang["parent"] == sha("weights/0.1B.json") and lang["native_calls"] == 1400 and
            lang["max_error"] < lang["channel_half_gap"] and not lang["action_authority"] and
            lang["selective"]["wrong"] == 27 and lang["arms"]["native"]["correct"] == 639 and
            blind_text["predictions"]["native"] == blind_text["predictions"]["direct"], "language")
    for arm in lang["arms"].values():
        cm = arm["confusion"]
        require(sum(map(sum,cm)) == 700 and
                sum(row[i] for i,row in enumerate(cm)) == arm["correct"], "language totals")
    clock = records["clock_joint"]
    require(clock["reference_cases"] == 36 and clock["checkpoint_cases"] == 216 and
            clock["max_reference_l1"] < 1e-12 and clock["max_bound_fraction"] <= 1 and
            clock["materialized"]["rate_readout"]["calls"] == 8 and
            clock["materialized"]["altered_record_rejected"], "shared-clock replay")
    for k, ix in (("hia_project",0),("hia_project_margin",227)):
        project = records[k]
        require(project["sample"] == ix and project["q24"]["correct"] == (ix == 0) and
                all(sha(n) == val for n,val in project["sources"].items()) and
                project["native_summary"]["matrix_sites"] == len(project["sites"]) == 98 and
                project["native_summary"]["exact_affine_outputs"] == 198720, k)
    qt = records["qt_recover"]
    a, b = qt["counterexample"]
    require(all(sha(n) == val for n,val in qt["sources"].items()) and qt["test_steps"] == 28
            and qt["physical_devices"] == 0 and qt["counts"]["applied"] == 6 and
            a["recovery_status"] == b["recovery_status"] == "uncertain" and
            a["after_recovery"] == b["after_recovery"] and
            a["observer_only_count"] != b["observer_only_count"], "reconciliation")
    h1 = records["results/home"]
    require(all(sha(n) == val for n,val in h1["programs"].items()) and
            h1["n"] == sum(h1["class_totals"]) == 1076 and not h1["actions_issued"] and
            sha("results/home_predictions.json") == h1["predictions_sha256"] and
            h1["arms"]["native"]["correct"] == 663 and h1["arms"]["reference"]["correct"] == 768,
            "64 intents")
    r0 = records["results/radius"]["original"]["summary"]
    r1 = records["results/radius"]["second"]["summary"]
    require(r0["q48_output_sha256"] == q["q48_output_sha256"] and
            r0["tests"]["2^-8"]["errors_uncorrectable"] == 192 and
            r1["tests"]["2^-8"]["errors_uncorrectable"] == 321, "radius")
    more = records["results/home_edit/result"]
    require(more["checkpoint_sha256"] == sha("results/home_edit/edit.json") and
            more["index_sha256"] == sha("home_folds.json") and more["executed_actions"] == 0 and
            more["native_calls"] == 4*9960 and more["distinct"]["n"] == 9957 and
            all(sha(n) == val for n,val in records["results/home_edit/edit"]["programs"].items()),
            "home edit identity")
    for i,row in enumerate(more["rows"],2):
        key = "results/home_edit/sealed-" + str(i)
        require(row["fold"] == i and row["receipt"] == sha(key+".json") and
                row["execution"]["deep"] == (i == 2) and
                all(len(x) == row["n"] for x in records[key]["arms"].values()), "fold " + str(i))
    for method, correct, mistakes in (("original",6216,185),("reference",7158,98),
                                      ("mix",7224,100),("edited",7241,93)):
        info = more["all"]["arms"][method]
        require(info["correct"] == sum(z["correct"][method] for z in more["rows"]) == correct and
                sum(info["inquiry_to_mutation"]) == mistakes, method)
    preserve = records["field_preserve"]
    branches = preserve["branches"]
    require(preserve["identity"]["parent_sha256"] == sha("weights/0.1B.json") and
            preserve["identity"]["field_sha256"] == e["field_sha256"] and
            preserve["stream"]["rewrites"] == 64 and not preserve["stream"]["protected_word_changes"] and
            preserve["stream"]["protected_words_checked"] == 262144 and
            branches["fp32_out23"]["vision"]["changed_class_scores"] == 10630 and
            not branches["q24_lanes"]["vision"]["changed_class_scores"] and
            preserve["witnesses"]["private_traces_separated"] == 21, "cross-head preservation")
    risks = records["home_risk"]
    chosen = risks["by_policy"]["selective"]["scopes"]["core"]
    require(risks["script_sha256"] == sha("home_risk.py") and
            risks["checked"]["n"] == more["all"]["n"] and
            (chosen["proposed"],chosen["wrong"],chosen["wrong_from_queries"]) == (1964,124,78) and
            risks["declared_action_count"] == 0, "risk review")
    cross = records["results/cross"]
    shift = records["results/translation"]
    require(cross["edit_sha256"] == sha("results/translation.json") and not cross["production_admission"]
            and shift["coordinate_scale"] == 1<<24 and (shift["old"],shift["new"]) == (4,1) and
            sum(x*x for x in shift["delta"]) == 221681 < 2**18 and
            shift["modified_q24"] == records["results/radius"]["original"]["grid_witness"][0]["edited_q24_bank_sha256"],
            "committed change")
    for cohort,old,changes in (("original",r0,[227]),("second",r1,[])):
        result = cross["cohorts"][cohort]
        require(result["rollback_exact"] and result["repeated_write_and_reversal_rejected"] and
                result["proof"]["exact_decisions"] == old["n"] and result["changed"] == changes and
                result["correct"] == old["tests"]["2^-14"]["correct_upper_bound"] ==
                old["n"] - old["tests"]["2^-14"]["errors_uncorrectable"], "fixed-input optimum")
    replay = records["replay_columns"]
    exact = records["field_preserve_exact"]
    require(replay["packet_sha256"] == sha("field_column_delta.json") and
            replay["parent_file_sha256"] == parent["blocks.23.out.weight"]["sha256"] and
            replay["write"]["after"] == exact["artifact"]["edited_w_sha256"] and
            replay["write"]["changed"] == exact["artifact"]["changed_coefficients"] == 987840 and
            replay["byte_restored"] and replay["negative_cases"] == 3 and not replay["activated"] and
            exact["balanced"]["naive_changed_words"] == 4006 and
            not exact["balanced"]["balanced_changed_words"], "FP32 field")
    memory = records["results/terminal"]
    require(memory["script"] == sha("internal_memory.py") and
            memory["predictions_sha256"] == sha("results/terminal_predictions.json") and
            memory["correct"]["reset"] == memory["correct"]["old_terminal"] == 341 and
            memory["correct"]["patched"] == memory["correct"]["literal"] == 639 and
            memory["arms"]["patched"]["grid_and_random"]["rows_correct"] == 1056 and
            not memory["diagnostics"]["plateau_changes"], "native terminal memory")
    precision = records["results/terminal_precision"]
    require(precision["fp32"]["ready_excess"] == 12288 and not precision["fp32"]["admitted"]
            and precision["fp64"]["admitted"], "rounding regression")
    for size,(layers,width) in SIZES.items():
        fleet = records["results/terminal-"+size]
        require(fleet["preset_manifest_sha256"] == sha("weights/"+size+".json") and
                fleet["tensors_read"] == 8*layers+2 and fleet["coef_changes"] == 0 and
                fleet["metrics"]["rows_correct"] == 700 and fleet["correct"] == 639 and
                fleet["terminal_calls"] == 1400*((width+9)//10) and
                fleet["last_integer_words"] == 8*700*width and not fleet["active"], "scale "+size)
    cpu = records["results/terminal_cpu"]
    require(cpu["cpu_reader"] == sha("terminal_cpu.py") and set(cpu["results"]) == set(SIZES), "CPU")
    for scale, row in cpu["results"].items():
        orig = records["results/terminal-"+scale]
        require(row["utterances"] == 700 and row["symbols"] == 19600 and
                row["prediction_sha256"] == orig["prediction_sha256"] and
                row["patch_sha256"] == orig["patch_sha256"], scale+" CPU")
    compact = records["compact_memory"]
    replay6 = compact["replay"]
    require(compact["parent"] == sha("weights/0.1B.json") and
            compact["amplitude_stress"]["min_gap_q24"] == 13 and
            replay6["active_boundary_count"] == 6 and
            all(replay6["results"][key]["both_exact"] == 3072
                for key in ["dense_fp32","full_q38","exact","codec70"]) and
            replay6["results"]["codec69"]["both_exact"] == 1540, "compact terminal")
    text6 = records["results/compact_language"]
    evidence = text6["results"]
    require(text6["script"] == sha("compact_language.py") and
            text6["patch"] == replay6["patch_sha256"] and not text6["authorized"] and
            text6["predictions"] == sha("results/compact_predictions.json") and
            evidence["exact"]["prediction_sha256"] == cpu["results"]["0.1B"]["prediction_sha256"] and
            evidence["codec70"]["changed_terminal_words"] == 4200 and
            evidence["codec70"]["both_exact"] == 700 and
            evidence["codec69"]["wrong_symbols"] == 34 and not evidence["codec69"]["labels_changed"]
            and evidence["shuffle"]["correct"] == 209 and evidence["reset"]["correct"] == 341,
            "compacted language")
    multi = records["multimemory"]
    require(multi["parent"] == compact["parent"] and
            multi["six_lane_control"]["exact_terminal_collisions"] == 224 and
            multi["interventions"]["same_suffix_after_boundary_swap"] == 1024 and
            all(multi["replay"][n]["fp32_unseen"]["exact"] == correct and
                multi["replay"][n]["native_unseen"]["exact"] == 256 and
                multi["replay"][n]["time64_unseen"]["exact"] == 256 for n,correct in
                (("3",226),("4",212))), "multiple events")
    cross = records["cross_organ"]
    more = records["cross_organ_recheck"]
    require(not cross["physical_devices"] and cross["prespecified_sha256"] == sha("cross_organ_protocol.json")
            and all(sha(k) == v for k,v in cross["source_sha256"].items())
            and cross["scores"]["primary"]["correct_match"] == 80 and
            cross["checks"]["primary_proposals_read_back"] == 123 and
            cross["checks"]["primary_vs_geometry_changed"] == 0 and
            more["prior_sha256"] == sha("cross_organ.json") and more["prior_reproduced"] and
            more["scores"]["both_fresh"]["correct_match"] == 32, "joint proposals")
    guard = records["action_guard_results"]
    core = guard["summary"]["selective"]["core"]
    require(all(sha(k)==v for k,v in guard["guard_and_tests"].items()) and
            guard["script_sha256"] == sha("action_guard_eval.py") and
            guard["judge_sha256"] == sha("home_risk.py") and
            guard["checked"]["n"] == 9960 and not guard["real_authorization"]["approvals"]
            and core["before"]["wrong"] == 124 and core["screened"]["wrong"] == 1 and
            core["blocked"]["correct"] == 1709 and core["screened"]["proposed"] == 132 and
            guard["real_authorization"]["executed_actions"] == 0, "proposal scope")
    review = records["pair_review"]
    first = records["results/pair_probe"]
    wide = records["results/wide_probe"]
    require(all(sha(k)==v for k,v in review["reviewed"].items()) and
            review["script_sha256"] == sha("pair_review.py") and
            review["corner_check"]["one_step_checks"] == 81920 and
            first["script"] == sha("pair_probe.py") and wide["script"] == sha("wide_probe.py")
            and wide["verified_integer_rows"] == 20*wide["hia_calls"] == 2800800,
            "calibration sources")
    for stage,arm,stress,remaining in [(first,"pair_center","outside",299),
                                      (wide,"joint","all180",160)]:
        for k,condition in stage["panels"].items():
            item = condition[arm]
            require(item["readings"] == 2304 and condition["full"]["readings"] == 2880 and
                    item["audit"] == condition["full"]["audit"] == 20736 and
                    condition["full"]["complete"] == 72 and not item["rejected"] and
                    item["successes"] == (remaining if k==stress else 576) and
                    item["complete"] == (0 if k==stress else 72), "static load "+k)
    certified = records["wide_review"]
    require(all(sha(k)==v for k,v in certified["reviewed"].items()) and
            certified["script_sha256"] == sha("wide_review.py") and
            certified["implementation"]["quotient_remainder_rows"] == 1694720 and
            certified["proof"]["max_error_q24"] == 162546, "wide control certificate")
    budget = records["results/edit_budget"]
    require(budget["source"] == sha("edit_budget.py") and
            budget["ambiguity"]["identical_transcripts"] == 256 and
            budget["ambiguity"]["empty_gap_words"] == 21474 and not budget["physical_actions"] and
            all(z["select"]["complete"] == z["append_all"]["complete"] == z["full"]["complete"] == 48
                and z["select"]["readings"] == 48*(32+int(i))
                and z["edit_checks"]["restored"] == 192 and
                z["rotate"]["complete"] == (48 if i in ("0","8") else 0)
                for i,z in budget["panels"].items()), "selective extension")
    stable = records["stable_clock"]
    require(stable["source_patch"] == multi["patch"]["sha256"] and
            stable["decomposition"]["exact_coefficients"] == 21504 and
            all(v["split_pure32"]["exact"] == v["reference_hia"]["exact"] == 256
                for v in stable["evaluations"].values()) and
            not stable["evaluations"]["4_fresh"]["first_only_perturbation"]["exact"], "clock")
    pairs = records["pairing_bound"]
    require(pairs["prior_sha256"] == sha("cross_organ.json") and
            pairs["recheck_sha256"] == sha("cross_organ_recheck.json") and
            all(sha(k)==v for k,v in pairs["sources"].items()) and
            pairs["exhaustive"]["verified_summary_cells"] == 1589 and
            pairs["active"]["cartesian"]["correct"] == 36 and
            pairs["review"]["future_replacement_mask_equal"], "pairing")
    lab = records["results/workbench"]
    complete = lab["arms"]["hia-direct-native-linux-x86_64"]
    control = lab["arms"]["misbound"]
    require(lab["source"] == sha("cell_workbench.py") and
            lab["pins"]["stable_clock.npz"] == stable["decomposition"]["patch_sha256"] and
            lab["seal"] == sha("results/workbench_seal.json") and not lab["device_actions"] and
            complete == lab["arms"]["hia-asm.v1-locked-subset-interpreter"] and
            complete["both"] == 292 and control["both"] == 56 and
            not control["second_pair_symbols_changed"] and
            all(v["passed"] and v["calibration"] == 32+int(k)
                for k,v in lab["controls"].items()), "offline workbench")
    bridges = records["results/count_bridge"]
    window = records["results/refractory_window"]
    require(bridges["script"] == sha("count_bridge.py") and
            bridges["raw_native_calls"] == bridges["interpreter_calls"] == 129 and
            len(bridges["rows"]) == 12 and
            all(v["expected_brier"]["direct"] < v["expected_brier"]["two_bridges"]
                and v["max_cell_gap_mc"] < .0032 and
                max(d["upstream_marginal_l1"] for d in v["diagnostics"]) < 1e-12
                for v in bridges["rows"]), "joint arrival law")
    require(window["prior"] == sha("results/count_bridge.json") and
            window["script"] == sha("refractory_window.py") and
            window["assembly_calls"] == window["native_calls"] == 2064 and
            len(window["rows"]) == 6 and
            all(len(v["grids"]) == 4 and all(g["naive_double"] > .001 and g["native_double"] == 0
                 and g["native_total_variation"] < 3e-8 for g in v["grids"].values())
                for v in window["rows"]), "short-window state")
    probability = records["probability_gap"]
    age = records["renewal_age"]
    require(probability["script_sha256"] == sha("probability_gap.py") and
            probability["source"]["commit"] == age["source_commit"] and
            probability["inventory"]["metric_records_checked"] == 147 and
            probability["report_rows_verified"] == 42, "upstream score summaries")
    require(age["checks"]["silent_restart_checks"] == 288 and
            age["histories"]["same_mean"]["absolute_gap"] > .049 and
            5.52 < age["split"]["ratio"] < 5.53 and
            age["compression"]["0.03355"]["path_tv_upper_bound"] < .000955,
            "renewal age and split law")
    archive = records["results/artifact_census"]
    coverage = records["coverage"]
    numbers = records["array_review"]
    ledger = records["receipt_review"]
    require(archive["commit"] == coverage["commit"] == numbers["commit"] and
            archive["script_sha256"] == sha("artifact_census.py") and
            archive["paths"] == coverage["hcsn_paths"] and archive["unique"] == coverage["hcsn_unique"] and
            archive["previous"] == coverage["scanned_blobs"] and archive["added"] == 1370 and
            archive["streamed"][".zip"]["streams"] == 47 and
            len(archive["failed_archives"]) == numbers["crc_failures"] == 3 and
            set(item[0] for item in archive["failed_archives"]) == set(numbers["quarantined_archives"]),
            "artifact coverage")
    require(numbers["runner_sha256"] == sha("array_review.py") and
            numbers["index_sha256"] == sha("array_review_index.json") and
            numbers["all_blobs_verified"] and numbers["all"]["files"] == 105 and
            numbers["remote_head_total"]["changed_weight_values"] == 5632 and
            numbers["remote_head_total"]["changed_bias_values"] == 3, "array audit")
    require(ledger["script_sha256"] == sha("receipt_review.py") and
            ledger["coverage"]["counts"]["verified_blobs"] == 982 and
            ledger["coverage"]["counts"]["parsed_blobs"] == 980 and
            ledger["named_links"]["paths_with_discrepancy"] == 50 and
            ledger["finite_difference"]["followup"]["failed"] == 1 and
            ledger["in_memory_controls"]["rejected"] == 6, "receipt audit")
    relations = records["results/branch_relationships"]
    history = records["results/historical_indices"]
    require(history["script"] == sha("historical_indices.py") and
            history["extra"]["outside_additional_unique"] == 111 and
            history["extra"]["outside_paths"] == 114 and
            relations["data"] == sha("results/branch_compare.json") and
            relations["script"] == sha("branch_relationships.py") and
            records["results/branch_compare"]["inventory_sha256"] == sha("branch_heads.json") and
            relations["all_heads"]["heads"] == 258 and relations["all_heads"]["may_be_partial"] == 242,
            "branches")
    tips = records["results/tip_audit"]
    roots = records["results/branch_roots"]
    require(tips["script_sha256"] == sha("tip_audit.py") and
            tips["root_ids"] == sha("results/branch_roots.json") and
            tips["direct_sha256"] == sha("results/branch_direct_trees.json") and
            set(tips["heads"]) == set(roots) == set(records["branch_heads"]["heads"].values()) and
            tips["inherited"]["tips"] == 239 and tips["direct"]["tips"] == 19 and
            tips["combined"]["tips"] == 258 and tips["combined"]["exact_paths"] == 2321017 and
            tips["union"]["objects_absent_from_baseline"] == 44762 and
            all(v["tree"] == roots[k] for k,v in records["results/branch_direct_trees"].items()),
            "archive to current root alignment")
    systems = records["results/system_sources"]
    index = records["system_sources_index"]
    hia = systems["hia"]
    q38 = records["hia_joint"]["builds"]["q38"]
    kernel = hia["9928f0a16683f77ba34c9ee1fd8383e72da74418"]
    require(systems["script_sha256"] == sha("system_sources.py") and
            systems["index_sha256"] == sha("system_sources_index.json") and
            len(index) == systems["unique"] == sum(systems["counts"].values()) == 695 and
            all(t in tips["heads"] for v in index.values() for _,t,_ in v) and
            sum(map(len,index.values())) == systems["path_objects"] == 723 and
            set(hia) <= set(index) and len(hia) == 117 and systems["parsed"] == 115 and
            systems["default_objects"] == 54 and systems["test_objects"] == 60 and
            {k for k,v in hia.items() if "object" not in v} == set(systems["resolved"]) and
            len(systems["resolved"]) == 3 and systems["compile_only"] and
            all(kernel[k] == q38[k + "_sha256"] for k in ("core","object","compiler")) and
            q38["source_sha256"] == sha("hia_q38.hepta"), "historical HIA and Q38")
    roles = records["results/role_comparison"]
    require(roles["source_checks"]["archived_offers"] == 0 and
            roles["recomputed"]["common_dot_pairs"] == 16456 and
            roles["recomputed"]["minimal_completion_checks"] == 10090 and
            roles["recomputed"]["fee8"]["integer_scores"]["24"] == [-80,1888],
            "conditional fallback")
    legacy = records["legacy_ports"]
    require(legacy["static"]["historical_unique_blobs"] == 97 and
            legacy["static"]["main_selected"] == 26 and legacy["pft"]["actual_shards_read"] == 6
            and not legacy["pft"]["owner_admission_proven"] and not legacy["pft"]["rust_executed"],
            "historical Rust ports")
    bounded = records["results/bounded_retry"]
    summary = records["results/role_totals"]
    ar = bounded["arithmetic"]
    manifest = records["weights/bounded_retry"]
    require(bounded["runner_sha256"] == sha("bounded_retry.py") and
            bounded["weight_sha256"] == sha("weights/bounded_retry.json") and
            bounded["prior_sha256"] == sha("role_comparison.py") and
            bounded["audit_sha256"] == sha("role_totals.py") and
            bounded["build"]["source"] == sha("role_score.hepta") and
            len(bytes.fromhex(manifest["u32le"])) == manifest["byte_length"] == 136 and
            sha256(bytes.fromhex(manifest["u32le"])).hexdigest() == manifest["payload_sha256"] and
            ar["totals"] == summary["total"] and ar["totals"]["deferred"] == 125829127 and
            summary["full_oracle"]["interior_fee_denominators"] == 251658240 and
            ar["margin_calls"] == 35286 and ar["complete_example"] == [541,541] and
            ar["incomplete_example"][0] < 0 < ar["incomplete_example"][1] and not bounded["actions"],
            "bounded fallback margins")
    tail = records["results/tail_restore"]
    require(tail["script"] == sha("tail_restore.py") and tail["previous"] == sha("renewal_age.py")
            and tail["native_calls"] == tail["interpreter_calls"] == tail["cases"] == 1540
            and tail["prior_nonpositive_denominator"] == 114 and tail["max_forecast_error"] < 1e-12
            and tail["max_integral_gap"] < 1e-12 and tail["max_restart_gap"] < 1e-14
            and tail["max_q24_error"] < 3e-8 and all(sum(w["q38"]) == 2**38 for w in tail["q38_examples"]),
            "tail restoration")
    import copy
    for partition, before, after, old_pairs, new_pairs in (
            ("known",639,679,292,329),("next",653,669,306,320)):
        key = "results/intent_" + partition
        seal, scores = records[key], records[key+"_scores"]
        require(seal["code"] == sha("intent_patch.py") and
                seal["patch"]["manifest"] == sha("weights/intent_overlay.json") and
                seal["patch"]["changed_positions"] == 115 and
                scores["sealed_sha256"] == sha(key + ".json") and scores["meets_gate"] and
                not seal["authority"] and not scores["actions"] and
                [scores["single"][k] for k in ("original","edited")] == [before,after] and
                [scores["pairs"][k] for k in ("original","edited")] == [old_pairs,new_pairs] and
                all(seal[v]["stored"] == 19600 and seal[v]["calls"] == 5600 and
                    not seal[v]["direct_disagreement"] and not seal[v]["recovery_errors"]
                    for v in ("baseline","candidate")), "paired transfer " + partition)
    replay = copy.deepcopy(records["results/intent_portable"])
    for name in ("baseline","candidate"):
        require("interpreter" in replay[name]["engine"], "paired source replay")
        replay[name]["engine"] = records["results/intent_next"][name]["engine"]
    ceiling = records["results/intent_ceiling"]
    require(replay == records["results/intent_next"] and
            ceiling["single"]["scores7"]["ceiling"] == 677 and
            ceiling["ordered"]["scores7"]["shared_both"] == 328, "transfer ceiling")
    inventory=records["history_inventory"]
    require(inventory["script_sha256"]==sha("history_inventory.py") and
            inventory["summary"]["objects"]==44762 and
            inventory["summary"]["non_system_objects"]==44067 and
            inventory["summary"]["python_queue"]["entries"]==8702,"historical paths")
    archival=records["results/feedback_cells"]
    feedback=records["weights/feedback_cells"]
    require(archival["runner"]==sha("feedback_cells.py") and
            archival["weights"]==sha("weights/feedback_cells.json") and
            [len(feedback["fields"][i]) for i in ("7","64")]==[27,412] and
            archival["history"]["64"]["online"]["net"]==448 and
            archival["history"]["7"]["online"]["net"]==0 and
            sum(s["previous_snapshot_on_previous_rows"]["losses"]
                for s in archival["history"]["64"]["steps"])==128 and
            not feedback["authority"],"prequential edits")
    for dataset in ("snips","clinc"):
        seal=records["results/seal_"+dataset]
        score=records["results/transfer_"+dataset]
        require(sha("results/seal_"+dataset+".json")==score["seal"] and
                seal["rows"]==score["n"] and all(sha(k)==v for k,v in seal["code"].items())
                and not seal["authority"] and not score["executed"],"transfer predictions")
    external=records["results/transfer_clinc"]["groups"]
    require(external["seven_no_archive_overlap"]["v3"]["net"]==-1 and
            external["home_no_archive_overlap"]["adapted"]["net"]==-2 and
            records["results/transfer_snips"]["groups"]["seven_no_archive_overlap"]["v3"]["net"]==45,
            "external failures")
    resume=records["qt_resume"]
    queue=records["qt_intent_results"]
    require(all(sha(k)==v for test in [queue,resume] for k,v in test["source_sha256"].items()) and
            all(a["pairs"]==a["verified"]==49 and a["negative_events_unchanged"]==11
                for a in queue["layouts"].values()) and
            resume["before_commit_single_retry"]==resume["committed_no_replay"]==12 and
            resume["process_interruptions"]==resume["complete_ordered_histories"]==24 and
            resume["second_recovery_total_clicks"]==0, "local Qt staging and interruptions")
    paired=records["results/paired_desktop"]
    require(paired["seal"]==sha("results/seal_snips.json") and
            all(sha(k)==v for k,v in paired["source"].items()) and
            paired["all_correct"]==12569 and paired["n"]==13084 and
            paired["stem"]["symbols"]==366352 and paired["stem"]["errors"]==0 and
            all(a["staged"]==a["rechecked"]==128 for a in paired["desk"].values()) and
            paired["desk_both"]==118 and not paired["physical_device"] and not paired["service_calls"],
            "paired drafts and semantic losses")
    edge=records["results/edge_compare"]
    require(all(sha(k)==v for k,v in edge["sources"].items()),"edge implementation")
    seen=set()
    for name,n in (("fp32",4),("fixed",1)):
        runs=edge["releases"][name]["observations"]
        require(len(runs)==4 and runs["linux_qt"]["confirmed_qt_rows"]==49 and
                runs["linux_with_android_sqlite"]["backend"]=="android" and
                runs["darwin"]["runtime_warnings"]==(21 if name=="fp32" else 0),"edge hosts")
        require(all(len(set(e[key] for e in runs.values()))==n
                    for key in ("state_sha256","coefficient_sha256")),"edge state")
        for e in runs.values():
            require(e["rows"]==e["ordered_correct"]==49 and e["hia_calls"]==784 and
                    e["intermediate_scalar_comparisons"]==16464 and e["symbols"]==2744 and
                    e["zero_mismatch"] and e["synthetic_only"] and not e["service_actions"] and
                    not e["production_admission"],"synthetic edge replay")
            seen.add((e["symbol_sha256"],e["draft_sha256"]))
    require(len(seen)==1,"edge readout")
    index=records["results/stress_index"]
    scored=records["results/stress_report"]
    require(scored["index"]==sha("results/stress_index.json") and not scored["primary_accepted"] and
            not scored["production_admission"] and all(sha(k)==v for k,v in index["pins"].items()) and
            all(sha("results/"+k)==v for k,v in index.items() if k.endswith(".json")) and
            scored["total"]["7"]["match"]["vs_base"]["net"]==-5 and
            scored["total"]["64"]["split"]["vs_base"]["net"]==-20,"stress failure")
    measures=records["results/edge_replayed"]
    require(measures["baseline"]==sha("results/seal_snips.json") and measures["rows"]==13084 and
            measures["symbols"]==366352 and measures["h_calls"]==104672 and
            measures["symbols_changed"]==measures["labels_changed"]==0 and
            not measures["authority"] and not measures["training"],"full edge rerun")
    integer=records["edge_integer"]
    require(integer["capacity"]["complete_bits"]==2605 and
            integer["capacity"]["terminal_bits"]==2592 and
            integer["capacity"]["uncoupled_terminal_bits"]==1303 and
            integer["scalar"]["count"]==56595,"integer bounds")
    hist=records["history_merge"]
    require(hist["script"]==sha("history_merge.py") and not hist["executed_historical_code"] and
            not hist["connected_to_device"] and sha("history_merge.json")==
            "f8a4f44cbc0cc8fc9a31b5b05257524367e708fa1f0ffd7e073e8671fd44e739","source closure")
    require(all(sha(k)==v for k,v in records["controlled_regression"]["source_sha256"].items()),
            "offline reader versions")
    text_audit=records["history_text"]
    require(text_audit["verified_prefix"]==text_audit["queue_length"]==4167 and
            text_audit["bytes"]==32105401 and text_audit["script_sha256"]==sha("history_text.py")
            and not text_audit["executed_original_code"] and not text_audit["device_access"],
            "document inventory")
    paths=records["results/card_paths"]
    require(paths["distinct_images"]==4 and len(paths["nodes"])==6 and paths["missing_receipt_detected"]
            and paths["two_paths"] and paths["content_equal"] and not paths["production_admission"]
            and paths["active_digest"]==records["weights/card_generations"]["receipt"]["versions"][2],
            "history vs weights")
    import dialogue_release
    sealed=dialogue_release.recover(HERE/"results/sgd")
    require(sealed["rows"]==42297 and sealed["calls"]==229865 and not sealed["labels_for_prediction"]
            and all(sha(k)==v for k,v in sealed["pins"].items()),"dialogue predictions")
    jt=records["results/card_journal"]
    require(jt["source"]==sha("card_journal.py") and len(jt["observations"])==4 and
            all(a["malformed_rejected"]==3 and not a["service_actions"] and
                [r["first_retry_status"] for r in a["replays"]]==[1,0] and
                all(r["committed"]==58 and r["conflicts"]==3 for r in a["replays"])
                for a in jt["observations"].values()),"reopened retry")
    record=records["history_records"]
    require(record["objects_checked"]==3216 and record["bytes"]==64855276 and
            record["scanner_sha256"]==sha("history_records.py") and
            record["text_sha256"]==sha("history_text.json"),"machine snapshot")
    newsource=records["results/dialogue_score"]
    require(not newsource["gate"]["passed"] and not records["dialogue_recheck"]["joint_gate"] and
            newsource["pins"]["predictions_sha256"]==sealed["sha256"] and
            newsource["pins"]["scorer_sha256"]==sha("dialogue_score.py") and
            newsource["gate"]["seven"]["paired"]["gains"]==212 and
            newsource["gate"]["sixty_four"]["paired"]["losses"]==23,"new source demotion")
    field=records["weights/transition64"]
    require(field["sha256"]==sha256(json.dumps(field["values"],separators=(",",":")).encode()).hexdigest()
            ==records["results/dialogue_post"]["field"] and field["source"]==sealed["sha256"] and
            records["results/dialogue_post"]["first_updated"]["gains"]==205 and
            not records["results/dialogue_post"]["default_promotion"],"local regression")
    require(records["card_temporal"]["all_exact"] and records["card_temporal"]["orders"]==1024 and
            records["card_recovery"]["lineage"]["alternative_parent_reason"]=="lineage collision",
            "draft failure reproducer")
    import dialogue_dev_release
    lex=dialogue_dev_release.recover(HERE/"results/dev_lex")
    memory=dialogue_dev_release.recover(HERE/"results/dev_memory")
    require(lex["rows"]==memory["rows"]==24363 and memory["calls"]==389808 and
            lex["calls"]==154997 and memory["base"]==lex["sha256"] and
            memory["source"]==sha("dialogue_memory.py") and
            all(sha(k)==v for k,v in lex["pins"].items()) and not memory["service_execution"],
            "dev sealed replay")
    logged=records["results/card_comparison"]
    require(all(sha(k)==v for k,v in logged["sources"].items()),"draft implementation")
    rt=logged["results"]
    require(len(rt)==4 and len({x["trajectory"] for x in rt.values()})==1 and
            len({x["latent_symbols"] for x in rt.values()})==1 and
            all(r["edits"]==14 and r["prior_exact"]==28 and r["child_exact"]==r["sql_reopened"]==56
                and r["conflict_rejected"]==1 and r["restart_bytes"]==163 and r["resumed"]==28 and
                r["candidate"]==records["weights/card_generations"]["receipt"]["versions"][2] and
                not r["service_calls"] and not r["production_admission"] for r in rt.values()) and
            rt["linux_qt"]["qt_reopened"]==56 and rt["linux_with_android_sqlite"]["backend"]=="android",
            "bilingual exact replay")
    require(records["sgd_protocol"]["script_sha256"]==sha("sgd_protocol.py") and
            records["sgd_protocol"]["metadata_sha256"]==sha("sgd_tree.json"),"dialogue protocol")
    require(records["slot_channel"]["code_sha256"]==sha("slot_channel.py") and
            records["slot_channel"]["parsed"]["both"]==65 and
            records["slot_channel"]["parsed"]["total"]==13084,"field collisions")
    probe=records["results/reader_blind"]
    require(probe["cases"]==sha("weights/independent_reader_cases.json") and
            not probe["admit_service"],"case inventory")
    for mod,n,v in (("second_reader",17,3),("controlled_reader",9,0),
                    ("controlled_slots",15,0),("controlled_checked",15,0)):
        u=probe[mod]
        require(u["reader"]==sha(mod+".py") and len(u["correct"])==n and
                len(u["accepted_veto"])==v and
                sorted(x for a in u.values() if isinstance(a,list) for x in a)==list(range(1,62)),
                "reader challenge")
    tr = records["results/transfer"]
    blind = records["results/blind"]
    require(sha("results/blind.json") == tr["blind_sha256"] and
            sha("unseen.py") == tr["runner_sha256"] and tr["exact_pixel_overlap_rows"] == 0 and
            tr["scores"]["child_dense"]["correct"] == 3422 and tr["scores"]["edges"]["correct"] == 3428
            and blind["predictions"]["child_dense"] == blind["predictions"]["spatial_control"]
            and len(set(blind["accept"])) == tr["selective"]["accepted"] == 1954
            and tr["selective"]["errors"] == 18, "second cohort")
    theta = records["theta_edit_results"]
    require(all(r["stage_errors"][-1] == 0 for r in theta["rows"]) and
            all(not r["coarse_accepted"] and r["fine_accepted"] and r["fine_replay"] == r["exact"]
                for r in theta["boundary_stress"]["cases"]), "theta")
    meta = records["meta_hia"]["revised_endpoint_probe"]["withheld"]
    require(meta["learned"]["successes"] == meta["fixed_quadratic"]["successes"] == 432 and
            meta["learned"]["calibration_observations"] == 2632, "policy")
    for name, target in (("panel_trial",68), ("panel_edited",108)):
        panel = records[name]
        require(len(panel["trials"]) == panel["dispatched"] == 120 and not panel["physical_devices"] and
                sum(t["sent"] == t["expected"] for t in panel["trials"]) == target, "UI")
    seq = records["sequence"]["results"]["32"]
    require(seq["correct"]["child"] == 0 and seq["correct"]["oracle_vision"] == seq["total"] == 56,
            "long-chain failure")
    # Differentiate invocation counts, closed-grammar accuracy and preservation.
    sizes = {"01": "0.1B", "05": "0.5B", "1": "1B"}
    grades = records["results/large/grades"]
    for tag, size in sizes.items():
        d = records["results/large/drift" + tag]
        p = records["results/large/pilot" + tag]
        l = records["results/large/lanes" + tag]
        require(p["size"] == d["size"] == size and l["addresses"] == 512 and
                p["package"]["sha256"] == sha("results/large/child_" + size + ".npz") and
                l["logits"] == 8192 and l["restored"] and l["negative_control"] and
                all(r["guarded_state_equal"] and r["guarded_drift_max"] == 0 and
                    r["resume_guarded_state_equal"] and not r["resume_weights_only_state_equal"]
                    and r["drift_nonzero"] > 0 for r in d["groups"]) and
                sum(r["vectors"] for r in d["groups"]) == 881 and
                grades[size]["reset"]["exact"] == 20910 and
                grades[size]["continuous"]["exact"] == 128, "renewal " + size)
    pizza=records["results/large/pizza_dense01"]
    seal=records["results/large/pizza/pizza_test_seal"]
    require(pizza["seal"] == sha("results/large/pizza/pizza_test_seal.json") and
            pizza["package"]["sha256"] == sha("results/large/scope_0.1B.npz") and
            pizza["reset"] == pizza["predictions"] == seal["arms"]["scope"]["outputs"] ==
            seal["arms"]["hia"]["outputs"] and pizza["trajectories"] == 1357 and
            pizza["events"] == 19422 and pizza["changed_scalars"] == 16384 and
            pizza["scan_restored"] and pizza["parent_restored"], "semantic transfer")
    return dict(files=len(tracked), json=len(records), local_links=links,
                parent_tensors_excluding_smoke=total, production_admission=False)


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
