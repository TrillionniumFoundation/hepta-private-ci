"""Public cues only. Do not pass edits, ASR outputs or human labels into allocate()."""
import re
from corpus import facts

NUM = ("zero one two three four five six seven eight nine ten eleven twelve "
       "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = ("zero ten twenty thirty forty fifty sixty seventy eighty ninety").split()


def words(k):
    if k < 20:
        return NUM[k]
    if k < 100:
        return " ".join([TENS[k // 10]] + ([NUM[k % 10]] if k % 10 else []))
    if k == 100:
        return "one hundred"
    if 1900 < k < 2000:
        return "nineteen " + words(k - 1900)
    if 2000 <= k < 2010:
        return "two thousand" + (" " + words(k - 2000) if k > 2000 else "")
    raise ValueError(k)


NUMBERS = {words(i): str(i) for i in list(range(101)) + list(range(1960, 2010, 5))}
NUMBERS["two thousand and five"] = "2005"
LONGEST = re.compile(r"\b(?:" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")\b")


def normalize(s):
    s = re.sub(r"\bper\s+cent\b", "percent", s.lower())
    s = re.sub(r"[’']s\b", "", s)
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"(?<=\d)\.(?=\d)", " decimal ", s)
    s = re.sub(r"[-−+](?=\d)", " signed ", s)
    s = " ".join(re.findall(r"[a-z]+|[0-9]+", s.replace("%", " percent ")))
    return LONGEST.sub(lambda m: NUMBERS[m.group()], s)


def parse(row, text):
    s = normalize(text)
    direction, magnitude = facts(row)
    years = [str(x) for x in row["years"]]
    numeric = re.findall(r"\b\d+\b", s)
    numbers = [x for x in numeric if len(x) != 4]
    who = " " + normalize(row["place"]) + " "
    measures = re.findall(r"\b(?:fertility|population)\b", s)
    verbs = re.findall(r"\b(?:rose|fell|up|down|declined|decreased|increased|grew|dropped|gained|lost)\b", s)
    negate = re.search(r"\b(?:not|never|no|unchanged|stable|without|didn|hasn|wasn|signed|minus|negative)\b", s)
    pct = re.findall(r"\b(\d+) percent\b", s)
    return ((" " + s + " ").count(who) == 1,
            measures == [row["measure"]],
            [x for x in numeric if len(x) == 4] == years,
            verbs == [direction] and not negate,
            pct == numbers == [str(magnitude)] and s.split().count("percent") == 1
            and "decimal" not in s and "points" not in s
            and not re.search(r"\bto \d+ percent\b", s))


def template(r):
    verb, mag = facts(r)
    a, b = r["years"]
    scope = r["place"]
    if scope in {"United States", "United Kingdom", "Netherlands", "Philippines", "Bahamas", "Dominican Republic"}:
        scope = "the " + scope
    return f'From {a} to {b}, the estimated {r["measure"]} in {scope} {verb} by {mag}%.'


def allocate(rows, drafts, budget=3):
    if len(rows) != 6 or len(drafts) != len(rows) or not 0 <= budget <= 6:
        raise ValueError("expected a batch of six and budget between zero and six")
    missed = [5 - sum(parse(r, s)) for r, s in zip(rows, drafts, strict=True)]
    ranked = sorted((i for i in range(len(missed)) if missed[i]), key=lambda i: -missed[i])
    return [int(i in ranked[:budget]) for i in range(len(missed))]


def patch(row, sentence):
    """Post-hoc format repair. The source, never ASR or a second draft, supplies arithmetic."""
    sign, pct = facts(row)
    revised = re.sub(r"\b(rose|fell) by \d+%", f"{sign} by {pct}%", sentence)
    revised = re.sub(r"from [\d.,]+ in (\d{4}) to [\d.,]+ in (\d{4})",
                     r"from \1 to \2", revised)
    return revised if all(parse(row, revised)) else template(row)
