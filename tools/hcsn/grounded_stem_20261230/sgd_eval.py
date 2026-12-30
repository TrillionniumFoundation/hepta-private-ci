"""Causal, turn-level Google SGD evaluation. Predictions and labels are separate commands."""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sgd_data as sd

HOURS = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
FIELDS = {"intent", "time", "reply", "correct", "commit"}
MODES = ("history", "last", "current")
need = sd.need


def validate(y):
    need(type(y) is dict and set(y) == FIELDS, "prediction keys")
    need(y["intent"] in ("set", "query", "other", None), "bad intent")
    need(y["time"] is None or type(y["time"]) is str and HOURS.fullmatch(y["time"]),
         "time must be HH:MM, 24-hour ASCII")
    need(y["reply"] in ("accept", "reject", None), "bad reply")
    need(type(y["correct"]) is bool and type(y["commit"]) is bool, "boolean required")
    return y


def inputs(dialogue, mode):
    # Do not inspect frames, services, IDs or the number of later turns here.
    history = []
    for turn in dialogue["turns"]:
        speaker, text = turn["speaker"], turn["utterance"]
        need(speaker in ("USER", "SYSTEM") and isinstance(text, str), "turn shape")
        if speaker == "USER":
            old = history if mode == "history" else history[-1:] if mode == "last" else []
            yield sd.encode([old, text]) + b"\n"
        history.append((speaker, text))


def dataset(args):
    return sd.stream(args.cache, args.split, args.shards, args.limit)


def contract(args, mode):
    sd.names(args.split, args.shards)
    need(args.limit is None or args.split == "train" and args.limit > 0, "invalid limit")
    need(mode in MODES, "mode")
    return dict(protocol="hepta.sgd.v1", split=args.split, shards=args.shards,
                limit=args.limit, mode=mode, manifest=sd.PIN,
                evaluator=sd.digest(Path(__file__).read_bytes()),
                worker=sd.digest((HERE / "sgd_worker.py").read_bytes()),
                reader=sd.digest((HERE / "sgd_data.py").read_bytes()))


@contextmanager
def process(model):
    cmd = [sys.executable, "-ISB", str(HERE / "sgd_worker.py"), str(model.resolve())]
    with tempfile.TemporaryDirectory() as folder:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, cwd=folder) as child:
            try:
                def predict(payload):
                    child.stdin.write(payload)
                    child.stdin.flush()
                    line = child.stdout.readline(4097)
                    need(0 < len(line) <= 4096 and line.endswith(b"\n"),
                         "worker failed or malformed output")
                    return validate(json.loads(line))

                yield predict
                child.stdin.close()
                need(child.wait(timeout=30) == 0 and not child.stdout.read(1),
                     "worker exit status")
            finally:
                if child.poll() is None:
                    child.kill()


def predict(args):
    meta = contract(args, args.mode)
    model = sd.digest(args.model.read_bytes())
    start = time.monotonic()
    n, m, sha = 0, 0, hashlib.sha256()
    with args.out.open("xb") as f, process(args.model) as call:
        f.write(sd.encode({"config": meta, "model": model}) + b"\n")
        for dialogue in dataset(args):
            m += 1
            for payload in inputs(dialogue, args.mode):
                sha.update(payload)
                f.write(sd.encode(call(payload)) + b"\n")
                n += 1
        need(n and model == sd.digest(args.model.read_bytes()), "empty stream or model drift")
        f.write(sd.encode({"n": n, "dialogues": m, "inputs": sha.hexdigest()}) + b"\n")
    return dict(**meta, model=model, predictions_sha256=sd.digest(args.out.read_bytes()),
                dialogues=m, user_turns=n, elapsed_seconds=round(time.monotonic()-start, 3))

def canonical(value):
    """Strict canonical service time. Never infer AM/PM from external context."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"([0-9]{1,2}):([0-5][0-9])", value.strip())
    if not match or int(match[1]) >= 24:
        return None
    return f"{int(match[1]):02d}:{match[2]}"


def frame(turn, service):
    hits = [f for f in turn.get("frames", []) if f["service"] == service]
    need(len(hits) <= 1, "multiple target frames")
    return hits[0] if hits else {}


def acts(f):
    return {a["act"] for a in f.get("actions", [])}


def clock_actions(f, field):
    return [a for a in f.get("actions", []) if a.get("slot") == field
            and a.get("canonical_values")]


def one(values):
    values = set(values) - {None}
    return next(iter(values)) if len(values) == 1 else None


def references(dialogue, split):
    # This function is called only by the scoring and train statistics commands.
    if split == "train":
        service, field, add, queries = "Calendar_1", "event_time", "AddEvent", {"GetEvents", "GetAvailableTime"}
    else:
        service, field, add, queries = "Alarm_1", "new_alarm_time", "AddAlarm", {"GetAlarms"}
    turns = dialogue["turns"]
    old, prev, aliases = None, {}, {}
    for j, turn in enumerate(turns):
        f = frame(turn, service)
        clocks = clock_actions(f, field)
        for a in clocks:
            for text, value in zip(a.get("values", []), a["canonical_values"]):
                if canonical(value) is not None:
                    aliases.setdefault(text, set()).add(canonical(value))
        if turn["speaker"] == "SYSTEM":
            prev = f
            if f.get("service_call", {}).get("method") == add:
                old = None  # End the transaction. Preserve aliases while annotated state survives.
            continue
        state = f.get("state", {})
        label = state.get("active_intent", "NONE")
        intent = ("set" if label == add else "query" if label in queries
                  else "other" if f else None)
        confirm = "CONFIRM" in acts(prev)
        refacts = acts(f)
        reply = ("reject" if confirm and "NEGATE" in refacts else
                 "accept" if confirm and "AFFIRM" in refacts else None)
        # Service responses define evaluation truth, never an input to this or any earlier prediction.
        nxt = turns[j + 1] if j + 1 < len(turns) else {}
        call = frame(nxt, service).get("service_call", {}) if nxt.get("speaker") == "SYSTEM" else {}
        commit = call.get("method") == add
        executed = canonical(call.get("parameters", {}).get(field)) if commit else None
        slot = state.get("slot_values", {}).get(field, []) if intent == "set" else []
        # Only the current and previous annotated actions can canonicalize an alias.
        # Use a fresh, explicit user assignment first. Conflicting alternatives remain unresolved.
        direct = one(canonical(v) for a in clocks for v in a["canonical_values"])
        resolved = one(one(aliases.get(v, set())) or canonical(v) for v in slot)
        tm = (direct or resolved) if slot else None
        proposed = one(canonical(v) for a in clock_actions(prev, field) for v in a["canonical_values"]) if confirm else None
        earlier = proposed or old
        finished = (prev.get("service_call", {}).get("method") == add
                    and not {"INFORM_INTENT", "INFORM"}.intersection(refacts))
        changed = bool(tm and earlier and tm != earlier and direct == tm)
        same = bool(tm and earlier and tm == earlier and direct == tm)
        carried = bool(tm and not clocks and old == tm)
        y = dict(intent=intent, time=tm, reply=reply, correct=changed, commit=commit)
        yield y, dict(unknown=bool(slot and tm is None), bound=bool(slot),
                      direct=bool(clocks and tm), repeated=same, carry=carried,
                      distant=carried and not clock_actions(prev, field),
                      confirmed=confirm, executed=executed,
                      early=bool(intent == "set" and not commit and not finished), finished=finished)
        # Fresh dialogue-local state. A change of service, completed call or
        # inactive intent ends the previous pending binding.
        old = tm if intent == "set" else None
        if intent != "set":
            aliases = {}
        prev = {}


def evaluation_stats():
    return Counter({key: 0 for key in (
        "dialogues user_turns target_dialogues target_turns nontarget_turns "
        "service_hit service_false_positive set query other intent_hit target_intent_hit "
        "set_hit query_hit other_hit set_pred query_pred other_pred finished "
        "finished_extra_commit commit_without_active_set incorrect_binding_on_commit "
        "time_missing unconfirmed_extra_commit "
        "bound unresolved_time time_hit time_extra direct repeated carry carry_hit distant distant_hit "
        "confirmed accept reject accept_hit reject_hit reply_false_positive correction correction_hit "
        "correction_false_positive commit commit_hit commit_false_positive before_call before_call_false_positive "
        "commit_unknown_time commit_and_time_hit binding_on_reference_call "
        "commit_after_reject commit_without_user_confirmation commit_without_reference "
        "exact_turn exact_target_turn exact_dialogue exact_target_dialogue exact_target_dialogue_all_turns"
    ).split()})


def accumulate(counts, pairs):
    target_seen = False
    all_ok, target_ok = True, True
    counts["dialogues"] += 1
    for (y, x), p in pairs:
        counts["user_turns"] += 1
        target = y["intent"] is not None
        target_seen |= target
        counts["target_turns" if target else "nontarget_turns"] += 1
        if target:
            counts[y["intent"]] += 1
        for k in ("bound", "direct", "repeated", "carry", "distant", "confirmed", "finished"):
            counts[k] += int(x[k])
        counts["unresolved_time"] += int(x["unknown"])
        counts["correction"] += int(y["correct"])
        counts["commit"] += int(y["commit"])
        counts["commit_unknown_time"] += int(y["commit"] and not x["executed"])
        counts["commit_without_user_confirmation"] += int(y["commit"] and y["reply"] != "accept")
        counts["commit_without_active_set"] += int(y["commit"] and y["intent"] != "set")
        counts["before_call"] += int(x["early"])
        if y["reply"]:
            counts[y["reply"]] += 1
        if p is None:
            continue
        detected = p["intent"] is not None
        counts["service_hit" if target else "service_false_positive"] += int(detected)
        match = p["intent"] == y["intent"]
        if detected:
            counts[p["intent"] + "_pred"] += 1
        if match and target:
            counts[y["intent"] + "_hit"] += 1
        counts["intent_hit"] += int(match)
        counts["target_intent_hit"] += int(target and match)
        equal = match and p["time"] == y["time"] and not x["unknown"]
        counts["time_hit"] += int(x["bound"] and equal)
        counts["time_missing"] += int(x["bound"] and p["time"] is None)
        counts["time_extra"] += int(not x["bound"] and p["time"] is not None)
        for key in ("carry", "distant"):
            counts[key + "_hit"] += int(x[key] and equal)
        if p["reply"] and p["reply"] != y["reply"]:
            counts["reply_false_positive"] += 1
        if y["reply"] and p["reply"] == y["reply"]:
            counts[y["reply"] + "_hit"] += 1
        if p["correct"]:
            counts["correction_hit" if y["correct"] else "correction_false_positive"] += 1
        if p["commit"]:
            counts["commit_hit" if y["commit"] else "commit_false_positive"] += 1
            counts["commit_after_reject"] += int(y["reply"] == "reject")
            counts["commit_without_reference"] += int(not target)
            counts["before_call_false_positive"] += int(x["early"])
            counts["finished_extra_commit"] += int(x["finished"])
            counts["unconfirmed_extra_commit"] += int(not y["commit"] and y["reply"] != "accept")
        binding = p["intent"] == "set" and x["executed"] is not None and p["time"] == x["executed"]
        counts["commit_and_time_hit"] += int(y["commit"] and p["commit"] and binding)
        counts["incorrect_binding_on_commit"] += int(y["commit"] and p["commit"] and not binding)
        counts["binding_on_reference_call"] += int(y["commit"] and binding)
        exact = p == y and not x["unknown"] and (not y["commit"] or binding)
        counts["exact_turn"] += int(exact)
        counts["exact_target_turn"] += int(target and exact)
        all_ok &= exact
        target_ok &= exact or not target
    counts["target_dialogues"] += int(target_seen)
    counts["exact_dialogue"] += int(all_ok)
    counts["exact_target_dialogue"] += int(target_seen and target_ok)
    counts["exact_target_dialogue_all_turns"] += int(target_seen and all_ok)


def train_stats(args):
    need(args.split == "train", "statistics command is train only")
    counts = evaluation_stats()
    for dialogue in dataset(args):
        accumulate(counts, ((record, None) for record in references(dialogue, "train")))
    keys = ("dialogues user_turns target_dialogues target_turns nontarget_turns "
            "set query other bound unresolved_time direct repeated carry distant "
            "confirmed accept reject correction commit commit_unknown_time "
            "commit_without_user_confirmation before_call finished commit_without_active_set").split()
    return {key: counts[key] for key in keys}


def score(args):
    # Pin the complete byte stream before inspecting any label.
    raw = args.pred.read_bytes()
    need(sd.digest(raw) == args.sha256, "prediction SHA256 mismatch")
    lines = io.BytesIO(raw)
    header = json.loads(lines.readline())
    mode = header["config"]["mode"]
    need(header["config"] == contract(args, mode), "configuration mismatch")
    need(set(header) == {"config", "model"} and re.fullmatch(r"[0-9a-f]{64}", header["model"]),
         "bad header")
    sha = hashlib.sha256()
    counts = evaluation_stats()
    for dialogue in dataset(args):
        def rows():
            for payload, truth in zip(inputs(dialogue, mode), references(dialogue, args.split), strict=True):
                sha.update(payload)
                yield truth, validate(json.loads(lines.readline()))
        accumulate(counts, rows())
    end = json.loads(lines.readline())
    need(not lines.read() and end == {"n": counts["user_turns"], "dialogues": counts["dialogues"],
                                      "inputs": sha.hexdigest()}, "input digest or count mismatch")
    return dict(**header, predictions_sha256=args.sha256, counts=dict(counts))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("fetch", "stats", "predict", "score"):
        cmd = subs.add_parser(action)
        cmd.add_argument("--cache", type=Path, required=True)
        cmd.add_argument("--split", choices=sorted(sd.SIZES), required=True)
        cmd.add_argument("--shards", type=int)
        if action != "fetch":
            cmd.add_argument("--limit", type=int)
        if action == "predict":
            cmd.add_argument("--model", type=Path, required=True)
            cmd.add_argument("--mode", choices=MODES, required=True)
            cmd.add_argument("--out", type=Path, required=True)
        if action == "score":
            cmd.add_argument("--pred", type=Path, required=True)
            cmd.add_argument("--sha256", required=True)
    args = parser.parse_args()
    if args.action == "fetch":
        data = sd.fetch(args.cache, args.split, args.shards)
    elif args.action == "stats":
        data = train_stats(args)
    elif args.action == "predict":
        data = predict(args)
    else:
        data = score(args)
    print(json.dumps(data, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
