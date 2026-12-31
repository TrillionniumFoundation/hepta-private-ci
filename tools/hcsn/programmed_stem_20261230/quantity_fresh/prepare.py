"""Build local sealed inputs from upstream files only. No model, API, or prediction input."""
from pathlib import Path
from fractions import Fraction
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET
import argparse
import ast
import hashlib
import json
import os
import re
import unicodedata

D = Path(__file__).resolve().parent
SOURCES = json.loads((D / "ORIGINS.json").read_bytes())
OLD = ["work/sv/SVAMP.json", "work/revise/ASDiv.xml", "work/frames/aggregate.json",
       "work/gsm/test.jsonl", "engine/quantity_challenge/questions.json",
       "engine/confluence_transfer/simulate.py", "engine/quantity_language/dev.py",
       "engine/story_frames/check.py"]
COUNTS = (1000, 2305, 1492, 1319, 180, 10, 33, 10)
NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")
SUFFIX = r"(?:kg|km|cm|mm|km/h|mph|miles?|hours?|hrs?|days?|years?|minutes?|mins?|seconds?|secs?|weeks?|months?|meters?|metres?|kilometers?|kilometres?|liters?|litres?|dollars?|rupees?|coins?|cents?|m|g|l|ft|feet|inches|pounds?|lbs?)"
VALUE = re.compile(r"(\$|rs\.?|₹|£)?\s*([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+|[0-9]+\s*/\s*[0-9]+))\s*(" + SUFFIX + r")?", re.I)
TOPIC = re.compile(
    r"\b(?:buy|buys|buying|bought|sells?|selling|sold|purchased?|market|shops?|price[ds]?|costs?|"
    r"charges?|paid|pays?|payment|spen[td]s?|accounts?|earns?|salar(?:y|ies)|money|profit|loss|"
    r"invest(?:ed|s|ment)?|interest|discount|tax|income|wages?|rent|rupees?|dollars?|rs|"
    r"km|kilomet(?:er|re)s?|met(?:er|re)s?|miles?|distance|speed|mph|run(?:s|ning)?|walk(?:s|ed|ing)?|"
    r"trave(?:ls?|ll?ed|ll?ing)|drives?|cars?|buses|bus|trains?|boats?|journey|"
    r"kg|grams?|kilograms?|lit(?:er|re)s?|gallons?|weight|water|milk|mixture|tanks?|pipes?|"
    r"hours?|minutes?|days?|months?|years?|age[ds]?|weeks?|seconds?|old|"
    r"pe(?:rson|ople)|adults?|boys?|girls?|students?|children|class|workers?|men|women|man|woman|"
    r"production|makes?|made|jobs?|machines?|works?|working|tasks?|factory|population|"
    r"average|scores?|marks?|exam(?:ination)?s?|books?|fruit|apples?|coins?|balls?|bags?|"
    r"boxes|box|tickets?|sales?|ratio|percent(?:age)?)\b|[$£₹]", re.I)
SKIP = re.compile(
    r"\b(?:options?|choices?|following|statements?|possible|cannot|could|must be true|"
    r"approximately|nearest|closest|rounded|round off|estimate|approx|figure|diagram|shown|graph|chart|table|"
    r"probability|probable|chance|permutations?|combinations?|ways|arrang(?:e|ed|ement)|"
    r"divisible|integer|digits?|prime|remainder|lcm|hcf|gcd|equation|triangle|circle|polygon|"
    r"radius|area|volume|rectangle|angles?|degrees?|logarithm|square root|fraction|"
    r"what percent(?:age)?|how many percent|percentage|percent|per cent)\b|[%＝=√π^]|_{2,}", re.I)
ZH_SKIP = re.compile(
    r"图中|如图|下图|看图|图示|下表|表中|图表|下面|下列|选项|选择|正确的是|是否|能否|"
    r"判断|分别|百分之几|百分率|成数|几成|百分比|准确到|精确到|保留|四舍五入|估计|大约|约是|近似|"
    r"周长|面积|体积|圆周|三角形|正方形|长方形|直径|半径|质数|因数|公倍数|余数|"
    r"几分之几|可能性|概率|几种|排列|组合|简算|脱式|解方程|算式|[=√π^]|_{2,}")


def need(x, message="inconsistent input"):
    if not x:
        raise ValueError(message)


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def norm(t):
    return unicodedata.normalize("NFKC", t).casefold()


def basic(q, lang):
    z = norm(q)
    if lang == "en":
        if len(re.findall("[a-z]+", z)) < 9 or not NUMBER.search(z):
            return "short_or_symbolic"
        if z.count("?") != 1 and not (z.count("?") == 0 and re.search(r"\b(find|calculate|determine)\b", z)):
            return "question_boundary"
        if SKIP.search(z):
            return "excluded_form"
        if not TOPIC.search(z):
            return "topic"
    else:
        if len(re.findall(r"[\u4e00-\u9fff]", z)) < 9 or not NUMBER.search(z):
            return "short_or_symbolic"
        if z.count("?") != 1:
            return "question_boundary"
        if ZH_SKIP.search(z):
            return "excluded_form"
        if not re.search(r"多少|几|多长|多重|多高|多远|多大", z):
            return "topic"
    return None


def numeric(token):
    # Reject locale-dependent grouping, mixed numbers, degrees, percentages and unsupported units.
    z = norm(token).strip().replace("−", "-")
    z = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", z)
    m = VALUE.fullmatch(z)
    if m is None:
        return None
    prefix, digits, suffix = m.groups()
    try:
        value = Fraction(re.sub(r"\s", "", digits))
    except (ValueError, ZeroDivisionError):
        return None
    return value, ((prefix or "").rstrip("."), suffix or "")


def options(row):
    items = row["options"]
    if len(items) != 5:
        return None
    out = {}
    units = set()
    for label, s in zip("ABCDE", items):
        m = re.fullmatch(r"\s*([A-E])\s*[).:]\s*(.+?)\s*", s)
        if not m or m[1] != label:
            return None
        parsed = numeric(m[2])
        if parsed is None:
            return None
        value, unit = parsed
        out[label] = value
        units.add(unit)
    if len(set(out.values())) != 5 or len(units) != 1:
        return None
    return out


def old(root):
    meta = {}
    texts = []
    for i, name in enumerate(OLD):
        raw = (root / name).read_bytes()
        if i == 0:
            items = [x["Body"] + " " + x["Question"] for x in json.loads(raw)]
        elif i == 1:
            items = [(x.findtext("Body") or "") + " " + (x.findtext("Question") or "")
                     for x in ET.fromstring(raw).findall(".//Problem")]
        elif i == 2:
            items = [x["sQuestion"] for x in json.loads(raw)]
        elif i == 3:
            items = [json.loads(x)["question"] for x in raw.splitlines()]
        elif i == 4:
            items = json.loads(raw)
        else:
            # Source literal questions only. Do not import, invoke, or score a previous reader.
            items = sorted({v.value for v in ast.walk(ast.parse(raw))
                       if isinstance(v, ast.Constant) and type(v.value) is str and 8 <= len(v.value) <= 1600
                       and re.search("[?？]", v.value) and re.search("[0-9]", v.value)
                       and re.search("[a-zA-Z\u4e00-\u9fff]", v.value)
                       and not any(c in v.value for c in ("\\", "?:", "(?", "[0", "{", "^"))})
        need(len(items) == COUNTS[i], "previous panel count")
        meta[name] = dict(count=len(items), source=h(raw), projection=h(packed(items)))
        texts.extend(items)
    return meta, texts


def signature(q):
    z = norm(q)
    z = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", z)
    numbers = tuple(str(Fraction(s)) for s in NUMBER.findall(z))
    if len(numbers) < 4 or len(set(numbers)) < 3:
        numbers = ()
    actual = "".join(c for c in z if c.isalnum())
    mask = "".join(c for c in NUMBER.sub("#", z) if c.isalnum() or c == "#")
    return actual, mask, numbers


class Index:
    def __init__(self):
        self.exact = set()
        self.mask = set()
        self.numeric = set()
        self.post = defaultdict(list)
        self.sizes = []

    def add(self, sig):
        a, b, nums = sig
        self.exact.add(a)
        self.mask.add(b)
        if nums:
            self.numeric.add(nums)
        for i, s in enumerate((a,b)):
            grams = {s[j:j+3] for j in range(len(s)-2)}
            for g in grams:
                self.post[(i,g)].append(len(self.sizes))
            self.sizes.append(len(grams))

    def match(self, sig):
        a,b,nums = sig
        if a in self.exact:
            return "exact"
        if b in self.mask:
            return "template"
        if nums in self.numeric:
            return "number_order"
        for i, s in enumerate((a,b)):
            grams = {s[j:j+3] for j in range(len(s)-2)}
            if not grams:
                continue
            count = Counter()
            for g in grams:
                count.update(self.post.get((i,g), ()))
            if any(5*n >= 4*(len(grams) + self.sizes[k] - n) for k,n in count.items()):
                return "near_template" if i else "near_text"
        return None


def generate(root, folder):
    prior, corpus = old(root)
    known = Index()
    for text in corpus:
        known.add(signature(text))
    fresh = Index()
    trace = {}
    keep = []
    for src in SOURCES:
        path, lang = src["local"], src["lang"]
        raw = (folder/path).read_bytes()
        need(len(raw) == src["size"])
        need(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == src["blob"])
        counts = Counter()
        lines = raw.splitlines()
        for index, line in enumerate(lines):
            row = json.loads(line)
            q = row["question" if lang == "en" else "input"]
            why = basic(q, lang)
            if why:
                counts[why] += 1
                continue
            if lang == "en":
                opt = options(row)
                if opt is None:
                    counts["option_format"] += 1
                    continue
            else:
                value = numeric(row["golden"])
                if value is None or value[1] != ("",""):
                    counts["reference_format"] += 1
                    continue
            sig = signature(q)
            old_reason = known.match(sig)
            if old_reason:
                counts["old_" + old_reason] += 1
                continue
            repeated = fresh.match(sig)
            if repeated:
                counts["within_" + repeated] += 1
                continue
            # English choice key is used only after accepting the question.
            if lang == "en":
                need(row["correct"] in opt)
                target = opt[row["correct"]]
            else:
                target = value[0]
            fresh.add(sig)
            keep.append((q, dict(source=path, index=index, lang=lang, target=str(target))))
            counts["kept"] += 1
        need(sum(counts.values()) == len(lines))
        trace[path] = dict(rows=len(lines), sha256=h(raw), partitions=dict(counts))
    keep.sort(key=lambda x:h(b"quantity-fresh-1\0" + x[0].encode()))
    labels = [row for _,row in keep]
    texts = [q for q,_ in keep]
    docs = {"questions.json":packed(texts), "labels.json":packed(labels)}
    counts = Counter(x["lang"] for x in labels)
    summary = dict(protocol="quantity-fresh-1", traces=trace, old=prior, projection={k:h(v) for k,v in docs.items()},
                   counts=dict(counts), rows=len(texts), minimum_per_language=30,
                   minimum_attempts={k:(3*v+19)//20 for k,v in counts.items()},
                   positive_net_required=True, score=[1,-4,0])
    return docs, summary


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--seal", action="store_true")
    args = parser.parse_args()
    docs, summary = generate(args.workspace, args.source)
    if args.seal:
        for path, data in docs.items():
            with (args.source/path).open("xb") as f:
                os.fchmod(f.fileno(),0o600)
                need(f.write(data) == len(data))
    else:
        for path, data in docs.items():
            need((args.source/path).read_bytes() == data)
    print(json.dumps(summary, sort_keys=True, indent=2))


if __name__ == "__main__":
    cli()
