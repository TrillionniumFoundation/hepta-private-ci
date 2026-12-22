"""Bind accepted top8 thetaF to complete common-objective evidence and actual bytes."""
from fractions import Fraction as F
import hashlib
import io
import math
from pathlib import Path
import zipfile
SEED = "e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
ROOT_ACCEPTANCE = "d3e44e4fe86ad0211bebcfa7b06c89596e0dff81a944049cfd09a9a0d1f59d08"
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
TRAIN = ("P06_02", "P09_01", "P14_03", "P08_25",
         "P15_11", "P16_02", "P12_05", "P22_105")

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pair(value):
    return [str(value.numerator), str(value.denominator)]

def fraction(value):
    need(type(value) is list and len(value) == 2
         and all(type(v) is str and len(v) <= 4096 for v in value), "bounded original rational")
    a, b = map(int, value)
    need(b > 0 and str(a) == value[0] and str(b) == value[1], "canonical rational tokens")
    return F(a, b)

def identity(record):
    return {key: record[key] for key in ("bytes", "sha256")}

def admit(spec, runtime, modules):
    check, read = runtime.check, runtime.read_pin
    qualified_raw = read(spec["qualified_seed"])
    qualified = runtime.parse(qualified_raw)
    need(qualified["schema"] == "common-theta-qualified-record.v1"
         and qualified["thetaF_checkpoint_sha256"] == SEED
         and qualified["original_theta0_sha256"] == ORIGIN, "actual common seed and original origin")
    evidence = {}
    need(set(spec["seed_evidence"]) == set(qualified["evidence"]), "all ten original evidence roles")
    for role, declared in qualified["evidence"].items():
        check()
        pinned = spec["seed_evidence"][role]
        need(identity(pinned) == identity(declared), "complete source pin: " + role)
        evidence[role] = runtime.parse(read(pinned))
    acceptance = evidence["root_acceptance"]
    need(spec["seed_evidence"]["root_acceptance"]["sha256"] == ROOT_ACCEPTANCE
         and acceptance["status"] == "ACCEPTED_TRAINING_COMMON_FEASIBLE_THETA_F"
         and acceptance["thetaF"]["sha256"] == SEED
         and acceptance["original_theta0_sha256"] == ORIGIN
         and acceptance["original_quality_rows_passed"] == 96
         and acceptance["original_quality_rows_required"] == 96
         and fraction(acceptance["H"]) == fraction(acceptance["S"]) == 0,
         "received complete ROOT acceptance, never a partial restoration point")
    endpoint = evidence["independent_quality"]
    original_floors = evidence["original_kappa"]
    assessment_raw = read(spec["seed_assessment"])
    assessment = runtime.parse(assessment_raw)
    need(identity(spec["seed_assessment"]) == identity(qualified["source_assessment"]),
         "same full assessment bound in normalized seed")
    producer_manifest = runtime.parse(read(spec["seed_manifest"]))
    need(identity(spec["seed_manifest"]) == identity(qualified["producer_manifest"]),
         "same complete producer manifest")
    manifest_files = {row["name"]: row for row in producer_manifest["files"]}
    need(len(manifest_files) == len(producer_manifest["files"]), "unique producer artifact names")
    for item in [spec["seed_checkpoint"], spec["seed_layout"], spec["seed_assessment"], *spec["seed_archives"]]:
        need(item["name"] in manifest_files and identity(item) == identity(manifest_files[item["name"]]),
             "all seed data are complete producer manifest members")
    floors = original_floors["floors"]
    need(original_floors["threshold_changes"] is False
         and tuple(original_floors["context_ids"]) == TRAIN
         and original_floors["mapping_sha256"] ==
         "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5"
         and len(floors) == 8 and all(len(row) == 4 for row in floors), "original 32 floors")
    need(len(qualified["quality_rows"]) == len(endpoint["quality"]["rows"]) == 96,
         "entire quality records")
    for ordinal, row in enumerate(qualified["quality_rows"]):
        check()
        law, context, mode = LAWS[ordinal//32], (ordinal%32)//4, ordinal%4
        source = endpoint["quality"]["rows"][ordinal]
        score = assessment["laws"][law]["quality"][4*context+mode]
        need((row["law"], row["context"], row["mode"]) == (law, context, mode)
             and (source["law"], source["context"], source["modality"]) == (law, context, mode)
             and (score["context"], score["modality"]) == (context, mode)
             and row["quality"] == source["quality"] == score["expected"]
             and row["kappa"] == source["kappa"] == score["floor"] == floors[context][mode],
             "all original source-field quality and floor identities")
        q, k = fraction(row["quality"]), fraction(row["kappa"])
        need(0 <= k <= q <= 1 and (mode != 0 or q == k == 1),
             "all original 96 inequalities and exact text")
    need(endpoint["quality"]["all_laws_available"]
         and endpoint["quality"]["all96_original_kappa_pass"]
         and not assessment["domain_failures"] and not assessment["incomplete_paths"]
         and all(assessment["laws"][law]["available"]
                 and all(p["available"] for p in assessment["laws"][law]["profiles"].values())
                 for law in LAWS), "complete all-law/profile/domain seed")
    need(all(row["all19_actual_text_bytes_equal"] and row["all73_actual_text_qualities_one"]
             and row["all_five_actions"] and not row["domain_failures"]
             and not row["incomplete_paths"] for row in endpoint["structure"]["contexts"]),
         "actual complete outputs, text, and original actions")
    received = evidence["independent_result"]
    need(received["checks"] == 10502 and received["checked_quality_rows"] == 288
         and received["accepted_common_feasible_label"] == "lambda_1"
         and received["candidates"][0]["passed"] == 96
         and received["candidates"][0]["all_complete_cold_pairs"] is True,
         "normal complete independent data receiver")
    cold = evidence["complete_cold_seed"]
    need(cold["status"] == "COMPLETE_THREE_JOINT_F64_ENDPOINT_COLD_RECONSTRUCTIONS" and cold["fixed_menu_completed"] is True
         and cold["all_three_complete_checkpoints_reloaded"] is True
         and cold["all24_complete_archives_byte_identical"] is True
         and cold["all3_entire_endpoint_records_byte_identical"] is True
         and cold["all3_entire_rational_assessments_byte_identical"] is True,
         "entire actual cold reconstruction")
    cold_seed = cold["cold_comparisons"][0]
    need(cold_seed["label"] == "lambda_1"
         and cold_seed["all_complete_producer_bytes_equal"] is True
         and cold_seed["all_original_96_kappa_pass"] is True
         and identity(cold_seed["full_assessment"]) == identity(spec["seed_assessment"])
         and identity(cold_seed["full_endpoint"]) == identity(spec["seed_evidence"]["independent_quality"])
         and len(cold_seed["all8_complete_archives"]) == len(spec["seed_archives"]) == 8,
         "cold lambda_1 source-field binding")
    seed_raw, origin_raw = read(spec["seed_checkpoint"]), read(spec["original_theta0"])
    layout = runtime.parse(read(spec["seed_layout"]))
    need(sha(seed_raw) == SEED and sha(origin_raw) == ORIGIN
         and len(seed_raw) == len(origin_raw) == 3308492
         and layout == evidence["layout"] and layout["sha256"] == SEED,
         "complete original and common seed bytes")
    norm, step = modules["anchored_norm_matrix"], modules["shared_ndu_step"]
    norm.validate_protected_layout(layout)
    for first, last, name in norm.PROTECTED_RANGES:
        need(seed_raw[4*first:4*last] == origin_raw[4*first:4*last],
             "all original protected words including signed zeros: " + name)
    exact_edit = step.exact_parameter_edit(origin_raw, seed_raw)
    squared = F(int(exact_edit["squared_edit_units_2pow_minus298"]), 1 << 298)
    need(0 <= squared <= F(1, 64)
         and pair(squared) == acceptance["actual_total_L2_squared"]
         == qualified["actual_original_radius_squared"] == endpoint["edit"]["actual_L2_squared"]
         == received["candidates"][0]["actual_L2_squared"],
         "fresh original-radius recomputation and saved norm identities")
    numerator, denominator = squared.numerator << 20, squared.denominator
    lower = math.isqrt(numerator // denominator)
    ceiling = lower if lower*lower*denominator == numerator else lower+1
    radius = evidence["radius_plan"]
    need(radius["seed_sha256"] == SEED and radius["original_theta0_sha256"] == ORIGIN
         and radius["accepted_norm_squared"] == pair(squared)
         and radius["ceil_1024_times_norm"] == ceiling
         and radius["rho_numerator"] == 127-ceiling and radius["rho_denominator"] == 1024,
         "same exact nominal radius plan")
    if ceiling >= 127:
        raise ValueError("METHOD_HAS_NO_POSITIVE_NOMINAL_ALLOWANCE")
    bank_raw = read(spec["bank_manifest"])
    need(identity(spec["bank_manifest"]) == identity(qualified["evidence"]["train_manifest"])
         and sha(bank_raw) == "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c",
         "same immutable bank")
    packets, bank_files, bank_report = modules["worker_helpers"].load_bank(
        Path(spec["bank_root"]), sha(bank_raw), modules["neural_media_codecs"],
        modules["torch"], "train")
    runtime.input_bytes += bank_report["derived_input_bytes"]
    runtime.read_calls += 1 + len(bank_files)
    need(runtime.input_bytes <= runtime.budget["total_input_bytes"], "helper reads charged to total I/O cap")
    runtime.progress["helper_bank_read_work"] = dict(
        whole_files=1+len(bank_files), bytes=bank_report["derived_input_bytes"],
        hash_verified_by_pinned_helper_and_read_again_by_runtime=True)
    need(tuple(p["video_id"] for p in packets) == TRAIN and bank_report["eval_count"] == 0,
         "fixed training split only")
    for record in bank_files.values():
        runtime.read_pin(dict(record, path=str(Path(spec["bank_root"])/record["name"])))
    runtime.json("BANK_TRAIN.json", dict(summary=bank_report, identities=bank_files))
    anchors = []
    for context, declared in enumerate(spec["seed_archives"]):
        check()
        observed = cold_seed["all8_complete_archives"][context]
        need(observed["context"] == context and observed["whole_bytes_equal"] is True
             and identity(declared) == identity(observed["archive"])
             and declared["name"] == observed["archive"]["name"],
             "all eight whole cold-verified archive pins")
        raw = read(declared)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            need(len(archive.infolist()) == 78 and
                 sum(x.file_size for x in archive.infolist()) <= 2 << 20,
                 "bounded original archive")
            record = runtime.parse(archive.read("TREE.json"))
        leaf_quality = [[record["payloads"][i]["quality"] for i in leaf["payload_ids"]]
                        for leaf in record["leaves"]]
        leaf_receipt = dict(
            archive_name=declared["name"], archive_bytes=len(raw), archive_sha256=sha(raw),
            checkpoint_sha256=SEED, video_id=TRAIN[context],
            media_quality_independently_redecoded=True,
            quality_evidence_kind="complete_pinned_cold_reexecution_and_ROOT_exact_receiver",
            new_independent_codec_reexecution_here=False,
            leaf_probabilities={law: assessment["laws"][law]["leaf_probabilities"][context]
                                for law in ("continuous_q", "legacy_hamilton16")},
            leaf_quality=leaf_quality)
        anchors.append(modules["joint_ndu_bundle"].admit_archive_context(
            raw, declared, packets[context], leaf_receipt, context, SEED))
    roots, children = {}, {}
    for context, anchor in enumerate(anchors):
        roots.setdefault(anchor["root"], []).append(context)
        for branch, key in enumerate(anchor["child_keys"]):
            children.setdefault(key, []).extend(
                [[context, leaf] for leaf in range(1+9*branch, 10+9*branch)])
    need(list(roots.values()) == [[i] for i in range(8)]
         and list(roots.values()) == endpoint["structure"]["after_root_context_classes"]
         and list(children.values()) == endpoint["structure"]["after_global_child_members"],
         "complete current public partition, no prior-anchor aliases")
    bound = modules["collect_common_objectives"].bind_common_seed(
        qualified_raw, spec["qualified_seed"], [p for row in floors for p in row])
    need(bound.checkpoint_sha256 == SEED and bound.norm_squared == squared,
         "unchanged collector consumes fully bound seed")
    runtime.json("SEED_ADMISSION.json", dict(
        schema="common-theta-seed-admission.v1", seed_sha256=SEED,
        original_theta0_sha256=ORIGIN, original_quality_rows=96,
        actual_norm_squared=pair(squared), rho_numerator=127-ceiling,
        complete_original_parameter_edit=exact_edit, archive_count=8,
        new_seed_model_calls=0, bank_decodes_counted_by_outer_wrapper=True,
        new_archive_admission_codec_calls=0, fresh_parameter_words_checked=827123,
        joint_archive_admission_complete=True, qualified_seed=spec["qualified_seed"],
        independent_algorithm_reproof=False))
    return dict(seed_raw=seed_raw, origin_raw=origin_raw, layout=layout, floors=floors,
                qualified_raw=qualified_raw, assessment=assessment, endpoint=endpoint,
                packets=packets, anchors=anchors, rho_numerator=127-ceiling)
