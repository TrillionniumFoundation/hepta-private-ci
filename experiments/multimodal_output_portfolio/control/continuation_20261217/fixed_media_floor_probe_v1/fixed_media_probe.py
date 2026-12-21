#!/usr/bin/env python3
"""Saved-data STOP and fixed-media floor-policy quality bounds; no model/solver."""
import sys
import time
BOOT_WALL, BOOT_CPU = time.monotonic(), time.process_time()

import argparse
import hashlib
import json
from pathlib import Path
import re
import resource
import signal
import traceback
from fractions import Fraction as F

SCHEMA = "fixed-media-floor-probe.v1"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
HALF = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
HISTORICAL_FLOOR = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
VIDEOS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
POINTS = (("theta0", ORIGIN, "trees/baseline/train"),
          ("accepted_half", HALF, "trees/lambda_1_2/train"))
ROLES = ("rational", "result", "root_reception", "receiver_manifest", "original_floors")
OUTPUT_DIRECTORY = "fixed_media_floor_probe_v1"
FILE_CAP, READ_CAP, OUTPUT_CAP = 4 * 1024**2, 16 * 1024**2, 8 * 1024**2
WORK_CPU, WORK_WALL, TOTAL_CPU, TOTAL_WALL = 8.0, 12.0, 10.0, 18.0
PUBLISH = False
READ_BYTES = OUTPUT_BYTES = 0
WORK = {name: 0 for name in (
    "checks", "input_reads", "postimage_files", "selected_archives",
    "leaf_quality_cells", "kappa_admission_rows", "cases_generated",
    "cases_verified", "stop_comparisons", "chance_averages", "B_evaluations",
    "node_certificates", "chance_identity_checks", "local_dot_products",
    "leaf_mass_products", "leaf_dot_products", "variable_rational_products")}
EXPECTED = {
    "postimage_files": 7, "selected_archives": 16, "leaf_quality_cells": 4672,
    "kappa_admission_rows": 192, "cases_generated": 64, "cases_verified": 64,
    "stop_comparisons": 64, "chance_averages": 2304, "B_evaluations": 576,
    "node_certificates": 576, "chance_identity_checks": 2304,
    "local_dot_products": 2880, "leaf_mass_products": 4608,
    "leaf_dot_products": 4672, "variable_rational_products": 12160}
INT_TEXT = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")


class Limited(RuntimeError):
    pass


def check():
    cpu, wall = time.process_time() - BOOT_CPU, time.monotonic() - BOOT_WALL
    if cpu > (TOTAL_CPU if PUBLISH else WORK_CPU):
        raise Limited("total publication CPU" if PUBLISH else "fixed work CPU")
    if wall > (TOTAL_WALL if PUBLISH else WORK_WALL):
        raise Limited("total publication wall" if PUBLISH else "fixed work wall")
    if not PUBLISH and (WORK["checks"] > 200000 or WORK["variable_rational_products"] > 12160):
        raise Limited("fixed exact-arithmetic work cap")


def need(condition, message):
    check()
    WORK["checks"] += 1
    if not condition:
        raise ValueError(message)


def bounded(value):
    need(type(value) is F and value.numerator.bit_length() <= 16384
         and value.denominator.bit_length() <= 16384, "intermediate rational bit cap")
    return value


def rat(value):
    need(type(value) is list and len(value) == 2, "rational pair")
    need(all(type(s) is str and len(s) <= 1235 and INT_TEXT.fullmatch(s) for s in value),
         "canonical bounded integer strings")
    n, d = int(value[0]), int(value[1])
    need(d > 0 and n.bit_length() <= 4096 and d.bit_length() <= 4096, "input rational bit cap")
    answer = F(n, d)
    need([str(answer.numerator), str(answer.denominator)] == value, "reduced rational")
    return answer


def pair(value):
    bounded(value)
    return [str(value.numerator), str(value.denominator)]


def add(a, b):
    return bounded(a + b)


def total(values):
    answer = F(0)
    for value in values:
        answer = add(answer, value)
    return answer


def scale(value, numerator, denominator=1):
    return bounded(F(value.numerator * numerator, value.denominator * denominator))


def product(a, b, category):
    WORK["variable_rational_products"] += 1
    WORK[category] += 1
    return bounded(a * b)


def average(a, b):
    WORK["chance_averages"] += 1
    return scale(add(a, b), 1, 2)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}


def duplicate_free(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=duplicate_free,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def raw_read(path, expected=None, cap=FILE_CAP):
    global READ_BYTES
    check()
    need(path.is_absolute() and not path.is_symlink() and path.resolve(strict=True) == path,
         "literal regular input path")
    need(path.is_file() and path.stat().st_size <= cap, "bounded regular file")
    raw = path.read_bytes()
    READ_BYTES += len(raw)
    WORK["input_reads"] += 1
    need(len(raw) <= cap and READ_BYTES <= READ_CAP, "complete-read byte budget")
    if expected is not None:
        actual = identity(raw)
        need(all(actual[key] == expected[key] for key in ("bytes", "sha256", "git_blob")),
             "full input bytes/SHA256/Git identity")
    return raw


def file_table(rows):
    need(type(rows) is list, "file table")
    answer = {}
    for row in rows:
        name = row["name"]
        need(type(name) is str and name not in answer, "unique report name")
        answer[name] = row
    return answer


def same_pin(row, declared):
    need(row["bytes"] == declared["bytes"] and row["sha256"] == declared["sha256"],
         "manifest bytes/SHA256 link")


def admit(spec, reports):
    r, result, root, manifest, floors = (reports[role] for role in ROLES)
    need(r["schema"] == "anchored-feedback-restoration-full-rational-reception.v1"
         and r["normal"] is True, "normal independent rational report")
    need(result["schema"] == "phase-I-anchored-three-endpoint-independent-data-reception.v1"
         and result["normal"] is True and result["independent_checks"] == 30126092,
         "complete original independent reception")
    need(result["historically_retained_label"] == result["selected_restoration_label"] == "lambda_1_2"
         and result["thetaF_label"] is None and result["restoration_status"] == "PARTIAL_RESTORATION",
         "accepted partial is not thetaF")
    need(root["schema"] == "ROOT-anchored-round1-independent-reception-accepted.v1"
         and root["normal"] is True and root["ROOT_checks"] == 1760
         and root["independent_receiver_checks"] == 30126092, "ROOT original complete acceptance")
    need(root["selected_checkpoint_sha256"] == HALF and root["selected_label"] == "lambda_1_2"
         and root["thetaF"] is None and root["receiver_job"] == "1a29752be77-d253-29ad"
         and root["full_original_receiver_reports_received"] is True
         and root["independent_actual_outcome_accepted"] is True,
         "fixed accepted half identity and reception")
    need(root["original_kappa_and_original_theta0_norm_origin_unchanged"] is True,
         "original scientific thresholds and origin retained")
    need(result["scope"]["all_media_decoded_and_scored_independently"] is True
         and result["scope"]["historical_anchor_media_independently_redecoded"] is True,
         "media already independently decoded; this task does not decode")
    need(manifest["schema"] == "bounded-anchored-data-reception-publication.v1"
         and manifest["normal"] is True and manifest["publication_complete"] is True,
         "complete receiver manifest")
    mt, rt, dt = (file_table(rows) for rows in
                  (manifest["files"], root["receiver_original_files"], result["complete_detail_reports"]))
    for role, original_name in (("rational", "RATIONAL_AND_QUALITY.json"), ("result", "RESULT.json")):
        same_pin(mt[original_name], spec["dependencies"][role])
        same_pin(rt[original_name], spec["dependencies"][role])
        need(rt[original_name]["git_blob"] == spec["dependencies"][role]["git_blob"], "ROOT immutable link")
    same_pin(dt["RATIONAL_AND_QUALITY.json"], spec["dependencies"]["rational"])
    same_pin(rt["MANIFEST.json"], spec["dependencies"]["receiver_manifest"])
    need(rt["MANIFEST.json"]["git_blob"] == spec["dependencies"]["receiver_manifest"]["git_blob"],
         "actual MANIFEST filename retained")
    need(floors["schema"] == "hepta.memory-consistent-next-training.fixed-law-floors.v1"
         and floors["checkpoint_sha256"] == HISTORICAL_FLOOR and len(floors["rows"]) == 8,
         "historical original32 floor source")
    kappa = []
    for context, row in enumerate(floors["rows"]):
        need(row["video_id"] == VIDEOS[context] and row["all_canonical_leaf_count"] == 73
             and row["positive_count_leaves"] == 73 and row["law_denominator"] == 1024,
             "original floor context identity")
        need(len(row["policy_law_quality_floor"]) == 4, "four original modality floors")
        kappa.append([rat(value) for value in row["policy_law_quality_floor"]])
        need(all(F(0) <= value <= F(1) for value in kappa[-1]), "original floor range")
    need(r["baseline_quality"]["all_laws_available"] is True
         and r["baseline_quality"]["quality_anchor_is_original_theta0"] is True,
         "theta0 three-law source available")
    half = r["classifications"]["1"]
    need(half["index"] == 1 and half["checkpoint_sha256"] == HALF
         and half["all_actions_supported"] is True
         and half["original_structural_complete"] is True
         and half["original_domain_valid"] is True and half["text_target_bytes_equal"] is True,
         "half actual original five-action and structural gates")
    actual = {}
    for point, rows in (("theta0", r["baseline_quality"]["rows"]), ("accepted_half", half["rows"])):
        need(len(rows) == 96, "all original three-law coordinates retained")
        seen = set()
        for row in rows:
            coordinate = (row["law"], row["context"], row["modality"])
            need(coordinate[0] in LAWS and type(coordinate[1]) is int and 0 <= coordinate[1] < 8
                 and type(coordinate[2]) is int and 0 <= coordinate[2] < 4 and coordinate not in seen,
                 "unique original quality coordinate")
            seen.add(coordinate)
            law, context, modality = coordinate
            need(row["available"] is True, "fixed saved coordinate available")
            saved_kappa = rat(row["kappa"] if point == "theta0" else row["original_kappa"])
            value = rat(row["quality"] if point == "theta0" else row["actual_quality"])
            margin = rat(row["kappa_margin"] if point == "theta0" else row["original_kappa_margin"])
            need(saved_kappa == kappa[context][modality] and F(0) <= value <= F(1)
                 and margin == value - saved_kappa
                 and row["original_kappa_pass"] is (value >= saved_kappa),
                 "unchanged original32 floors and independent saved quality")
            actual[(point, context, modality, law)] = {
                "quality": pair(value), "kappa_margin": pair(margin),
                "original_kappa_pass": row["original_kappa_pass"]}
            WORK["kappa_admission_rows"] += 1
        need(seen == {(law, c, m) for law in LAWS for c in range(8) for m in range(4)},
             "full fixed96 admission mapping")
    all_leaves = r["complete_leaf_inputs"]
    need(type(all_leaves) is list and len(all_leaves) == 40, "original full40 leaf-source table")
    by_name = {}
    for row in all_leaves:
        need(row["archive_name"] not in by_name, "unique archive identity")
        by_name[row["archive_name"]] = row
    need(len(spec["selected_archives"]) == 16, "fixed16 selected saved archives")
    selected, cursor = {}, 0
    for point, checkpoint, prefix in POINTS:
        for context, video in enumerate(VIDEOS):
            name = f"{prefix}/{context:02d}.zip"
            row, declared = by_name[name], spec["selected_archives"][cursor]
            cursor += 1
            expected = {key: row[key] for key in
                        ("archive_name", "archive_bytes", "archive_sha256", "checkpoint_sha256", "video_id")}
            need(declared == dict(expected, point=point, context=context)
                 and row["checkpoint_sha256"] == checkpoint and row["video_id"] == video,
                 "fixed selected archive full identity")
            need(row["leaf_order"] == "original physical catalog indices0..72"
                 and row["media_quality_independently_redecoded"] is True
                 and set(row["leaf_probabilities"]) == set(LAWS)
                 and all(row["leaf_probabilities"][law] is not None for law in LAWS),
                 "unchanged physical indices and available original laws")
            need(len(row["leaf_quality"]) == 73, "all73 saved physical leaves")
            values = []
            for leaf in row["leaf_quality"]:
                need(type(leaf) is list and len(leaf) == 4, "four independent modality qualities")
                values.append([rat(value) for value in leaf])
                need(all(F(0) <= value <= F(1) for value in values[-1]), "saved quality range")
                WORK["leaf_quality_cells"] += 4
            selected[(point, context)] = (values, declared)
            WORK["selected_archives"] += 1
    return kappa, actual, selected


def bound_node(actor_index, values):
    need(len(values) == 5, "fixed five-action bound")
    maximum = max(values)
    ties = [i for i, value in enumerate(values) if value == maximum]
    winner = ties[0]
    probability = [F(12 if i == winner else 1, 16) for i in range(5)]
    upper = scale(add(total(values), scale(maximum, 11)), 1, 16)
    WORK["B_evaluations"] += 1
    return {"physical_actor_index": actor_index, "action_values": [pair(v) for v in values],
            "maximum": pair(maximum), "maximizer_indices": ties,
            "witness_winner": winner, "witness_probabilities": [pair(v) for v in probability],
            "upper": pair(upper)}


def derive_case(point, context, modality, qualities, archive, kappa, actual):
    z = [row[modality] for row in qualities]
    children = []
    for branch in range(8):
        values = [average(z[2 + 9 * branch + 2 * action],
                          z[3 + 9 * branch + 2 * action]) for action in range(4)]
        values.append(z[1 + 9 * branch])
        children.append(bound_node(branch + 1, values))
    child_upper = [rat(node["upper"]) for node in children]
    root_values = [average(child_upper[2 * action], child_upper[2 * action + 1]) for action in range(4)]
    root_values.append(z[0])
    root = bound_node(0, root_values)
    bound = rat(root["upper"])
    WORK["cases_generated"] += 1
    WORK["stop_comparisons"] += 1
    return {"point": point, "checkpoint_sha256": dict((p, cp) for p, cp, _ in POINTS)[point],
            "context": context, "video_id": VIDEOS[context], "modality": modality,
            "scalarization": [int(m == modality) for m in range(4)], "leaf_source": archive,
            "kappa": pair(kappa), "root_STOP_quality": pair(z[0]),
            "root_STOP_margin": pair(z[0] - kappa), "root_STOP_meets_scalar_kappa": z[0] >= kappa,
            "root_STOP_is_floor_feasible_policy": False,
            "children": children, "root": root, "fixed_media_floor_upper": pair(bound),
            "upper_margin": pair(bound - kappa),
            "disposition": "FIXED_MEDIA_EXCLUDED" if bound < kappa else "NOT_EXCLUDED_ONLY",
            "existing_actual_three_law_quality": {law: actual[(point, context, modality, law)] for law in LAWS}}


def check_case(record, qualities, kappa, point, context, modality, archive):
    """Independent dual/witness and flat physical paths; does not call bound_node."""
    checkpoint = dict((p, cp) for p, cp, _ in POINTS)[point]
    need(record["point"] == point and record["context"] == context
         and record["modality"] == modality and record["video_id"] == VIDEOS[context]
         and record["checkpoint_sha256"] == checkpoint and record["leaf_source"] == archive
         and record["scalarization"] == [int(m == modality) for m in range(4)],
         "independent complete case identity and fixed coordinate scalarization")
    z = [row[modality] for row in qualities]
    need(rat(record["kappa"]) == kappa and rat(record["root_STOP_quality"]) == z[0]
         and rat(record["root_STOP_margin"]) == z[0] - kappa
         and record["root_STOP_meets_scalar_kappa"] is (z[0] >= kappa)
         and record["root_STOP_is_floor_feasible_policy"] is False, "independent STOP comparison")
    nodes = [record["root"]] + record["children"]
    need(len(nodes) == 9, "nine independent node certificates")
    probabilities, uppers = [], []
    for index, node in enumerate(nodes):
        need(node["physical_actor_index"] == index and len(node["action_values"]) == 5
             and len(node["witness_probabilities"]) == 5, "original actor/action indexing")
        values = [rat(value) for value in node["action_values"]]
        dual, upper = rat(node["maximum"]), rat(node["upper"])
        q = [rat(value) for value in node["witness_probabilities"]]
        need(all(value <= dual for value in values), "five dual inequalities")
        ties = [j for j in range(5) if values[j] == dual]
        need(ties and node["maximizer_indices"] == ties and node["witness_winner"] == min(ties),
             "all ties preserved and smallest-index witness")
        need(total(q) == 1 and all(value >= F(1, 16) for value in q), "local witness floor simplex")
        need(q == [F(12 if j == min(ties) else 1, 16) for j in range(5)],
             "witness remainder assigned only to a true maximum")
        need(scale(upper, 16) == add(total(values), scale(dual, 11)), "dual objective exactly B")
        dot = total(product(q[j], values[j], "local_dot_products") for j in range(5))
        need(dot == upper and F(0) <= upper <= F(1), "local primal and dual match")
        probabilities.append(q)
        uppers.append(upper)
        WORK["node_certificates"] += 1
        if index:
            start = 1 + 9 * (index - 1)
            need(values[4] == z[start], "child STOP leaf")
            for action in range(4):
                first = start + 1 + 2 * action
                need(scale(values[action], 2) == add(z[first], z[first + 1]),
                     "independent child chance identity")
                WORK["chance_identity_checks"] += 1
    root_values = [rat(v) for v in nodes[0]["action_values"]]
    need(root_values[4] == z[0], "root STOP leaf")
    for action in range(4):
        need(scale(root_values[action], 2) == add(uppers[1 + 2 * action], uppers[2 + 2 * action]),
             "independent root chance identity")
        WORK["chance_identity_checks"] += 1
    masses = [probabilities[0][4]]
    for leaf in range(1, 73):
        branch, position = divmod(leaf - 1, 9)
        reach = scale(probabilities[0][branch // 2], 1, 2)
        action = 4 if position == 0 else (position - 1) // 2
        chance = 1 if position == 0 else 2
        mass = scale(product(reach, probabilities[1 + branch][action], "leaf_mass_products"), 1, chance)
        masses.append(mass)
    need(len(masses) == 73 and total(masses) == 1 and all(value > 0 for value in masses),
         "complete independent flat physical leaf law")
    flat = total(product(masses[i], z[i], "leaf_dot_products") for i in range(73))
    upper = rat(record["fixed_media_floor_upper"])
    need(flat == uppers[0] == upper and rat(record["upper_margin"]) == upper - kappa,
         "flat73 expectation equals recursive outer optimum")
    need(record["disposition"] == ("FIXED_MEDIA_EXCLUDED" if upper < kappa else "NOT_EXCLUDED_ONLY"),
         "strict exclusion only; equality does not exclude")
    record["independent_certificate"] = {
        "normal": True, "flat_leaf_masses": [pair(value) for value in masses],
        "flat_expected_quality": pair(flat), "local_primal_dual_equalities": 9,
        "scope": "floor-simplex rectangular fixed-media relaxation only"}
    WORK["cases_verified"] += 1


def alarm(signum, frame):
    raise Limited("external process resource signal " + str(signum))


def lower_limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    new_hard = hard if old_hard == resource.RLIM_INFINITY else min(old_hard, hard)
    new_soft = min(soft, new_hard)
    if old_soft != resource.RLIM_INFINITY:
        new_soft = min(new_soft, old_soft)
    resource.setrlimit(kind, (new_soft, new_hard))


def configure():
    need(sys.implementation.name == "cpython" and (3, 10) <= sys.version_info[:2] < (3, 15)
         and sys.platform.startswith("linux"), "bounded Linux CPython stdlib carrier")
    lower_limit(resource.RLIMIT_AS, 512 * 1024**2, 512 * 1024**2)
    lower_limit(resource.RLIMIT_CPU, 11, 12)
    lower_limit(resource.RLIMIT_FSIZE, FILE_CAP, FILE_CAP)
    signal.signal(signal.SIGXCPU, alarm)
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, TOTAL_WALL - (time.monotonic() - BOOT_WALL)))


def emit(directory, name, obj):
    global OUTPUT_BYTES
    check()
    raw = (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    need(len(raw) <= FILE_CAP and OUTPUT_BYTES + len(raw) <= OUTPUT_CAP, "full report byte caps")
    target = directory / name
    with target.open("xb") as stream:
        stream.write(raw)
    OUTPUT_BYTES += len(raw)
    return dict(identity(raw), name=name)


def main():
    global PUBLISH
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    configure()
    directory = Path.cwd().resolve() / OUTPUT_DIRECTORY
    need(not directory.exists() and not directory.is_symlink(), "exclusive new report directory")
    directory.mkdir(mode=0o700)
    result, intended_exit = None, 1
    input_pin, source_pin, admitted, cases = None, None, [], []
    try:
        input_path = Path(args.input)
        raw_input = raw_read(input_path, cap=65536)
        input_pin = identity(raw_input)
        need(input_pin["sha256"] == args.input_sha256, "frozen INPUT SHA256")
        spec = decode(raw_input)
        need(spec["schema"] == SCHEMA + ".input" and spec["input_root_from"] == "input_parent"
             and spec["output_subdirectory"] == OUTPUT_DIRECTORY
             and spec["execution"]["science_dispatcher"] == "ROOT"
             and spec["fixed_menu"] == {
                 "points": ["theta0", "accepted_half"], "contexts": list(range(8)),
                 "modalities": list(range(4)), "scalarizations": "coordinate vectors only",
                 "STOP_cases": 64, "floor_bound_cases": 64, "chance_averages": 2304,
                 "B_evaluations": 576, "tie_rule": "record all; witness smallest index"},
             "fixed portable input and unaltered menu")
        source_path = Path(__file__).absolute()
        raw_source = raw_read(source_path, spec["source"], cap=65536)
        source_pin = identity(raw_source)
        admitted.extend(((input_path, input_pin), (source_path, source_pin)))
        need(set(spec["dependencies"]) == set(ROLES), "exact five data dependencies")
        input_root, reports = input_path.parent, {}
        for role in ROLES:
            pin = spec["dependencies"][role]
            name = pin["name"]
            need(type(name) is str and name == Path(name).name and name not in ("", ".", ".."),
                 "flat input basename; metadata origin paths are not opened")
            path = input_root / name
            raw = raw_read(path, pin)
            reports[role] = decode(raw)
            admitted.append((path, pin))
        need(len({str(path) for path, _ in admitted}) == 7, "seven distinct source/input/data files")
        kappa, actual, selected = admit(spec, reports)
        for point, _, _ in POINTS:
            for context in range(8):
                qualities, archive = selected[(point, context)]
                for modality in range(4):
                    row = derive_case(point, context, modality, qualities, archive,
                                      kappa[context][modality], actual)
                    check_case(row, qualities, kappa[context][modality], point, context, modality, archive)
                    cases.append(row)
        for path, pin in admitted:
            raw_read(path, pin, cap=65536 if path in (input_path, source_path) else FILE_CAP)
            WORK["postimage_files"] += 1
        for name, value in EXPECTED.items():
            need(WORK[name] == value, "complete fixed work count " + name)
        need(len(cases) == 64, "all64 results retained")
        result = {
            "schema": SCHEMA + ".result", "normal": True,
            "status": "COMPLETE_FIXED_STOP_AND_FLOOR_POLICY_DIAGNOSTIC",
            "input": input_pin, "source": source_pin, "dependencies": spec["dependencies"],
            "cases": cases,
            "excluded_coordinates": [{key: row[key] for key in ("point", "context", "video_id", "modality",
                                      "kappa", "fixed_media_floor_upper", "upper_margin")}
                                     for row in cases if row["disposition"] == "FIXED_MEDIA_EXCLUDED"],
            "work": dict(WORK), "input_bytes_read": READ_BYTES,
            "scope": {"new_model_calls": 0, "new_codec_decodes": 0, "LP_solver_calls": 0,
                      "actual_neural_policy_or_checkpoint_candidates_generated": 0, "NDU_evaluations": 0,
                      "thetaF_established": False, "shared_policy_realizability_proved": False,
                      "unbounded_scalarization_search": False, "heldout_used": False,
                      "fixed_media_scalar_outer_bound_only": True,
                      "existing_actual_scores_inherited_from_normal_independent_receipt": True},
            "interpretation": "B<kappa excludes fixed media under all floor-respecting policies; B>=kappa only fails to exclude. STOP alone violates the required floor simplex."}
        intended_exit = 0
    except Exception as exc:
        result = {"schema": SCHEMA + ".failure", "normal": False,
                  "status": "INCOMPLETE_FIXED_DATA_DIAGNOSTIC",
                  "exception_type": type(exc).__name__, "exception": str(exc),
                  "traceback": traceback.format_exc()[-8192:], "input": input_pin, "source": source_pin,
                  "work": dict(WORK), "input_bytes_read": READ_BYTES,
                  "completed_case_prefix": cases, "expected_cases": 64,
                  "partial_results_not_promoted_to_complete_diagnostic": True}
    PUBLISH = True
    try:
        check()
        result["cpu_seconds_before_publication"] = time.process_time() - BOOT_CPU
        result["wall_seconds_before_publication"] = time.monotonic() - BOOT_WALL
        result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        output = emit(directory, "OUTCOME.json", result)
        emit(directory, "MANIFEST.json", {
            "schema": SCHEMA + ".publication", "normal": result["normal"],
            "publication_complete": True, "process_exit_code": intended_exit,
            "files": [output], "input": input_pin, "source": source_pin,
            "original_failure_not_converted_to_success": True})
        print(json.dumps({"status": result["status"], "normal": result["normal"],
                          "exit_code": intended_exit, "files": 2}, sort_keys=True))
    except Exception as exc:
        print("PUBLICATION_INCOMPLETE " + type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        return 1
    return intended_exit


if __name__ == "__main__":
    raise SystemExit(main())
