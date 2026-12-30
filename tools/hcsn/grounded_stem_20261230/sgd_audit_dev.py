"""Reproducible dev-only label audit for the sealed SGD scorer (standard library)."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sgd_eval as ref
import sgd_data as data

SERVICE = "Alarm_1"
FIELD = "new_alarm_time"
ADD = "AddAlarm"
SOURCE = "f080ae9090ab42118bb5fb903ac4e9b6e827c2ab9c18d91605622c60361d781e"
PINS = {
    "sgd_eval.py": "9b430994e118358065c71fe3f3da4663b7cae298ea32924bfee3105afbd75a15",
    "sgd_data.py": "c939c012f05df461f37bbf04dc950850957f3a0bd729f4a3b7732c8fb9535779",
    "sgd_sources.json": "1fc17a485d026c45eb76d222f82d472444d0ab18fc18b2688c206c1242301f5e",
}


def checked_source(cache):
    for name, expected in PINS.items():
        data.need(data.digest((HERE / name).read_bytes()) == expected, "dependency drift")
    meta = data.source()
    rows = []
    for name in data.names("dev", None):
        raw = data.checked((cache / name).read_bytes(), meta["git_blobs"][name])
        rows.append([name, len(raw), data.digest(raw)])
    data.need(data.digest(data.encode(rows)) == SOURCE, "dev input digest")


def collision(groups):
    """Best empirical accuracy of a deterministic lookup on exactly the allowed bytes."""
    totals = Counter(groups=0, rows=0, repeated_groups=0, repeated_rows=0,
                     disagreeing_groups=0, disagreeing_rows=0, impossible=0, optimum=0)
    for entries in groups.values():
        hist = Counter(label for label, possible in entries if possible)
        n = len(entries)
        totals["groups"] += 1
        totals["rows"] += n
        totals["repeated_groups"] += n > 1
        totals["repeated_rows"] += n if n > 1 else 0
        conflict = len({label for label, _ in entries}) > 1
        totals["disagreeing_groups"] += conflict
        totals["disagreeing_rows"] += n if conflict else 0
        totals["impossible"] += n - sum(hist.values())
        totals["optimum"] += max(hist.values(), default=0)
    totals["minimum_misses"] = totals["rows"] - totals["optimum"]
    return dict(totals)


def ceilings(records):
    output = {}
    for mode in ref.MODES:
        buckets = defaultdict(list)
        for obs, fields, feasible in records:
            buckets[obs[mode]].append((fields, feasible))
        result = {}
        for key in ["service", "intent", "time", "commit", "reply", "correct", "joint"]:
            def target(fields):
                if key == "joint":
                    return tuple(fields[k] for k in sorted(fields))
                return fields["intent"] is not None if key == "service" else fields[key]
            grouped = {x: [(target(fields), ok or key != "joint") for fields, ok in grp]
                       for x, grp in buckets.items()}
            result[key] = collision(grouped)
        output[mode] = result
    return output


def explicit_clock(value):
    """Independently parse unambiguous numerical clocks only."""
    if not isinstance(value, str):
        return None
    text = re.sub(r"[.\s]", "", value.casefold())
    m = re.fullmatch(r"([0-9]{1,2})(?::([0-5][0-9]))?([ap]m)?", text)
    if not m:
        return None
    h, mm, period = int(m[1]), int(m[2] or "0"), m[3]
    if period and 1 <= h <= 12:
        h = h % 12 + 12 * (period == "pm")
    elif period or not m[2] or 1 <= h <= 12 or h > 23:
        return None
    return f"{h:02d}:{mm:02d}"


def canonical(values):
    return {v for text in values if (v := ref.canonical(text)) is not None}


def values(frame, field=FIELD):
    return canonical(v for a in ref.clock_actions(frame, field) for v in a["canonical_values"])


def terminal(frame):
    labels = ref.acts(frame)
    return bool(labels) and labels <= {"NEGATE", "THANK_YOU", "GOODBYE"}


def tally_clock(c, f, speaker, aliases):
    for a in ref.clock_actions(f, FIELD):
        v, w = a.get("values", []), a["canonical_values"]
        c["arity_errors"] += len(v) != len(w)
        for text, raw in zip(v, w):
            norm = ref.canonical(raw)
            c["assignment_values"] += 1
            c["malformed"] += norm is None
            c["nonpadded"] += norm is not None and norm != raw
            independent = explicit_clock(text)
            c["explicit_numeric"] += independent is not None
            c["explicit_numeric_disagreement"] += independent is not None and independent != norm
            if norm:
                aliases[text].add(norm)
            if speaker == "USER":
                c["user_assignment_values"] += 1


def audit(cache):
    checked_source(cache)
    records, service_rows = [], []
    all_stats = ref.evaluation_stats()
    binding, answer, edge, changes = Counter(), Counter(), Counter(), Counter()
    aliases = defaultdict(set)
    episodes, gap = Counter(), Counter()
    identity = Counter()
    notification, alternative = Counter(), Counter()
    ambiguous_contexts = defaultdict(list)
    for dialogue in data.stream(cache, "dev"):
        turns = dialogue["turns"]
        rows = list(ref.references(dialogue, "dev"))
        ref.accumulate(all_stats, ((record, None) for record in rows))
        payload = {m: iter(ref.inputs(dialogue, m)) for m in ref.MODES}
        user_indices = [j for j, t in enumerate(turns) if t["speaker"] == "USER"]
        count, step = 0, 0
        last, age = None, None
        active_alias = defaultdict(set)
        for j, (y, x) in zip(user_indices, rows, strict=True):
            cur = turns[j]
            prior = turns[j-1] if j else {}
            nxt = turns[j+1] if j+1 < len(turns) else {}
            prev, f, after = (ref.frame(t, SERVICE) for t in (prior, cur, nxt))
            v0, v1 = values(prev), values(f)
            before, current = ref.acts(prev), ref.acts(f)
            raw_slot = f.get("state", {}).get("slot_values", {}).get(FIELD, [])
            here, bound, tm = bool(f), x["bound"], y["time"]
            call_data = after.get("service_call", {})
            call = call_data.get("method") == ADD
            done = prev.get("service_call", {}).get("method") == ADD
            valid = not x["unknown"] and (not call or (y["intent"] == "set" and
                     x["executed"] is not None and tm == x["executed"]))
            obs = {m: sha256(next(seq)).digest() for m, seq in payload.items()}
            record = obs, y, valid
            records.append(record)
            ambiguous_contexts[obs["last"]].append((here, terminal(f), y["commit"]))
            if here:
                service_rows.append(record)
                step += 1
            if done:
                edge["after_add"] += 1
                edge["after_add_notified_success"] += "NOTIFY_SUCCESS" in before
                outcome = ("success" if "NOTIFY_SUCCESS" in before else
                           "failure" if "NOTIFY_FAILURE" in before else "unspecified")
                notification["post_" + outcome] += 1
                if terminal(f):
                    notification["close_after_" + outcome] += 1
                if {"INFORM", "INFORM_INTENT"} & current:
                    notification["inform_after_" + outcome] += 1
                    prior_clock = ref.canonical(prev.get("service_call", {}).get("parameters", {}).get(FIELD))
                    notification["post_inform_clock_changed"] += bool(tm and prior_clock and prior_clock != tm)
                    notification["post_inform_clock_retained"] += bool(tm and tm == prior_clock)
                    notification["post_inform_absent_direct"] += not v1
                    notification["post_inform_is_reset_not_correction"] += not y["correct"]
                edge["after_add_with_new_inform"] += bool({"INFORM", "INFORM_INTENT"} & current)
                edge["after_add_immediate_next_add"] += call
                last, age = None, None
            if x["finished"]:
                edge["finished"] += 1
                edge["finished_no_frame"] += not here
                edge["finished_closing_only"] += terminal(f)
                edge["finished_retained_set_time"] += y["intent"] == "set" and bound
                edge["finished_other"] += y["intent"] == "other"
                edge["finished_next_add"] += call
            if terminal(f):
                edge["closing_act_only"] += 1
                edge["closing_set"] += y["intent"] == "set"
                edge["closing_other"] += y["intent"] == "other"
                edge["closing_query"] += y["intent"] == "query"
            answer["commit_without_service_frame"] += call and not here
            if not here:
                active_alias.clear()
                last, age = None, None
                continue
            for speaker, fr in (("SYSTEM", prev), ("USER", f)):
                tally_clock(binding, fr, speaker, aliases)
                for a in ref.clock_actions(fr, FIELD):
                    for text, raw in zip(a.get("values", []), a["canonical_values"]):
                        if ref.canonical(raw) is not None:
                            active_alias[text].add(ref.canonical(raw))
            confirm, affirm, negate = "CONFIRM" in before, "AFFIRM" in current, "NEGATE" in current
            answer["confirmation"] += confirm
            answer["unanswered_confirmation"] += confirm and not (affirm or negate)
            answer["contradictory_acceptance"] += confirm and affirm and negate
            answer["confirmed_time_unavailable"] += confirm and len(v0) != 1
            answer["affirm_without_request"] += affirm and not confirm
            answer["negate_without_request"] += negate and not confirm
            answer["affirm_intent"] += "AFFIRM_INTENT" in current
            answer["negate_intent"] += "NEGATE_INTENT" in current
            answer["commit_without_request"] += call and not confirm
            answer["commit_without_affirm"] += call and not affirm
            answer["commit_after_negative"] += call and negate
            answer["explicit_accept_no_call"] += confirm and affirm and not call
            answer["zone_disagreement"] += call != (confirm and affirm and not negate)
            answer["call_after_offer_accept"] += call and "AFFIRM_INTENT" in current
            answer["user_neither_accept_nor_reject"] += not (affirm or negate)
            if call:
                count += 1
                answer["commit"] += 1
                answer["call_agrees_confirmed_clock"] += v0 == {x["executed"]}
                answer["call_agrees_state_clock"] += x["executed"] is not None and x["executed"] == tm
                answer["call_result_success"] += "NOTIFY_SUCCESS" in ref.acts(after)
                answer["call_result_failure"] += "NOTIFY_FAILURE" in ref.acts(after)
                answer["call_missing_outcome"] += not ({"NOTIFY_SUCCESS", "NOTIFY_FAILURE"} & ref.acts(after))
            if confirm and negate:
                changes["reject"] += 1
                changes["reject_with_new_time"] += bool(v1)
                changes["reject_with_new_name"] += any(
                    a.get("slot") == "new_alarm_name" and a["act"] == "INFORM" for a in f["actions"])
                changes["reject_without_time_change"] += not y["correct"]
                changes["reject_no_correction_but_name"] += not y["correct"] and any(
                    a.get("slot") == "new_alarm_name" and a["act"] == "INFORM" for a in f["actions"])
            if len(v0) == len(v1) == 1 and confirm:
                changes["adjacent_pair"] += 1
                changes["unequal_clocks"] += v0 != v1
                changes["equal_clocks"] += v0 == v1
                changes["correction_disagrees"] += (v0 != v1) != y["correct"]
            if y["correct"]:
                changes["correction"] += 1
                changes["correction_without_rejection"] += y["reply"] != "reject"
                changes["correction_vs_earlier_user"] += last is not None and last != tm
            if bound:
                by_slot = {z for s in raw_slot for z in active_alias.get(s, ())}
                literal = canonical(raw_slot)
                binding["state_supported_by_current_or_prior_alias"] += by_slot == {tm}
                binding["state_ambiguous_alias"] += len(by_slot) > 1
                binding["state_lacks_alias_match"] += not by_slot
                binding["state_disagrees_all_aliases"] += bool(by_slot and tm not in by_slot)
                binding["state_literal_agrees"] += bool(literal and tm in literal)
                binding["state_literal_conflict"] += bool(literal and tm not in literal)
                binding["state_direct_conflict"] += bool(v1 and v1 != {tm})
                binding["state_changed_without_direct_time"] += bool(last and tm != last and not v1)
                binding["out_of_three_categories"] += not (x["direct"] or x["carry"] or x["finished"])
                binding["prior_system_clock_available"] += v0 == {tm}
                if not (x["direct"] or x["carry"] or x["finished"]):
                    binding["residual_after_add"] += done
                    binding["residual_after_failed_add"] += "NOTIFY_FAILURE" in before
                    binding["residual_has_new_name"] += any(
                        a.get("slot") == "new_alarm_name" and a["act"] == "INFORM" for a in f["actions"])
                binding["bound_after_offer"] += "OFFER_INTENT" in before
                if x["carry"]:
                    binding["carry_after_explicit_system_time"] += v0 == {tm}
                    binding["carry_with_changed_prompt_time"] += bool(v0 and tm not in v0)
                    binding["carry_with_confirmation"] += confirm
                    gap["origin_missing" if age is None else "one" if age == 0 else "multiple"] += 1
            identity["service_input_turns"] += 1
            identity["multiple_user_frames"] += len(cur["frames"]) > 1
            identity["query_has_old_time_slot"] += y["intent"] == "query" and bool(raw_slot)
            identity["other_has_old_time_slot"] += y["intent"] == "other" and bool(raw_slot)
            if y["intent"] != "set":
                active_alias.clear()
            last = tm if y["intent"] == "set" else None
            age = 0 if v1 and bound else age + 1 if age is not None and bound else None
        if step:
            episodes["no_add" if count == 0 else "one_add" if count == 1 else "multiple_add"] += 1
    for group in ambiguous_contexts.values():
        if len({is_target for is_target, _, _ in group}) < 2:
            continue
        alternative["cross_service_groups"] += 1
        alternative["target_rows"] += sum(flag for flag, _, _ in group)
        alternative["target_closing_rows"] += sum(flag and ends for flag, ends, _ in group)
        alternative["affected_true_calls"] += sum(call for _, _, call in group)
    data.need(len(records) == 24363 and len(service_rows) == 229, "population drift")
    baseline_keys = ("dialogues user_turns target_dialogues target_turns nontarget_turns set query other "
                     "bound unresolved_time direct repeated carry distant confirmed accept reject correction "
                     "commit commit_unknown_time commit_without_user_confirmation before_call finished "
                     "commit_without_active_set").split()
    binding["cross_dialogue_aliases"] = len(aliases)
    binding["alias_with_multiple_canonical_times"] = sum(len(v) > 1 for v in aliases.values())
    data.need(sum(episodes.values()) == all_stats["target_dialogues"], "dialogue accounting")
    data.need(answer["commit"] == all_stats["commit"], "call accounting")
    data.need(binding["state_supported_by_current_or_prior_alias"] == all_stats["bound"], "alias support")
    data.need(answer["commit_without_service_frame"] == 0, "call outside scope")
    return dict(schema="sgd.dev.label.audit.v1", split="dev", source=SOURCE,
                dependencies=PINS, population={k: all_stats[k] for k in baseline_keys},
                service=identity, transitions=edge, commits=answer, changes=changes,
                outcomes=notification, last_mode_cross_service=alternative,
                clocks=binding, carry_origin_gap=gap, episodes=episodes,
                all_user_ceilings=ceilings(records), target_subset_ceilings=ceilings(service_rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.cache), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
