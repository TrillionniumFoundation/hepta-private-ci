"""Pinned shared K1024 task head: two original exports and96 actual packet returns.
Only public384 words enter head(). Labels are confined to offline count checks.
"""
import struct
from fractions import Fraction
from english_pair_math import Q24, canonical, pin, need, head, rnd
from english384_head_export import export_head, PROVENANCE, IDENTITIES
from common_clock_inputs import decode


CANDIDATE_SHA256 = "6c0863a38f20bc7ed489e0bf945f77fd13f04882378e548d0570fb4c15f13859"
CANDIDATE_BYTES = 16772
SUPERVISION_SHA256 = "116f0e6fa9ecd83a350143ef4dae2f4d03f5a80e888521aa0a2a733905c25105"
SUPERVISION_BYTES = 327976
SCALED_RESULT_SHA256 = "65d0cdcff82fba91eed930551b8a8fb5d82e7d18cf56b4e40bcd2e7fa0ecf5c0"


def export_shared_task(candidate_raw, identity, provenance, tick, persist, out):
    need(type(out) is dict and not out, "fresh task export prefix")
    out.update(schema="hepta.FIT64.shared-task-actual-export.v1",
               complete=False, first_error=None, attempts=0, returns=0,
               artifacts={}, exact_integer_coefficients=True,
               Gram_solves=0, parameter_updates=0)
    try:
        need(pin(candidate_raw) == {"bytes": CANDIDATE_BYTES, "sha256": CANDIDATE_SHA256},
             "exact sealed deterministic K1024 successor")
        candidate = decode(candidate_raw)
        need(candidate["schema"] == "hepta.fit64.shared-full-task-scaled-candidate.v1"
             and candidate["scale"] == 1024 and candidate["Q24"] == Q24
             and candidate["width"] == 384
             and candidate["shared_between_left_and_right"] is True
             and candidate["bias_q24"] == 0, "registered shared task candidate")
        weights, bias = candidate["weights_q24"], candidate["bias_q24"]
        need(type(weights) is list and len(weights) == 384
             and all(type(w) is int and abs(w) <= Q24//8 for w in weights)
             and sum(w*w for w in weights) <= 2097120**2
             and sum(map(abs, weights)) <= 3*Q24, "same original inner task parameter C")
        words = [struct.pack("<d", w/Q24).hex() for w in weights]
        need(words == candidate["weights_f64_le"]
             and candidate["bias_f64_le"] == struct.pack("<d", 0.0).hex(),
             "preserved exact p/Q master words, including positive zero")
        need(type(identity) is dict and set(identity) == set(IDENTITIES)
             and type(provenance) is dict and set(provenance) == set(PROVENANCE)
             and provenance["training_result_sha256"] == SCALED_RESULT_SHA256,
             "complete original encoder identity and sealed construction provenance")
        master = {"schema": "hepta.english384.linear-master.v1", "role": "task",
                  "weights_f64_le": words, "bias_f64_le": candidate["bias_f64_le"],
                  "provenance": provenance}
        master_raw = canonical(master)
        persist("TASK_MASTER.json", master_raw)
        out["artifacts"]["TASK_MASTER.json"] = pin(master_raw)
        heads = []
        for side in ("left", "right"):
            tick()
            out["attempts"] += 1
            raw, receipt_raw = export_head(master, identity, "english-" + side + "-task")
            artifact, receipt = decode(raw), decode(receipt_raw)
            need(artifact["query_q24"] == artifact["key_q24"] == [0]*384
                 and artifact["value_q24"] == artifact["local_q24"] == weights
                 and artifact["bias_q24"] == bias, "actual original typed task coefficients")
            need(receipt["master"] == pin(master_raw) and receipt["head"] == pin(raw)
                 and receipt["provenance"] == provenance and receipt["identity"] == identity
                 and all(error["numerator"] == "0" for error in receipt["weight_errors"])
                 and receipt["bias_error"]["numerator"] == "0",
                 "actual original RNE export has zero error on exact p/Q")
            for name, content in (("TASK_HEAD_"+side+".json", raw),
                                  ("TASK_EXPORT_"+side+".json", receipt_raw)):
                persist(name, content)
                out["artifacts"][name] = pin(content)
            heads.append(artifact)
            out["returns"] += 1
        need(heads[0]["value_q24"] == heads[1]["value_q24"]
             and heads[0]["local_q24"] == heads[1]["local_q24"]
             and heads[0]["bias_q24"] == heads[1]["bias_q24"],
             "one shared task model, not two independently trained side models")
        out["candidate"] = pin(candidate_raw)
        out["integer_parameter_square_sum"] = str(sum(w*w for w in weights))
        out["integer_parameter_l1"] = sum(map(abs, weights))
        out["complete"] = True
        return heads
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise


def admit_task_supervision(supervision_raw, saved, original_graph, tick, out):
    """Rejoin original64 labels,256 public packets and accepted terminal assessments."""
    need(type(out) is dict and not out, "fresh raw supervision admission prefix")
    out.update(schema="hepta.FIT64.shared-task-raw-supervision-admission.v1",
               complete=False, first_error=None, checks=0,
               raw_fit_worlds=64, packet_observations=256, groups_by_level=[0, 0])
    def check(ok, rule):
        out["checks"] += 1
        need(ok, rule)
    try:
        check(pin(supervision_raw) == {"bytes": SUPERVISION_BYTES, "sha256": SUPERVISION_SHA256},
              "exact accepted public supervision capsule")
        capsule = decode(supervision_raw)
        check(capsule["schema"] == "hepta.FIT64.task-information-and-supervision.v1"
              and len(capsule["rows"]) == 64 and len(capsule["prefix_rows"]) == 32
              and len(capsule["terminal_rows"]) == 56,
              "declared full64, prefix32 and full-LR56 capsule")
        groups = [{}, {}]
        for row in saved["rows"]:
            episode = row["episode_id"]
            for side in (0, 1):
                label = saved["labels"][episode][side]
                for level, field in enumerate(("prefix", "full")):
                    tick()
                    feature = tuple(saved["features"][episode][side][level])
                    check(len(feature) == 384 and all(type(x) is int and abs(x) <= Q24
                          for x in feature), "original complete public384 words")
                    if feature not in groups[level]:
                        groups[level][feature] = {"mass": 0, "ones": 0, "zeros": 0,
                            "mass_by_side": [0, 0], "ones_by_side": [0, 0],
                            "texts": set(), "representative_side": side}
                    item = groups[level][feature]
                    item["mass"] += 1
                    item["ones"] += label
                    item["zeros"] += 1-label
                    item["mass_by_side"][side] += 1
                    item["ones_by_side"][side] += label
                    item["texts"].add(row["sides"][side][field])
        check(len(groups[0]) == 32 and len(groups[1]) == 64
              and not (set(groups[0]) & set(groups[1])),
              "exact96 disjoint public packet keys, no audit-ID split")
        indexed = []
        for level, rows in ((1, capsule["rows"]), (0, capsule["prefix_rows"])):
            seen = set()
            for index, row in enumerate(rows):
                feature = tuple(row["words_q24"])
                check(feature in groups[level] and feature not in seen,
                      "capsule words bijectively rejoin raw public packets")
                seen.add(feature)
                actual = groups[level][feature]
                check(all(actual[k] == row[k] for k in ("mass", "ones", "zeros"))
                      and actual["texts"] == set(row["public_texts"]),
                      "exact raw supervision counts and same observable texts")
                if level == 1:
                    check(min(row["ones"], row["zeros"]) == 0, "pure full384 supervision")
                indexed.append({"level": level, "capsule_row_index": index,
                                "feature": feature, "counts": actual})
            check(seen == set(groups[level]) and sum(r["mass"] for r in rows) == 128,
                  "all128 side outcomes per observation level")
        terminal_coverage = []
        for item in capsule["terminal_rows"]:
            tick()
            node = original_graph["nodes"][item["gid"]]
            check(node["program"] == "fixed_LR_emit" and node["kind"] == "terminal"
                  and node["support"] == item["support"]
                  and node["state"]["outputs"] == item["outputs"]
                  and node["risk"] == item["conditional_risk"]
                  and len(node["support"]) == item["mass"],
                  "same accepted original fixed-LR assessment cell")
            terminal_coverage += node["support"]
            for side in (0, 1):
                ones = sum(saved["labels"][e][side] for e in node["support"])
                n = len(node["support"])
                bit = node["state"]["outputs"][side]
                errors = sum(int(saved["labels"][e][side] != bit) for e in node["support"])
                check(item["counts"][side] == {
                    "output": bit, "error_mass": errors, "zeros": n-ones, "ones": ones,
                    "bayes_error_mass": min(ones, n-ones)},
                    "recovered old risk counts equal actual fixed FIT64 labels")
        check(len(terminal_coverage) == len(set(terminal_coverage)) == 64
              and set(terminal_coverage) == set(saved["labels"]),
              "old fixed-LR terminals cover the original law exactly once")
        out["groups_by_level"] = [32, 64]
        out["full_shared_unrestricted_error_mass"] = 0
        out["prefix_shared_unrestricted_error_mass"] = sum(
            min(x["zeros"], x["ones"]) for x in groups[0].values())
        check(out["prefix_shared_unrestricted_error_mass"] == 32,
              "prefix ambiguity retained, not hidden by full-packet training")
        out["complete"] = True
        return indexed
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise


def actual_task_returns(heads, indexed, saved, tick, out):
    """Exactly96 original384 reader calls; cache expansion is counted separately."""
    need(type(out) is dict and not out, "fresh actual task return prefix")
    out.update(schema="hepta.FIT64.shared-task-actual-packet-returns.v1",
        complete=False, first_error=None, rows=[], work={},
        exported_head_calls_by_side=[0, 0], full_keys=0, prefix_keys=0,
        expanded_packet_observations=0, independent_dot_multiplies=0,
        independent_rne_checks=0, old_head_reexecutions=0,
        online_inputs="only one public384 Q24 feature row; no label or audit ID")
    try:
        need(len(heads) == 2 and len(indexed) == 96, "two typed heads and96 admitted public keys")
        memo, full_margins = {}, []
        work = out["work"]
        for item in indexed:
            tick()
            feature, level, counts = item["feature"], item["level"], item["counts"]
            side = counts["representative_side"]
            typed = heads[side]
            need(feature not in memo, "one actual call per complete public packet")
            score = head(typed["value_q24"], typed["bias_q24"], list(feature), work)
            out["exported_head_calls_by_side"][side] += 1
            bit = int(score > 0)
            returned_row = {"level": level,
                "capsule_row_index": item["capsule_row_index"],
                "feature_q24": list(feature), "exported_side": side,
                "score_q24": score, "output_bit": bit,
                "offline_mass": counts["mass"], "offline_ones": counts["ones"],
                "offline_zeros": counts["zeros"], "offline_mass_by_side": counts["mass_by_side"],
                "offline_ones_by_side": counts["ones_by_side"],
                "verification": "returned_pending_checks"}
            out["rows"].append(returned_row)
            # Independent exact paired-projection check is additional counted arithmetic.
            total = 0
            for w, x in zip(typed["value_q24"], feature):
                total += w*x
                out["independent_dot_multiplies"] += 1
            expected = rnd(total, Q24) + typed["bias_q24"]
            out["independent_rne_checks"] += 1
            need(abs(expected) <= 8*Q24 and score == expected,
                 "actual original reader agrees with exact unclipped paired projection")
            memo[feature] = score
            if level == 1:
                label = int(counts["ones"] > 0)
                need(bit == label, "full packet actual typed readout remains correct")
                full_margins.append((2*label-1)*score)
                out["full_keys"] += 1
            else:
                out["prefix_keys"] += 1
            returned_row["verification"] = "passed"
        need(out["full_keys"] == 64 and out["prefix_keys"] == 32
             and out["exported_head_calls_by_side"] == [48, 48]
             and work == {"head_attempts": 96, "projection_multiplies": 147456,
                          "attention_pairs": 96, "head_returns": 96}
             and out["independent_dot_multiplies"] == 36864
             and out["independent_rne_checks"] == 96,
             "exact original reader and independent arithmetic work accounting")
        need(min(full_margins) == 15994,
             "actual64 full-key margin matches the unchanged sealed K1024 candidate")
        scores, errors, old_errors, old_function = {}, [[0, 0], [0, 0]], [[0, 0], [0, 0]], {}
        for row in saved["rows"]:
            episode = row["episode_id"]
            scores[episode] = [[None, None], [None, None]]
            for side in (0, 1):
                for level in (0, 1):
                    feature = tuple(saved["features"][episode][side][level])
                    score = memo[feature]
                    scores[episode][side][level] = score
                    label = saved["labels"][episode][side]
                    errors[side][level] += int(int(score > 0) != label)
                    old = saved["task_scores"][episode][side][level]
                    need(type(old) is int and abs(old) <= 8*Q24
                         and (feature not in old_function or old_function[feature] == old),
                         "same accepted original task function for the old comparison")
                    old_function[feature] = old
                    old_errors[side][level] += int(int(old > 0) != label)
                    out["expanded_packet_observations"] += 1
        need(out["expanded_packet_observations"] == 256
             and errors[0][1] == errors[1][1] == 0, "same64 full-world outputs, zero actual full risk")
        out["error_mass_by_side_then_level"] = errors
        out["old_saved_error_mass_by_side_then_level"] = old_errors
        out["minimum_full_signed_margin_ticks"] = min(full_margins)
        out["memo_expansion_is_not_additional_head_calls"] = True
        out["complete"] = True
        return scores, errors, old_errors
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise
