"""Cross-target pairing diagnostics for retained actual representative media."""

import argparse
import hashlib
import importlib.util
import json
import math
import re
import tarfile
from fractions import Fraction as F
from itertools import permutations
from pathlib import Path

HERE = Path(__file__).parent
AUDIT = HERE.parent / "scientific_results/independent_review/audit_s32.py"
AUDIT_SHA = "108c3b898b8bd813f4cdd1b3e0a953964646a5e61187bbdfedbd415e1a7bf702"
ARCHIVES = {"s32": "ndu_persistent_s32_17c28d0_noncheckpoint_originals.tar.gz",
            "pure": "ndu_pure_supervised_6c429d1_noncheckpoint_originals.tar.gz"}
TARGETS = "ndu_paired_audit_targets_20261219.tar.gz"
MODES = ("text", "image", "audio", "video")
EXTS = ("txt", "png", "wav", "avi")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def tokens(value):
    if isinstance(value, tuple):
        value = bytes(value)
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return tuple(re.findall("[a-z]+", value.casefold()))


def phrase_present(words, phrase):
    phrase = tokens(phrase)
    return any(words[i:i+len(phrase)] == phrase for i in range(len(words)-len(phrase)+1))


def fact_matrix(outputs, facts):
    return [[F(int(phrase_present(tokens(output), fact["action"]))
               + int(phrase_present(tokens(output), fact["object"])), 2)
             for fact in facts] for output in outputs]


def read_member(archive, name):
    entry = archive.getmember(name)
    assert entry.isfile() and 0 <= entry.size <= 200_000
    return archive.extractfile(entry).read()


def matrix_metrics(matrix, audit, exact_permutations):
    n = len(matrix)
    assert n == 8 and all(len(row) == n for row in matrix)
    columns = [sum(row[j] for row in matrix) / n for j in range(n)]
    centered = [[score-columns[j] for j, score in enumerate(row)] for row in matrix]

    def top1(rows):
        credits = []
        for i, row in enumerate(rows):
            best = max(row)
            credits.append(F(1, sum(score == best for score in row)) if row[i] == best else F(0))
        return sum(credits) / n

    diagonal = sum(matrix[i][i] for i in range(n)) / n
    off = sum(matrix[i][j] for i in range(n) for j in range(n) if i != j) / (n*(n-1))
    rank = sum(F(1) if matrix[i][i] > matrix[i][j]
               else F(1, 2) if matrix[i][i] == matrix[i][j] else F(0)
               for i in range(n) for j in range(n) if i != j) / (n*(n-1))
    result = {"matrix": [[audit.pair(q) for q in row] for row in matrix],
              "raw_tie_fractional_top1": audit.qrecord(top1(matrix)),
              "centered_tie_fractional_top1": audit.qrecord(top1(centered)),
              "diagonal_mean": audit.qrecord(diagonal), "offdiagonal_mean": audit.qrecord(off),
              "balanced_contrast": audit.qrecord(diagonal-off),
              "pairwise_rank_credit": audit.qrecord(rank)}
    if exact_permutations:
        scale = math.lcm(*(q.denominator for row in matrix for q in row))
        integers = [[int(q*scale) for q in row] for row in matrix]
        observed = sum(integers[i][i] for i in range(n))
        less = equal = greater = 0
        low = high = observed
        for assignment in permutations(range(n)):
            score = sum(integers[i][j] for i, j in enumerate(assignment))
            less += score < observed
            equal += score == observed
            greater += score > observed
            low, high = min(low, score), max(high, score)
        assert less+equal+greater == math.factorial(n)
        result["conditional_permutation"] = {
            "assignments": math.factorial(n), "less": less, "equal": equal, "greater": greater,
            "right_tail_including_ties": audit.qrecord(F(equal+greater, math.factorial(n))),
            "minimum_mean": audit.qrecord(F(low, n*scale)),
            "maximum_mean": audit.qrecord(F(high, n*scale)),
            "population_significance_claimed": False}
    return result


def score_matrices(outputs, targets, audit):
    matrices = {}
    for m, mode in enumerate(MODES):
        matrices[mode] = [[audit.quality(mode, outputs[i][m], targets[j][m])
                           for j in range(8)] for i in range(8)]
    matrices["joint"] = [[sum(matrices[mode][i][j] for mode in MODES)/8
                           + min(matrices[mode][i][j] for mode in MODES)/2
                           for j in range(8)] for i in range(8)]
    return matrices


def controls(targets):
    correct = [[value for value in row] for row in targets]
    wrong = [targets[(i+1) % 8] for i in range(8)]
    constant = [[b"p", tuple([127]*len(row[1])), tuple([0]*len(row[2])),
                 tuple([127]*len(row[3]))] for row in targets]
    reordered, shifted = [], []
    for text, image, audio, video in targets:
        assert len(image) == 32*32*3 and len(video) == 4*len(image) and len(audio) == 16000
        mirror = tuple(image[(y*32+x)*3+c]
                       for y in range(32) for x in reversed(range(32)) for c in range(3))
        reverse_frames = tuple(v for frame in reversed(range(4))
                               for v in video[frame*len(image):(frame+1)*len(image)])
        reordered.append([b" ".join(bytes(text).split()[::-1]), mirror,
                          tuple(reversed(audio)), reverse_frames])
        shifted.append([text, image, tuple(audio[2000:])+tuple(audio[:2000]),
                        tuple(video[len(image):])+tuple(video[:len(image)])])
    mismatch_audio = [[targets[i][0], targets[i][1], targets[(i+1) % 8][2], targets[i][3]]
                      for i in range(8)]
    mismatch_video = [[targets[i][0], targets[i][1], targets[i][2], targets[(i+1) % 8][3]]
                      for i in range(8)]
    return {"correct_targets": correct, "wrong_target_cycle": wrong,
            "constant": constant, "reordered": reordered, "time_shifted": shifted,
            "audio_source_mismatch": mismatch_audio, "video_source_mismatch": mismatch_video}


def run(directory):
    plan_raw = (HERE / "CONDITIONING_PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    assert sha(AUDIT.read_bytes()) == AUDIT_SHA
    spec = importlib.util.spec_from_file_location("reviewed_media_arithmetic", AUDIT)
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    for name, expected in plan["archive_sha256"].items():
        assert sha((directory/name).read_bytes()) == expected
    targets, input_identities = [], []
    with tarfile.open(directory/TARGETS) as archive:
        assert len(archive.getnames()) == len(set(archive.getnames()))
        for i in range(8):
            row = []
            for mode, ext in zip(MODES, EXTS):
                name = f"bank_targets/packets/{i:02}/targets.{mode}.{ext}"
                raw = read_member(archive, name)
                row.append(audit.decode(mode, raw))
                input_identities.append({"archive": TARGETS, "member": name,
                                         "bytes": len(raw), "sha256": sha(raw)})
            assert bytes(row[0]).decode() == plan["task_facts"][i]["caption"]
            targets.append(row)
    arms, original_count = {}, 0
    for group, name in ARCHIVES.items():
        with tarfile.open(directory/name) as archive:
            assert len(archive.getnames()) == len(set(archive.getnames()))
            for arm in plan["cohorts"][group]:
                representatives = json.loads(read_member(archive, f"calculation/{arm}/representatives.json"))
                assert len(representatives) == 8
                outputs = []
                for i, representative in enumerate(representatives):
                    tree = json.loads(read_member(archive, f"calculation/{arm}/eval_final/tree_{i:02}.json"))
                    best = min(range(73), key=lambda j: (-tree["leaves"][j]["count"], j))
                    assert representative["packet_index"] == i and representative["leaf_index"] == best
                    assert representative["selection_uses_target"] is False
                    row = []
                    for m, file_record in enumerate(representative["files"]):
                        member = "calculation/" + file_record["name"]
                        raw = read_member(archive, member)
                        payload = tree["payloads"][tree["leaves"][best]["payload_ids"][m]]
                        assert sha(raw) == file_record["sha256"] == payload["sha256"]
                        assert len(raw) == file_record["bytes"] == payload["bytes"]
                        decoded = audit.decode(MODES[m], raw)
                        assert audit.quality(MODES[m], decoded, targets[i][m]) == audit.frac(payload["quality"])
                        row.append(decoded)
                        input_identities.append({"archive": name, "member": member,
                                                 "bytes": len(raw), "sha256": sha(raw)})
                        original_count += 1
                    assert len(row) == 4
                    outputs.append(row)
                matrices = score_matrices(outputs, targets, audit)
                matrices["caption_phrases"] = fact_matrix([row[0] for row in outputs], plan["task_facts"])
                records = {key: matrix_metrics(matrix, audit, True) for key, matrix in matrices.items()}
                records["caption_full_match_count"] = sum(tokens(row[0]) == tokens(fact["caption"])
                                                          for row, fact in zip(outputs, plan["task_facts"]))
                records["caption_both_phrases_count"] = sum(matrices["caption_phrases"][i][i] == 1 for i in range(8))
                records["representative_scope"] = "Original target-independent M16 modal leaf; not all prefixes or expected policy output"
                arms[group + "/" + arm] = records
    control_records = {}
    for name, outputs in controls(targets).items():
        matrices = score_matrices(outputs, targets, audit)
        matrices["caption_phrases"] = fact_matrix([row[0] for row in outputs], plan["task_facts"])
        control_records[name] = {key: matrix_metrics(matrix, audit, False)
                                 for key, matrix in matrices.items()}
    negated = [b"not " + bytes(row[0]) for row in targets]
    control_records["negated_caption"] = {
        "caption_phrases": matrix_metrics(fact_matrix(negated, plan["task_facts"]), audit, False),
        "full_caption_match_count": sum(tokens(row) == tokens(fact["caption"])
                                        for row, fact in zip(negated, plan["task_facts"])),
        "lexical_presence_not_semantic_truth": True}
    for record in control_records["constant"].values():
        assert audit.frac(record["raw_tie_fractional_top1"]["exact"]) == F(1, 8)
        assert audit.frac(record["centered_tie_fractional_top1"]["exact"]) == F(1, 8)
        assert audit.frac(record["balanced_contrast"]["exact"]) == 0
    for name, expected in plan["archive_sha256"].items():
        assert sha((directory/name).read_bytes()) == expected
    return {"schema": plan["schema"], "passed": True, "scope": plan["scope"],
            "plan_sha256": sha(plan_raw), "source_sha256": sha(Path(__file__).read_bytes()),
            "arithmetic_source_sha256": AUDIT_SHA, "original_media_count": original_count,
            "original_matrix_count": 36, "permutations_per_original_matrix": 40320,
            "new_neural_training": False, "model_forward_calls": 0,
            "original_archives_unchanged": True, "input_identities": input_identities,
            "task_facts": plan["task_facts"], "arms": arms, "controls": control_records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=HERE / "conditioning_results.json")
    args = parser.parse_args()
    result = run(args.archives)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": result["passed"], "media": result["original_media_count"],
                      "matrices": result["original_matrix_count"], "result": str(args.output)}))
