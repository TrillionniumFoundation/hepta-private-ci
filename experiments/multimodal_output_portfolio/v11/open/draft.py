"""Generate both potential outcomes per prompt for offline policy comparisons."""
import hashlib
import json
import sys
import time
from urllib import request

from corpus import inputs, facts

MODEL = "qwen3:8b"
HOST = "http://127.0.0.1:11434/api/"


def prompt(row, draft=None):
    y, z = row["years"]
    a, b = row["values"]
    subject, field = row["place"], row["measure"]
    tone = ("a radio bulletin", "a short museum audio guide", "a podcast",
            "a narrated graph", "a classroom explainer")[row["id"] % 5]
    q = (f"Write one clear English sentence for {tone} about these historical estimates. "
         f"{subject} | {field} | {y}: {a} | {z}: {b}.\n"
         f"Use the exact name {subject}, the word {field}, both years in order and either "
         "'rose' or 'fell' with 'by' and the magnitude of the relative change. "
         f"Compute 100 times the absolute change divided by the {y} estimate, "
         "rounded to the nearest whole percent. Use digits and the % sign. "
         "No other numbers, no raw values, no speculation. Up to 22 words. "
         "Return only the spoken sentence.")
    if draft is not None:
        direction, amount = facts(row)
        q += (f"\nPlease edit this proposed sentence: {json.dumps(draft)}\n"
              f"An arithmetic check on the estimates gives '{direction} by {amount}%'. "
              "Use that result and fix any other errors. Return just the edited sentence.")
    return q


def params(row, prev=None):
    return dict(model=MODEL, prompt=prompt(row, prev), stream=False, think=False,
                options=dict(temperature=0., seed=505, num_predict=72, num_ctx=1024, num_thread=4))


def digest(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def generate(row, prev=None):
    payload = params(row, prev)
    r = request.Request(HOST + "generate", data=json.dumps(payload).encode(),
                        headers={"Content-Type": "application/json"})
    t = time.monotonic()
    response = json.load(request.urlopen(r, timeout=180))
    return [response["response"].strip(), digest(payload), response["eval_count"],
            round(time.monotonic() - t, 4), response.get("done_reason")]


def main(start, stop, part):
    data = json.load(request.urlopen(HOST + "tags", timeout=20))
    sha = next(x["digest"] for x in data["models"] if x["name"] == MODEL)
    if not sha.startswith("500a1f067a9f"):
        raise ValueError("unexpected model digest")
    print(json.dumps({"model": MODEL, "sha256": sha}), flush=True)
    sample = inputs()[start:stop]
    if part == "draft":
        jobs = [(r, None) for r in sample]
    elif part == "edit":
        with open("drafts.jsonl") as fp:
            assert json.loads(next(fp))["sha256"] == sha
            committed = {i: a[0] for i, a in map(json.loads, fp)}
        jobs = [(r, committed[r["id"]]) for r in sample]
    else:
        raise ValueError(part)
    for row, previous in jobs:
        log = [row["id"], generate(row, previous)]
        with open(part + ".log", "a") as fp:
            fp.write(json.dumps(log, separators=(",", ":")) + "\n")
        print(json.dumps(log, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
