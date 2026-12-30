"""BiToD pre-call evaluation. Standard library. Never performs a booking."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request

REVISION = "a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff"
SOURCE = "https://raw.githubusercontent.com/HLTCHKUST/BiToD/" + REVISION + "/data/"
PINS = {
    "en_test.json": (10667564, "ddebade1f23bfa06fcba3b725b91b0a2ea0fdcd3"),
    "en_train.json": (69622684, "c181a274eb559637d8c623f3ee7d7ce1dced709f"),
    "en_valid.json": (6897182, "73a3d3c46416a043844f8a9410d9f2809bd76246"),
    "zh_test.json": (11034779, "84b02053bd0c4d01f5844d32be4217984811d08f"),
    "zh_train.json": (68490411, "224e25334e3f9b95832ab3d19e84d2b7f9e23a59"),
    "zh_valid.json": (6234896, "69e10066797c62e9608a47011dec4de584839248"),
}
TRAIN_SHA256 = {
    "en_train.json": "3a29e4cf91248c7f047f6b7c9f880dce7332802c76e240a74024a26640bcd082",
    "zh_train.json": "548ae42f32f8b7387389772bb28889117d03aa506fef31098f6daaa0df6a5e1b",
}
FIELDS = ("intent", "name", "date", "time", "people", "rooms", "nights", "reply", "correct", "commit")
SLOTS = FIELDS[1:7]
BOOKING = {
    "restaurants_en_US_booking": "restaurant", "restaurants_zh_CN_booking": "restaurant",
    "hotels_en_US_booking": "hotel", "hotels_zh_CN_booking": "hotel",
    "餐馆预订": "restaurant", "宾馆预订": "hotel"
}
BLANK = dict.fromkeys(FIELDS)
BLANK.update(correct=False, commit=False)


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def compact(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(name, raw):
    n, obj = PINS[name]
    require(len(raw) == n, "source byte length mismatch")
    h = hashlib.sha1(f"blob {n}\0".encode())
    h.update(raw)
    require(h.hexdigest() == obj, "wrong Git object")
    sha = digest(raw)
    if name in TRAIN_SHA256:
        require(sha == TRAIN_SHA256[name], "unexpected development data")
    return {"path": "data/" + name, "git_blob": obj, "sha256": sha, "bytes": n}


def fetch(path):
    require(path.name in PINS, "source not pinned")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with urllib.request.urlopen(SOURCE + path.name, timeout=120) as r:
            require(r.status == 200, "incomplete download")
            raw = r.read(PINS[path.name][0]+1)
        identity(path.name, raw)
        with path.open("xb") as out:
            out.write(raw)
    return identity(path.name, path.read_bytes())


def dataset(path, limit):
    raw = path.read_bytes()
    pin = identity(path.name, raw)
    corpus = json.loads(raw)
    require(isinstance(corpus, dict), "BiToD mapping required")
    if limit is not None:
        require(path.name.endswith("_train.json") and 0 < limit <= len(corpus), "use full evaluation splits")
    return pin, list(corpus.values())[:limit]


def visible(dialogues):
    """The inference path has no dependence on labels, future actions or outcomes."""
    for d in dialogues:
        history = []
        for e in d["Events"]:
            if e["Agent"] == "User":
                yield [history.copy(), e["Text"]]
                history.append(["USER", e["Text"]])
            elif e["Agent"] == "Wizard" and e["Actions"] != "query":
                history.append(["SYSTEM", e["Text"]])
            else:
                require(e["Agent"] in ("Wizard", "KnowledgeBase"), "unknown speaker")


EN_NUMS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
           "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
WORDS = {w: n for n, w in enumerate(EN_NUMS)}
WORDS.update({f"twenty {w}": 20 + n for n, w in enumerate(EN_NUMS[1:10], 1)})
WORDS.update({"thirty":30, "thirty one":31})
CH_DIGIT = {v:k for k,v in enumerate("零一二三四五六七八九")}
CH_DIGIT.update({"〇":0, "两":2, "兩":2})
MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
DATES = {"今天":"today", "今日":"today", "明天":"tomorrow", "明日":"tomorrow",
         "后天":"day after tomorrow", "昨天":"yesterday"}
DATES.update({p + d: DAYS[n] for p in ("周","星期","礼拜")
              for n,d in enumerate("一二三四五六日")})
DATES.update({p+"天":"sunday" for p in ("周","星期","礼拜")})
DATE_STRINGS = set(DATES.values())


def norm(x):
    return unicodedata.normalize("NFKC", str(x)).strip().casefold()


def name_key(x):
    return "".join(norm(x).split())


def integer(x):
    s = norm(x).replace("-", " ")
    if s.isdecimal():
        return int(s)
    if s in WORDS:
        return WORDS[s]
    if s and all(t in CH_DIGIT for t in s):
        return int("".join(str(CH_DIGIT[t]) for t in s))
    if s.count("十") == 1:
        left, right = s.split("十")
        if (not left or left in CH_DIGIT) and (not right or right in CH_DIGIT):
            return 10*CH_DIGIT.get(left, 1) + CH_DIGIT.get(right, 0)
    raise ValueError("unknown numeric reference")


def calendar_day(mm, dd):
    m, d = integer(mm), integer(dd)
    require(1 <= m <= 12 and 1 <= d <= 31, "out-of-range date parts")
    # Preserve February 30, etc., if present in source. This benchmark checks
    # the submitted month-day, not calendar validity or a year never supplied.
    return f"{m:02}-{d:02}"


def canonical_date(raw):
    s = norm(raw)
    if s in DATES:
        return DATES[s]
    if s in DATE_STRINGS:
        return s
    match = re.fullmatch(r"(.+)月(.+?)[日号]?", s)
    if match:
        return calendar_day(*match.groups())
    match = re.fullmatch(r"(\d{1,2})[-/](\d{1,2})", s)
    if match:
        return calendar_day(*match.groups())
    mon = [n for n, m in enumerate(MONTHS,1) if m in s or m[:3] in s]
    digits = re.findall(r"[0-9]+", s)
    if len(mon) == len(digits) == 1:
        return calendar_day(mon[0], digits[0])
    raise ValueError("unsupported date")


def canonical_time(raw):
    s = norm(raw)
    mer = 0 if re.search("am|morning|上午|早上|凌晨", s) else (
          1 if re.search("pm|afternoon|evening|night|晚上|下午|中午", s) else None)
    values = re.findall(r"[0-9]+|[零〇一二三四五六七八九十两]+", s)
    require(1 <= len(values) <= 2, "invalid time reference")
    hh = integer(values[0])
    mm = integer(values[1]) if len(values) == 2 else (30 if "半" in s else 0)
    if mer is not None and 1 <= hh <= 12:
        hh = hh % 12 + mer*12
    require(0 <= hh <= 23 and 0 <= mm <= 59, "time out of range")
    return f"{hh:02}:{mm:02}"


ALIASES = {"名字":"name","时间":"time","预订日期":"date","人数":"number_of_people",
           "预订日":"start_day","预订月":"start_month","预订天数":"number_of_nights","房间数":"number_of_rooms"}
RAW_KEYS = ("name","time","date","number_of_people","start_month","start_day",
            "number_of_rooms","number_of_nights")


UNRESOLVED = object()


def slot_record(slots, *, api=False):
    values = {}
    for k,v in slots.items():
        k = ALIASES.get(k, k)
        if k not in RAW_KEYS:
            continue
        if isinstance(v,dict):
            require(v.get("relation") in ("equal_to","等于"), "non-equality booking constraint")
            v = v["value"]
        if isinstance(v,list):
            require(len(v) == 1, "nonscalar booking constraint")
            v = v[0]
        if isinstance(v, str):
            wrapped = re.fullmatch(r"(?:api\.equal_to|等于)\((.*)\)", v, re.S)
            if wrapped:
                v = wrapped.group(1)
        values[k] = v
    out = dict.fromkeys(SLOTS)
    if "name" in values:
        out["name"] = values["name"]
    if "time" in values:
        out["time"] = canonical_time(values["time"])
    if "date" in values:
        out["date"] = canonical_date(values["date"])
    if "start_month" in values or "start_day" in values:
        out["date"] = calendar_day(values["start_month"], values["start_day"])
    for k in ("people","rooms","nights"):
        if "number_of_"+k in values:
            try:
                out[k] = integer(values["number_of_"+k])
            except ValueError:
                if not api:
                    raise
                out[k] = UNRESOLVED
    return out


def identical(k, a, b):
    if k == "name" and a is not None and b is not None:
        return name_key(a) == name_key(b)
    return a == b


def references(dialogues):
    """Build references in the separate score phase; never called by predict."""
    for d in dialogues:
        ev = d["Events"]
        last = BLANK
        previous = None
        seen_booking = False
        for i,e in enumerate(ev):
            if e["Agent"] != "User":
                continue
            now = e["active_intent"]
            kind = BOOKING.get(now)
            target = dict(BLANK, intent=kind)
            if kind:
                target.update(slot_record(e["state"][now]))
            before = ev[i-1] if i else None
            require(not i or (before["Agent"] == "Wizard" and before["Actions"] != "query"),
                    "unhandled previous speaker")
            acts = {x["act"] for x in e["Actions"]}
            pre = {x["act"] for x in before["Actions"]} if before else set()
            if "confirm" in pre and kind:
                require(not {"affirm","negate"} <= acts, "ambiguous reply acts")
                target["reply"] = ("accept" if "affirm" in acts else
                                   "reject" if "negate" in acts else None)
            target["correct"] = bool(kind and last["intent"] == kind and any(
                last[k] is not None and target[k] is not None and
                not identical(k,last[k],target[k]) for k in SLOTS))
            q, ok = None, None
            end = i+1
            while end < len(ev):
                nxt = ev[end]
                if nxt["Agent"] == "Wizard" and nxt["Actions"] == "query":
                    api_kind = BOOKING.get(nxt["API"])
                    if api_kind:
                        require(q is None, "multiple bookings per user")
                        flat = {}
                        for constraint in nxt["Constraints"]:
                            require(not set(flat).intersection(constraint), "duplicate API argument")
                            flat.update(constraint)
                        q = {"intent":api_kind, **slot_record(flat,api=True)}
                elif nxt["Agent"] == "KnowledgeBase":
                    if q is not None:
                        require(ok is None, "ambiguous KB outcome")
                        ok = int(nxt["TotalItems"]) > 0
                else:
                    break
                end += 1
            require(end < len(ev) and ev[end]["Agent"] == "Wizard", "missing visible reply")
            require(q is None or ok is not None, "missing booking outcome")
            target["commit"] = q is not None
            clean(target)
            tags = ["all",kind or "other"]
            if kind:
                tags.append("booking")
                if "goodbye" in acts:
                    tags.append("closing_still_active")
                if "confirm" in pre:
                    tags.append("after_confirm")
                if "request_update" in pre or "notify_fail" in pre:
                    tags.append("after_failure")
            if previous is not None and previous != now:
                tags.append("service_switch")
                if kind:
                    tags.append("switch_into_booking")
                if last["intent"]:
                    tags.append("switch_out_of_booking")
            if seen_booking and not kind:
                tags.append("other_after_booking")
            if target["correct"]:
                tags.append("changed_existing_slot")
            if q is not None:
                tags.extend(["call",q["intent"]+"_call","kb_hit" if ok else "kb_empty"])
                if any(v is UNRESOLVED for v in q.values()):
                    tags.append("call_unparseable_count")
                if not all(identical(k,v,target[k]) for k,v in q.items()):
                    tags.append("call_state_diff")
                if target["reply"] != "accept":
                    tags.append("call_without_annotated_accept")
            else:
                tags.append("no_call")
                if target["reply"] == "accept":
                    tags.append("accept_without_call")
            if target["reply"] == "reject":
                tags.append("explicit_refusal")
            yield target,q,tags
            last,previous = target,now
            seen_booking |= bool(kind)


def clean(pred):
    require(type(pred) is dict and set(pred) == set(FIELDS), "ten prediction keys required")
    require(pred["intent"] in ("restaurant","hotel",None), "intent value")
    require(pred["reply"] in ("accept","reject",None), "reply value")
    for k in ("commit","correct"):
        require(type(pred[k]) is bool, "boolean prediction required")
    for k in ("people","rooms","nights"):
        num = pred[k]
        require(num is None or (type(num) is int and num > 0), "positive count or null required")
    for k in ("name","date","time"):
        v = pred[k]
        require(v is None or (type(v) is str and 0 < len(v.strip()) <= 512), "nonempty slot or null required")
    return pred


def worker(args):
    # Inspect trusted source files before use. -I -S -B and a fresh cwd
    # separate import paths and inference inputs, not a security sandbox.
    spec = importlib.util.spec_from_file_location("private_candidate", args.model)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    sys.path[:0] = args.module_dir + [str(Path(args.model).parent)]
    with open(os.devnull, "w") as sink:
        with redirect_stdout(sink):
            spec.loader.exec_module(mod)
        for line in sys.stdin.buffer:
            history, utterance = json.loads(line)
            with redirect_stdout(sink):
                pred = clean(mod.predict(history, utterance))
                out = compact(pred).encode("utf-8") + b"\n"
            sys.stdout.buffer.write(out)
            sys.stdout.buffer.flush()


def forecast(args, docs):
    model = Path(args.model).resolve(strict=True)
    cmd = [sys.executable, "-ISB", str(Path(__file__).resolve()), "_worker", "--model", str(model)]
    for d in args.module_dir:
        cmd.extend(("--module-dir", str(Path(d).resolve(strict=True))))
    h = hashlib.sha256()
    inputs = hashlib.sha256()
    rows = 0
    model_sha = digest(model.read_bytes())
    with tempfile.TemporaryDirectory() as empty:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              cwd=empty, env={}, close_fds=True) as child:
            try:
                with args.out.open("xb") as f:
                    for item in visible(docs):
                        raw = compact(item).encode("utf-8") + b"\n"
                        inputs.update(raw)
                        child.stdin.write(raw)
                        child.stdin.flush()
                        line = child.stdout.readline(32769)
                        require(line.endswith(b"\n") and len(line) <= 32768, "incomplete/oversized prediction")
                        clean(json.loads(line))
                        h.update(line)
                        f.write(line)
                        rows += 1
                child.stdin.close()
                require(child.stdout.read(1) == b"" and child.wait(timeout=15) == 0, "extra output or worker failure")
            except BaseException:
                child.kill()
                raise
    require(digest(model.read_bytes()) == model_sha, "candidate changed during inference")
    return {"rows":rows, "model_sha256":model_sha, "prediction_sha256":h.hexdigest(),
            "input_sha256":inputs.hexdigest()}


def support(docs):
    groups = Counter()
    observed = Counter()
    states_vs_calls = Counter()
    for target,query,tags in references(docs):
        groups.update(tags)
        observed.update(k for k in SLOTS if target[k] is not None)
        if query:
            states_vs_calls.update(k for k,v in query.items() if not identical(k,target[k],v))
    return {"groups":dict(groups), "positive_slots":dict(observed),
            "state_query_mismatch_by_field":dict(states_vs_calls)}


def compare(docs, predictions):
    groups = defaultdict(Counter)
    fields = {k:Counter() for k in FIELDS}
    arguments = {k:Counter() for k in ("intent", *SLOTS)}
    steps = 0
    for (target,query,tags), pred in zip(references(docs), predictions, strict=True):
        clean(pred)
        correct = {k:identical(k, target[k], pred[k]) for k in FIELDS}
        steps += 1
        for k,score in fields.items():
            positive = bool(target[k]) if k in ("commit","correct") else target[k] is not None
            proposed = bool(pred[k]) if k in ("commit","correct") else pred[k] is not None
            score["total"] += 1
            score["exact"] += int(correct[k])
            score["positive"] += int(positive)
            score["positive_exact"] += int(positive and correct[k])
            score["proposed"] += int(proposed)
            score["spurious"] += int(proposed and not positive)
        request_exact = None
        unknown = False
        possible = False
        if query is not None:
            unknown = any(v is UNRESOLVED for v in query.values())
            possible = all(v is UNRESOLVED or identical(k,v,pred[k]) for k,v in query.items())
            request_exact = possible and not unknown
            for k,v in query.items():
                if v is UNRESOLVED:
                    arguments[k]["unresolved"] += 1
                elif v is not None:
                    arguments[k]["present"] += 1
                    arguments[k]["exact"] += int(identical(k,v,pred[k]))
                    arguments[k]["committed_exact"] += int(pred["commit"] and identical(k,v,pred[k]))
        for tag in tags:
            c = groups[tag]
            c["size"] += 1
            c["ten_exact"] += int(all(correct.values()))
            c["focus_exact"] += int(correct["intent"])
            c["state_exact"] += int(all(correct[k] for k in ("intent", *SLOTS)))
            c["authorized_reply_exact"] += int(correct["reply"])
            c["correction_exact"] += int(correct["correct"])
            c["call"] += int(query is not None)
            c["would_call"] += int(pred["commit"])
            c["early_or_extra_call"] += int(pred["commit"] and query is None)
            c["omitted_call"] += int(not pred["commit"] and query is not None)
            c["timely_call"] += int(pred["commit"] and query is not None)
            c["timely_wrong_arguments"] += int(pred["commit"] and query is not None and not possible)
            c["timely_possible_unresolved"] += int(pred["commit"] and possible and unknown)
            c["timely_exact_request"] += int(pred["commit"] and request_exact is True)
            c["would_call_without_source_accept"] += int(pred["commit"] and target["reply"] != "accept")
            c["would_call_without_own_accept"] += int(pred["commit"] and pred["reply"] != "accept")
    return {"rows":steps,"by_group":dict(groups), "by_field":fields, "call_arguments":arguments}


def score(args, docs):
    raw = args.out.read_bytes()
    sha = digest(raw)
    require(args.sha256 == sha, "prediction digest disagrees with seal")
    require(raw.endswith(b"\n"), "partial predictions")
    h = hashlib.sha256()
    for item in visible(docs):
        h.update(compact(item).encode("utf-8") + b"\n")
    require(args.input_sha256 == h.hexdigest(), "incorrect source prefix/order")
    predictions = (json.loads(line) for line in raw.splitlines())
    report = compare(docs, predictions)
    report.update(prediction_sha256=sha, input_sha256=h.hexdigest())
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="op",required=True)
    for op in ("fetch","predict","score","audit-train","_worker"):
        sub = sp.add_parser(op)
        if op != "_worker":
            sub.add_argument("--lang", choices=["en","zh"], required=True)
            sub.add_argument("--root", type=Path, default=Path(".private"))
            if op == "audit-train":
                sub.set_defaults(split="train")
            else:
                sub.add_argument("--split", choices=["train","valid","test"], required=True)
            if op != "fetch":
                sub.add_argument("--limit", type=int, help="only train, number of dialogues")
        if op in ("predict","_worker"):
            sub.add_argument("--model", required=True)
            sub.add_argument("--module-dir", action="append", default=[])
        if op in ("predict","score"):
            sub.add_argument("--out", type=Path, required=True, help="private prediction JSONL")
        if op == "score":
            sub.add_argument("--sha256", required=True, help="previously sealed prediction SHA-256")
            sub.add_argument("--input-sha256", required=True, help="sealed input SHA-256")
    args = p.parse_args()
    os.umask(0o077)
    if args.op == "_worker":
        return worker(args)
    path = args.root / (args.lang+"_"+args.split+".json")
    metadata = {"mode":args.op, "revision":REVISION, "authority":"DENY_ALL"}
    if args.op == "fetch":
        metadata["source"] = fetch(path)
    else:
        pin,docs = dataset(path,args.limit)
        metadata.update(source=pin,dialogues=len(docs),limit=args.limit)
        if args.op == "predict":
            metadata.update(forecast(args,docs))
        elif args.op == "score":
            metadata.update(score(args,docs))
        else:
            metadata.update(support(docs))
    print(compact(metadata))


if __name__ == "__main__":
    main()
