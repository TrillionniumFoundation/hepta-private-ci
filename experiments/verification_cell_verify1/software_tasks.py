"""Executable software skills with model-visible specifications and hidden tests.

The six program templates define a controlled task family. Distinct source
groups change parameters and test inputs; they are not natural repository bugs.
Labels are computed from child-process outputs, never from mutation names.
"""

import json
import random
import subprocess
import sys
import time

from .model_protocol import canonical, digest


CONTEXTS = {"affine_clip": "numeric", "interval_count": "numeric",
            "stable_unique": "sequence", "window_sum": "sequence",
            "split_clean": "text", "remove_prefix": "text"}
SPLIT_SEEDS = {"train": 911001, "development": 911003, "confirmation": 911701}
CHILD = '''import json,sys
request=json.load(sys.stdin)
scope={"__builtins__":{name:__builtins__.__dict__[name] for name in
    ("min","max","sum","len","range","set","sorted","abs","list","int","str")}}
exec(compile(request["source"],"candidate.py","exec"),scope)
outputs=[]
for arguments in request["inputs"]:
    try: outputs.append({"value":scope["solve"](*arguments)})
    except Exception as error: outputs.append({"error":type(error).__name__})
print(json.dumps(outputs,sort_keys=True,allow_nan=False))
'''


def _affine(rng, slot):
    a, b, lo = rng.choice([-1, 1]) * (slot+2), rng.choice([-7, -3, 3, 6]), rng.randint(-8, -2)
    hi = rng.randint(2, 9)
    expressions = [f"min({hi}, max({lo}, {a} * x + {b}))",
                   f"min({hi}, max({lo}, {a} * (x + {b})))",
                   f"max({hi}, min({lo}, {a} * x + {b}))",
                   f"min({hi}, max({lo}, {a} * x))",
                   f"min({hi}, max({lo}, abs({a} * x + {b})))"]
    return dict(spec=f"Compute {a} times x plus {b}, then clamp the result to [{lo}, {hi}], including both bounds.",
                sources=[f"def solve(x):\n    return {expr}\n" for expr in expressions],
                inputs=[[x / 4] for x in range(-32, 33)], parameters=dict(a=a, b=b, lo=lo, hi=hi))


def _interval(rng, slot):
    lo, width = slot-20, rng.randint(2, 9)
    hi = lo + width
    predicates = [f"{lo} <= x < {hi}", f"{lo} <= x <= {hi}", f"{lo} < x < {hi}",
                  f"x < {lo} or x >= {hi}", f"{lo} < x <= {hi}"]
    inputs = [[[]], [[lo]], [[hi]], [[lo, hi]], [list(range(lo-3, hi+4))]]
    inputs += [[[rng.randint(lo-5, hi+5) for _ in range(rng.randint(1, 20))]] for _ in range(19)]
    return dict(spec=f"Count entries in xs whose value is at least {lo} and strictly less than {hi}. Count repeated entries separately.",
                sources=[f"def solve(xs):\n    return sum(1 for x in xs if {p})\n" for p in predicates],
                inputs=inputs, parameters=dict(lo=lo, hi=hi))


def _unique(rng, slot):
    limit = slot+2
    correct = f"def solve(xs):\n    result = []\n    for x in xs:\n        if x not in result:\n            result.append(x)\n    return result[:{limit}]\n"
    sources = [correct, f"def solve(xs):\n    return sorted(set(xs))[:{limit}]\n",
               f"def solve(xs):\n    return xs[:{limit}]\n",
               correct.replace(f"[:{limit}]", f"[-{limit}:]"), correct.replace("not in", "in")]
    inputs = [[[]], [list(reversed(range(limit+4)))], [[2, 2, 2, 2, 1]]]
    inputs += [[[rng.randint(-4, 6) for _ in range(rng.randint(2, 20))]] for _ in range(21)]
    return dict(spec=f"Return the first {limit} distinct entries of xs in their original first-occurrence order. Return all distinct entries if fewer exist.",
                sources=sources, inputs=inputs, parameters=dict(limit=limit))


def _window(rng, slot):
    width = slot+2
    expressions = [f"[sum(xs[i:i+{width}]) for i in range(len(xs)-{width}+1)]",
                   f"[sum(xs[i:i+{width}]) for i in range(len(xs)-{width})]",
                   f"[xs[i] for i in range(len(xs)-{width}+1)]",
                   f"[sum(xs[i:i+{width}]) for i in range(0, len(xs)-{width}+1, {width})]",
                   f"[sum(xs[i:i+{width}]) for i in range(len(xs))]"]
    inputs = [[[]], [[1] * width], [list(range(width+4))]]
    inputs += [[[rng.randint(-9, 9) for _ in range(rng.randint(0, 20))]] for _ in range(21)]
    return dict(spec=f"Return the sums of all consecutive windows of exactly {width} entries in xs, in order, with stride one. An incomplete window contributes no output.",
                sources=[f"def solve(xs):\n    return {e}\n" for e in expressions], inputs=inputs, parameters=dict(width=width))


def _clean(rng, slot):
    sep = f"::{slot}::"
    expressions = [f"[s.strip().lower() for s in text.split({sep!r}) if s.strip()]",
                   f"[s.lower() for s in text.split({sep!r}) if s.strip()]",
                   f"[s.strip() for s in text.split({sep!r}) if s.strip()]",
                   f"[s.strip().lower() for s in text.split({sep!r})]",
                   "[s.strip().lower() for s in text.split() if s.strip()]"]
    words = [" Aa ", "BBB", " cC", "", " ", "d ", "EE"]
    inputs = [[""], [sep.join(words)], [sep*3]]
    inputs += [[sep.join(rng.choices(words, k=rng.randint(1, 10)))] for _ in range(21)]
    return dict(spec=f"Split text on the literal separator {sep!r}; trim whitespace around each field, discard empty fields after trimming, and lowercase the remaining fields in their original order.",
                sources=[f"def solve(text):\n    return {e}\n" for e in expressions], inputs=inputs, parameters=dict(sep=sep))


def _prefix(rng, slot):
    prefix = rng.choice(["ab", "xy", "pre", "tag"]) + str(slot)
    expressions = [f"s[{len(prefix)}:] if s.startswith({prefix!r}) else s", f"s.lstrip({prefix!r})",
                   f"s.replace({prefix!r}, '')", f"s[:-{len(prefix)}] if s.endswith({prefix!r}) else s", f"s[{len(prefix)}:]"]
    words = [prefix+"rest", "rest"+prefix, prefix*2+"q", prefix[1]+"X", "", "REST", prefix]
    inputs = [[[]], [words]] + [[rng.choices(words, k=rng.randint(1, 15))] for _ in range(22)]
    return dict(spec=f"For each string in items, remove one exact leading occurrence of {prefix!r}, if present; otherwise leave it unchanged. Matching is case-sensitive and order must be preserved.",
                sources=[f"def solve(items):\n    return [{e} for s in items]\n" for e in expressions], inputs=inputs, parameters=dict(prefix=prefix))


BUILDERS = dict(zip(CONTEXTS, (_affine, _interval, _unique, _window, _clean, _prefix)))


def reference(family, parameters, arguments):
    """Independent host implementations; never execute the candidate source."""
    value = arguments[0]
    if family == "affine_clip":
        result = parameters["a"] * value + parameters["b"]
        return parameters["lo"] if result < parameters["lo"] else parameters["hi"] if result > parameters["hi"] else result
    if family == "interval_count":
        count = 0
        for x in value:
            if x >= parameters["lo"] and not x >= parameters["hi"]:
                count += 1
        return count
    if family == "stable_unique":
        seen, result = set(), []
        for x in value:
            if x not in seen:
                seen.add(x)
                if len(result) < parameters["limit"]:
                    result.append(x)
        return result
    if family == "window_sum":
        width, result = parameters["width"], []
        for end in range(width, len(value)+1):
            total = 0
            for index in range(end-width, end):
                total += value[index]
            result.append(total)
        return result
    if family == "split_clean":
        result = []
        for field in value.split(parameters["sep"]):
            trimmed = field.strip()
            if trimmed != "":
                result.append(trimmed.lower())
        return result
    if family == "remove_prefix":
        prefix, result = parameters["prefix"], []
        for text in value:
            result.append(text[len(prefix):] if text[:len(prefix)] == prefix else text)
        return result
    raise ValueError("unknown task family")


def cases(split, groups=2):
    if split not in SPLIT_SEEDS or type(groups) is not int or not 1 <= groups <= 16:
        raise ValueError("registered split and bounded source groups required")
    rng = random.Random(SPLIT_SEEDS[split])
    result = []
    for family, builder in BUILDERS.items():
        for group in range(groups):
            task = builder(rng, 16*tuple(SPLIT_SEEDS).index(split)+group)
            source_group = f"{split}/{family}/{group}"
            for source in task["sources"]:
                public = {"schema": "hepta.software-view.v1", "context": CONTEXTS[family], "specification": task["spec"], "source": source}
                result.append(dict(task_id=digest(public), source_group=source_group, split=split, public=public,
                                   family=family, inputs=task["inputs"], parameters=task["parameters"]))
    rng.shuffle(result)
    return result


def execute(case):
    public = case["public"]
    request = {"source": public["source"], "inputs": case["inputs"]}
    if len(request["source"]) > 4096 or len(request["inputs"]) > 128:
        raise ValueError("bounded executable task required")
    expected = [{"value": reference(case["family"], case["parameters"], args)} for args in case["inputs"]]
    started = time.perf_counter_ns()
    process = subprocess.run([sys.executable, "-I", "-S", "-c", CHILD], input=canonical(request),
                             capture_output=True, text=True, timeout=3)
    observed = json.loads(process.stdout) if process.returncode == 0 else None
    error = observed != expected
    record = dict(schema="hepta.software-outcome.v1", task_id=case["task_id"], evidence_sha256=digest(public),
                  tests_sha256=digest(case["inputs"]), expected_sha256=digest(expected), observed=observed,
                  returncode=process.returncode, stderr=process.stderr, goal_error=error,
                  checked_cases=len(expected), wall_ns=time.perf_counter_ns()-started)
    record["operation_id"] = digest(record)
    return record
