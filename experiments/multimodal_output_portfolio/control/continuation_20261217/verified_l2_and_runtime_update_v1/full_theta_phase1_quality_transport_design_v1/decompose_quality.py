"""Exact 288-coordinate decomposition of a completed independent reception.

Data only: no codec, model, VJP, optimizer, NDU inverse or candidate selection.
The input template deliberately requires later ROOT-normal output bindings.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import traceback
from fractions import Fraction as F

LABELS = ("lambda_1", "lambda_1_2", "lambda_1_4")
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
MODES = ("text", "image", "audio", "video")
BASELINE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
RECEIVER_SOURCE_SHA = "0440e7f608faebec90f687469ce541f0850d0e26fd852257e440a73742731e7f"
RECEIVER_INPUT_SHA = "e851252627ae5cb7a9a88e011527f2ef7ed277422d30bc719add2a4499dec3f7"
PRODUCER_MANIFEST_SHA = "b9cabf44dcf218fe8dca6505cc79ed2e938a0fdc2870c7edfa5186170cb175a1"
START_CPU, START_WALL = time.process_time(), time.monotonic()
CHECKS, READ_BYTES, PRODUCTS = 0, 0, 0
READS = {}
INPUT_ROOT = TASK_ROOT = None
ARCHIVE_IDENTITY_SHA = "d845ab96d950d37682698d65a69fee1be08f929166cf9ae40b97368b538d53b7"
WORK = {"trees": 0, "quality_leaves": 0, "probability_vectors": 0, "positions": 0,
        "available": 0, "unavailable": 0, "leaf_visits": 0, "TV_leaf_visits": 0,
        "exact_products": 0, "model_calls": 0, "codec_calls": 0, "VJP_calls": 0,
        "solver_calls": 0, "selection_calls": 0}
FILE_CAP, READ_CAP = 4 << 20, 16 << 20


def budget():
    if (time.process_time()-START_CPU > 10 or time.monotonic()-START_WALL > 20
            or CHECKS > 2000000 or READ_BYTES > READ_CAP or PRODUCTS > 84384):
        raise RuntimeError("fixed exact quality-decomposition work budget exceeded")
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 512 << 20:
        raise RuntimeError("observed memory exceeds512MiB")


def need(ok, message):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0:
        budget()
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def exact(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is str and 1 <= len(x) <= 4096 for x in value), "bounded rational pair")
    n, d = int(value[0]), int(value[1])
    need(str(n) == value[0] and str(d) == value[1] and d > 0, "canonical rational integers")
    result = F(n, d)
    need(pair(result) == value, "reduced exact rational")
    return result


def mul(a, b):
    global PRODUCTS
    PRODUCTS += 1
    WORK["exact_products"] += 1
    if PRODUCTS % 256 == 0:
        budget()
    return a * b


def read_pin(pin, cap=FILE_CAP):
    global READ_BYTES
    need(type(pin) is dict and type(pin["name"]) is str and type(pin["bytes"]) is int
         and 0 <= pin["bytes"] <= cap <= FILE_CAP and type(pin["sha256"]) is str
         and len(pin["sha256"]) == 64, "complete concrete file pin")
    name = pin["name"]
    need(INPUT_ROOT is not None and Path(name).name == name and name not in ("", ".", ".."),
         "one flat input basename, no embedded report path is opened")
    path = INPUT_ROOT / name
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(), "canonical ordinary input")
    a = path.stat()
    need(stat.S_ISREG(a.st_mode) and a.st_size == pin["bytes"], "complete ordinary file")
    with path.open("rb") as handle:
        b = os.fstat(handle.fileno())
        raw = handle.read(cap + 1)
        c = os.fstat(handle.fileno())
    d = path.stat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(a) == stamp(b) == stamp(c) == stamp(d)
         and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "stable full size/SHA identity")
    identity = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
    need(READS.setdefault(name, identity) == identity, "one identity per consumed basename")
    READ_BYTES += len(raw)
    budget()
    return raw


def admit(spec):
    need(spec["schema"] == "fixed-L2-quality-transport-input.v1" and spec["concrete"] is True
         and spec["execution_authority"] == "ROOT-only-reviewed-data-diagnostic", "unbound templates cannot run")
    read_pin(spec["source"], cap=65536)
    need(spec["source"]["name"] == "decompose_quality.py"
         and INPUT_ROOT / spec["source"]["name"] == Path(__file__).resolve(), "this immutable diagnostic source")
    names = {"root_normal": "ROOT_NORMAL.json", "manifest": "RECEIVER_MANIFEST.json",
             "result": "RECEIVER_RESULT.json", "rational": "RATIONAL_AND_QUALITY.json",
             "structure": "STRUCTURE_AND_DECISION.json"}
    need(all(spec["receiver"][role]["name"] == name for role, name in names.items()),
         "exactly five flat explicit receiver input files")
    root = parse(read_pin(spec["receiver"]["root_normal"], cap=65536))
    need(root["normal"] is True, "ROOT accepted the complete independent receiver result")
    inline = spec["receiver"]["terminal_observation_inline"]
    need(type(inline["raw_utf8"]) is str, "full original normal terminal observation, not a path")
    terminal_raw = inline["raw_utf8"].encode("utf-8")
    need(len(terminal_raw) == inline["bytes"] <= 65536 and sha(terminal_raw) == inline["sha256"],
         "complete terminal original byte identity")
    terminal = parse(terminal_raw)
    need(terminal["isError"] is False and terminal["structuredContent"] is None
         and len(terminal["content"]) == 1 and terminal["content"][0]["type"] == "text", "normal terminal envelope")
    state = parse(terminal["content"][0]["text"].encode())
    need(type(spec["receiver"]["job_id"]) is str and state["job_id"] == spec["receiver"]["job_id"]
         and state["exit_code"] == 0 and state["state"] == "succeeded"
         and state["output_complete"] is True and state["output_durable"] is True
         and state["terminal_publication_confirmed"] is True
         and state["timed_out"] is False and state["cancelled"] is False
         and state["automatic_retry"] is False, "one actual normal independent receiver job")
    manifest = parse(read_pin(spec["receiver"]["manifest"], cap=65536))
    need(manifest["schema"] == "bounded-L2-data-reception-publication.v1"
         and manifest["normal"] is True and manifest["publication_complete"] is True
         and manifest["input_sha256"] == RECEIVER_INPUT_SHA, "complete receiver publication")
    files = {row["name"]: row for row in manifest["files"]}
    need(len(files) == len(manifest["files"]) == 6
         and set(files) == {"ADMISSION.json", "PARAMETERS.json", "MEDIA.json",
            "RATIONAL_AND_QUALITY.json", "STRUCTURE_AND_DECISION.json", "RESULT.json"}, "normal receiver menu")
    data = {}
    for role, name in (("result", "RESULT.json"), ("rational", "RATIONAL_AND_QUALITY.json"),
                       ("structure", "STRUCTURE_AND_DECISION.json")):
        pin = spec["receiver"][role]
        need(pin["bytes"] == files[name]["bytes"] and pin["sha256"] == files[name]["sha256"],
             "exact complete independently received file")
        data[role] = parse(read_pin(pin))
    result = data["result"]
    need(result["schema"] == "phase-I-L2-three-endpoint-independent-data-reception.v1"
         and result["normal"] is True and result["input_sha256"] == RECEIVER_INPUT_SHA
         and result["receiver_source"]["sha256"] == RECEIVER_SOURCE_SHA
         and result["scope"]["all_media_decoded_and_scored_independently"] is True
         and result["scope"]["heldout_used_for_reception_or_selection"] is False
         and result["original_manifest"]["sha256"] == PRODUCER_MANIFEST_SHA,
         "independent decoded data and immutable historical provenance")
    for role, name in (("rational", "RATIONAL_AND_QUALITY.json"),
                       ("structure", "STRUCTURE_AND_DECISION.json")):
        need(files[name] in result["complete_detail_reports"] and data[role]["normal"] is True,
             "full detail report bound to normal RESULT")
    archive_identities = spec["archive_identities"]
    need(type(archive_identities) is list and len(archive_identities) == 32
         and sha(canonical(archive_identities)) == ARCHIVE_IDENTITY_SHA,
         "complete immutable tree/checkpoint identity table extracted only as metadata")
    need(data["rational"]["schema"] == "L2-restoration-full-rational-reception.v1"
         and data["structure"]["schema"] == "L2-restoration-structure-and-selection-reception.v1",
         "fixed independent report schemas")
    return data, archive_identities


def tree_inputs(rational, archive_identities):
    raw = rational["complete_leaf_inputs"]
    names = ["trees/baseline/train/%02d.zip" % c for c in range(8)]
    names += ["trees/" + label + "/train/%02d.zip" % c for label in LABELS for c in range(8)]
    need(type(raw) is list and len(raw) == 32 and [row["archive_name"] for row in raw] == names,
         "all32 physical tree vectors in original order")
    trees = {}
    for ordinal, row in enumerate(raw):
        cohort, context = (("baseline", ordinal) if ordinal < 8
                           else (LABELS[(ordinal - 8) // 8], (ordinal - 8) % 8))
        pin = archive_identities[ordinal]
        checkpoint = pin["checkpoint_sha256"]
        need(pin["archive_name"] == row["archive_name"]
             and (cohort != "baseline" or checkpoint == BASELINE_SHA)
             and row["archive_bytes"] == pin["archive_bytes"] and row["archive_sha256"] == pin["archive_sha256"]
             and row["checkpoint_sha256"] == checkpoint and row["video_id"] == IDS[context]
             and row["leaf_order"] == "original physical catalog indices0..72"
             and row["media_quality_independently_redecoded"] is True, "full physical leaf identity")
        need(len(row["leaf_quality"]) == 73 and set(row["leaf_probabilities"]) == set(LAWS),
             "all73 leaf qualities and all3 law positions")
        qualities = []
        for item in row["leaf_quality"]:
            need(len(item) == 4, "all four modality qualities")
            quality = [exact(x) for x in item]
            need(all(0 <= x <= 1 for x in quality), "original decoded quality range")
            qualities.append(quality)
            WORK["quality_leaves"] += 1
        laws = {}
        for law in LAWS:
            values = row["leaf_probabilities"][law]
            if values is None:
                laws[law] = None
            else:
                need(type(values) is list and len(values) == 73, "full leaf probability vector")
                values = [exact(x) for x in values]
                need(all(x >= 0 for x in values) and sum(values, F(0)) == 1, "exact normalized probability")
                laws[law] = values
                WORK["probability_vectors"] += 1
        if cohort == "baseline":
            need(all(laws[law] is not None for law in LAWS), "complete original baseline laws")
        trees[(cohort, context)] = {"quality": qualities, "laws": laws, "source": row}
        WORK["trees"] += 1
    return trees

def decompose(data, archive_identities):
    report, structure = data["rational"], data["structure"]
    trees = tree_inputs(report, archive_identities)
    baseline, candidates, classes = report["baseline_profiles"], report["candidate_profiles"], report["classifications"]
    need(baseline["label"] == "baseline" and baseline["split"] == "train" and baseline["video_ids"] == list(IDS)
         and len(candidates) == len(classes) == 3 and [x["label"] for x in candidates] == list(LABELS), "complete candidate menu")
    rows, mass_records, negatives, unavailable, kappa_failures = [], [], [], [], []
    for index, label in enumerate(LABELS):
        candidate, classification = candidates[index], classes[index]
        need(candidate["split"] == "train" and candidate["video_ids"] == list(IDS)
             and classification["index"] == index and len(classification["rows"]) == 96
             and classification["checkpoint_sha256"] == archive_identities[8 + 8 * index]["checkpoint_sha256"],
             "all original gate positions and exact endpoint identity")
        local_negative, local_unavailable, local_kappa = [], [], []
        shape = structure["structures"][label]
        need(len(shape["contexts"]) == 8, "complete structural contexts")
        for law_index, law in enumerate(LAWS):
            available = all(trees[(label, c)]["laws"][law] is not None for c in range(8))
            before_rows, after_rows = baseline["laws"][law]["quality_rows"], candidate["laws"][law]["quality_rows"]
            need(baseline["laws"][law]["available"] is True and len(before_rows) == 32
                 and candidate["laws"][law]["available"] is available
                 and classification["law_available"][law] is available
                 and len(after_rows) == (32 if available else 0), "full-cohort law availability")
            for context in range(8):
                old, new = trees[("baseline", context)], trees[(label, context)]
                cell = shape["contexts"][context]
                need(cell["context"] == context and cell["video_id"] == IDS[context]
                     and cell["legacy_cell_unchanged"] is (not cell["changed_Hamilton16_nodes"]), "Hamilton diagnostic")
                common = {"label": label, "context": context, "video_id": IDS[context], "law": law,
                    "legacy_node_cell_unchanged": cell["legacy_cell_unchanged"],
                    "changed_Hamilton16_nodes": cell["changed_Hamilton16_nodes"],
                    "whole_cohort_partition_unchanged": shape["whole_cohort_public_partition_unchanged"]}
                if available:
                    p0, p1 = old["laws"][law], new["laws"][law]
                    dp = [a-b for a, b in zip(p1, p0)]
                    WORK["TV_leaf_visits"] += 73
                    TV = sum((abs(x) for x in dp), F(0)) / 2
                    positive = sum((x for x in dp if x > 0), F(0))
                    negative_mass = -sum((x for x in dp if x < 0), F(0))
                    need(positive == negative_mass == TV and 0 <= TV <= 1, "exact mass transfer/TV")
                    same_p = all(x == 0 for x in dp)
                    if law == "legacy_hamilton16" and cell["legacy_cell_unchanged"]:
                        need(same_p, "unchanged full Hamilton cell preserves legacy leaf law")
                    mass_records.append({**common, "available": True, "TV": pair(TV),
                        "probability_equal": same_p, "positive_transfer_mass": pair(positive),
                        "negative_transfer_mass": pair(negative_mass)})
                else:
                    mass_records.append({**common, "available": False, "TV": None, "probability_equal": None})
                for mode in range(4):
                    gate = classification["rows"][32 * law_index + 4 * context + mode]
                    need((gate["law"], gate["context"], gate["modality"]) == (law, context, mode)
                         and gate["available"] is available, "unchanged complete quality coordinate")
                    row = {**common, "modality": mode, "modality_name": MODES[mode], "available": available}
                    WORK["positions"] += 1
                    coordinate = [law, context, mode]
                    if not available:
                        need(gate["actual_quality"] is None
                             and gate["original_kappa_pass"] is False
                             and gate["baseline_nonregression_pass"] is False, "unavailable stays explicit")
                        row.update(baseline_quality=gate["baseline_quality"], actual_quality=None,
                            delta_quality=None, media_term=None, allocation_term=None, TV=None,
                            original_kappa=gate["original_kappa"], reason="original whole-cohort law unavailable")
                        unavailable.append({**common, "modality": mode, "modality_name": MODES[mode]})
                        local_unavailable.append(coordinate)
                        WORK["unavailable"] += 1
                        rows.append(row)
                        continue
                    media = allocation = q0 = q1 = F(0)
                    old_values = []
                    for leaf in range(73):
                        x0, x1 = old["quality"][leaf][mode], new["quality"][leaf][mode]
                        old_values.append(x0)
                        media += mul(p1[leaf], x1 - x0)
                        allocation += mul(dp[leaf], x0)
                        q0 += mul(p0[leaf], x0)
                        q1 += mul(p1[leaf], x1)
                        WORK["leaf_visits"] += 1
                    delta, span = q1 - q0, max(old_values) - min(old_values)
                    bound = mul(span, TV)
                    need(delta == media + allocation and abs(allocation) <= bound,
                         "exact two-term identity and quality-range TV bound")
                    before, after = before_rows[4 * context + mode], after_rows[4 * context + mode]
                    need((before["context"], before["modality"]) == (context, mode)
                         and (after["context"], after["modality"]) == (context, mode)
                         and exact(before["expected"]) == q0 and exact(after["expected"]) == q1,
                         "independent original expected qualities from all physical leaves")
                    kappa, target = exact(gate["original_kappa"]), exact(gate["new_nonregression_bound"])
                    need(exact(gate["baseline_quality"]) == q0 and exact(gate["actual_quality"]) == q1
                         and exact(gate["baseline_nonregression_margin"]) == delta
                         and gate["baseline_nonregression_pass"] is (delta >= 0),
                         "complete original nonregression coordinate")
                    need(exact(before["floor"]) == exact(after["floor"]) == kappa
                         and target == max(kappa, q0) and exact(gate["original_kappa_margin"]) == q1 - kappa
                         and gate["original_kappa_pass"] is (q1 >= kappa)
                         and exact(gate["deficit"]) == max(F(0), target - q1),
                         "unaltered original kappa and independently recorded augmented bound")
                    row.update(baseline_quality=pair(q0), actual_quality=pair(q1), delta_quality=pair(delta),
                        media_term=pair(media), allocation_term=pair(allocation), TV=pair(TV),
                        baseline_quality_range=pair(span), allocation_absolute_bound=pair(bound),
                        original_kappa=pair(kappa), augmented_target=pair(target),
                        original_kappa_margin=pair(q1-kappa), baseline_nonregression_pass=delta >= 0,
                        original_kappa_pass=q1 >= kappa, decomposition_exact=True,
                        allocation_bound_verified=True, probability_equal=same_p,
                        media_term_negative=media < 0, allocation_term_negative=allocation < 0)
                    if delta < 0:
                        negatives.append({**common, "modality": mode, "modality_name": MODES[mode],
                            "delta_quality": pair(delta), "media_term": pair(media), "allocation_term": pair(allocation)})
                        local_negative.append(coordinate)
                    if q1 < kappa:
                        kappa_failures.append({**common, "modality": mode, "modality_name": MODES[mode],
                            "original_kappa_margin": pair(q1-kappa)})
                        local_kappa.append(coordinate)
                    WORK["available"] += 1
                    rows.append(row)
        failed_nonreg = classification["baseline_nonregression_failed_coordinates"]
        failed_kappa = classification["original_quality_failed_coordinates"]
        need(failed_nonreg == [[x["law"], x["context"], x["modality"]]
                for x in classification["rows"] if not x["baseline_nonregression_pass"]]
             and sorted(failed_nonreg) == sorted(local_negative + local_unavailable),
             "complete exact negative-or-unavailable nonregression list")
        need(failed_kappa == [[x["law"], x["context"], x["modality"]]
                for x in classification["rows"] if not x["original_kappa_pass"]]
             and sorted(failed_kappa) == sorted(local_kappa + local_unavailable),
             "complete exact original kappa failures")
        need(classification["all_96_added_baseline_nonregression_gates_pass"] is (not failed_nonreg)
             and classification["all_original_96_quality_gates_pass"] is (not failed_kappa),
             "all96 gate aggregates retained without new tolerance")
    need(len(rows) == WORK["positions"] == 288 and len(mass_records) == 72
         and WORK["trees"] == 32 and WORK["quality_leaves"] == 2336,
         "fixed complete menu without selected-coordinate filtering")
    need(WORK["available"] + WORK["unavailable"] == 288
         and WORK["leaf_visits"] == 73 * WORK["available"]
         and PRODUCTS == WORK["exact_products"] == 293 * WORK["available"]
         and WORK["TV_leaf_visits"] <= 5256 and WORK["probability_vectors"] <= 96,
         "fixed exact arithmetic count")
    decision = structure["training_decision"]
    for key in ("restoration_status", "selected_restoration_label", "thetaF_label"):
        need(data["result"][key] == decision[key], "retain original selection exactly")
    return {"schema": "fixed-L2-quality-transport-result.v1", "normal": True,
        "coordinate_order": ["lambda index", "original law order", "context", "modality"],
        "coordinates": rows, "probability_mass_transfers": mass_records,
        "negative_quality_coordinates": negatives, "unavailable_coordinates": unavailable,
        "original_kappa_failures_among_available_coordinates": kappa_failures,
        "original_selection_unchanged": {key: decision[key] for key in
            ("restoration_status", "selected_restoration_label", "thetaF_label")},
        "work": dict(WORK),
        "scope": {"exact_algebraic_decomposition": True, "causal_parameter_attribution": False,
            "NDU_decomposition": False, "saved_VJP_or_Gram_reconstructed": False,
            "new_model_or_codec_calls": 0, "new_candidates": 0, "new_selection": False,
            "heldout_read_or_used": False,
            "unavailable_coordinates_preserved_without_renormalization": True,
            "old_producer_and_receiver_artifacts_unchanged": True}}


def write_output(output, name, value):
    raw = canonical(value)
    need(len(raw) <= FILE_CAP, "bounded complete output file")
    destination = output / name
    with destination.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    with destination.open("rb") as handle:
        seen = handle.read(FILE_CAP + 1)
    need(seen == raw, "complete exclusive output full-read")
    return {"name": name, "bytes": len(raw), "sha256": sha(raw)}


def limit_signal(signum, frame):
    raise RuntimeError("fixed data-diagnostic resource signal " + str(signum))


def main():
    global INPUT_ROOT, TASK_ROOT
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, limit_signal)
    signal.signal(signal.SIGXCPU, limit_signal)
    resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    signal.alarm(25)
    path = Path(args.input)
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink()
         and path.name == "INPUT.json", "canonical flat INPUT path")
    INPUT_ROOT, TASK_ROOT = path.parent, path.parent.parent
    need(INPUT_ROOT == TASK_ROOT / "inputs" and len(TASK_ROOT.parts) >= 3,
         "ROOT-reviewed carrier supplies the new task root through INPUT parent parent")
    size = path.stat().st_size
    need(size <= 65536, "bounded INPUT including all concrete pins")
    input_raw = read_pin({"name": path.name, "bytes": size, "sha256": args.input_sha256}, cap=65536)
    spec = parse(input_raw)
    need(spec["schema"] == "fixed-L2-quality-transport-input.v1" and spec["concrete"] is True
         and spec["runtime_root_from"] == "input_parent_parent"
         and spec["output_subdirectory"] == "quality_transport_v1",
         "bound portable INPUT with one fixed new output directory")
    output = TASK_ROOT / "work" / spec["output_subdirectory"]
    need(output.resolve() == output and not output.is_symlink(), "canonical new work publication directory")
    output.mkdir(parents=True, exist_ok=False)
    try:
        data, archive_identities = admit(spec)
        result = decompose(data, archive_identities)
        before = list(READS.values())
        for pin in before:
            read_pin(pin)
        need(list(READS.values()) == before, "every complete data/source pin retains its postimage")
        budget()
        result.update(input_sha256=args.input_sha256, source=spec["source"],
            complete_consumed_inputs=before, independent_checks=CHECKS,
            input_bytes_read_including_postimages=READ_BYTES,
            cpu_seconds=time.process_time()-START_CPU,
            wall_seconds=time.monotonic()-START_WALL,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            original_receiver_job_id=spec["receiver"]["job_id"],
            runtime_root_from="input_parent_parent", only_five_flat_receiver_inputs=True,
            report_embedded_desktop_paths_opened=0)
        result_pin = write_output(output, "RESULT.json", result)
        manifest_pin = write_output(output, "MANIFEST.json", {
            "schema": "fixed-L2-quality-transport-publication.v1", "normal": True,
            "input_sha256": args.input_sha256, "files": [result_pin], "publication_complete": True})
        need(result_pin["bytes"] + manifest_pin["bytes"] <= 8 << 20, "fixed total publication cap")
        print(canonical({"normal": True, "result": result_pin, "manifest": manifest_pin,
                         "coordinates": len(result["coordinates"]), "selection_changed": False}).decode("ascii"), end="")
        signal.alarm(0)
        return 0
    except BaseException as error:
        failure = {"schema": "fixed-L2-quality-transport-failure.v1", "normal": False,
            "input_sha256": args.input_sha256, "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(limit=8), "work": dict(WORK), "independent_checks": CHECKS,
            "original_scientific_result_unchanged": True, "no_missing_coordinates_claimed_verified": True}
        try:
            pin = write_output(output, "FAILURE.json", failure)
            print(canonical({"normal": False, "failure": pin}).decode("ascii"), end="")
        finally:
            signal.alarm(0)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
