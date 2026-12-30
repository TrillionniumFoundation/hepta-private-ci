"""Offline one-step PixelHelp evaluator. Standard library only on the evaluator side."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import subprocess
import unicodedata
import sys
import tempfile

from pixel_data import HERE, DEV, HELD, records, observation, references


# The worker receives one model program followed by one JSON observation per request.
# It is data separation for cooperating models, not a security sandbox.
_WORKER = r"""
import contextlib, io, json, operator, sys, types
sys.path[:0] = json.loads(sys.stdin.readline())
module = types.ModuleType("_pixel_entry")
module.__file__ = "_pixel_entry.py"
sys.modules[module.__name__] = module
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(json.loads(sys.stdin.readline()), module.__file__, "exec"), module.__dict__)
    predict = module.predict
print("READY",flush=True)
for line in sys.stdin:
    request = json.loads(line)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            out = predict(request["instruction"], request["screens"])
        if out is None:
            status, pair = "abstain", None
        elif (not isinstance(out, (tuple, list)) or len(out) != 2 or
              any(isinstance(v, bool) for v in out)):
            status, pair = "invalid", None
        else:
            try:
                pair = [operator.index(v) for v in out]
                status = "proposal"
            except (TypeError, ValueError, OverflowError):
                status, pair = "invalid", None
    except Exception:
        status, pair = "exception", None
    print(json.dumps([status, pair]), flush=True)
"""


@contextmanager
def worker(program, module_dirs=()):
    with tempfile.TemporaryDirectory(prefix="pixel-observe-") as wd:
        proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "-u", "-c", _WORKER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
            encoding="utf-8", cwd=wd,
        )
        try:
            print(json.dumps([str(Path(item).resolve()) for item in module_dirs]), file=proc.stdin, flush=True)
            print(json.dumps(program.decode("utf-8")), file=proc.stdin, flush=True)
            if proc.stdout.readline().strip() != "READY":
                raise RuntimeError("predictor initialization failed")
            def ask(instruction, screens):
                query = dict(instruction=instruction, screens=screens)
                print(json.dumps(query, separators=(",",":")), file=proc.stdin, flush=True)
                response = proc.stdout.readline()
                if not response:
                    raise RuntimeError("worker stopped before emitting a decision")
                status, pair = json.loads(response)
                return status, pair
            yield ask
            proc.stdin.close()
            if proc.wait(timeout=20):
                raise RuntimeError("worker exit failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if not proc.stdin.closed:
                proc.stdin.close()
            proc.stdout.close()


def choose(ask, instruction, screens):
    status, pair = ask(instruction, screens)
    if status != "proposal":
        if status not in {"abstain", "exception", "invalid"} or pair is not None:
            raise ValueError("malformed worker status")
        return status, None
    if (type(pair) is not list or len(pair) != 2 or any(type(v) is not int for v in pair)
            or not 2 <= pair[0] <= 10 or pair[1] not in {c["index"] for c in screens[-1]}):
        return "invalid", None
    return status, pair


def predict_panel(program, shards, directory, output, module_dirs=()):
    """Persist all decisions before calling the label reader, including abstentions."""
    with worker(program, module_dirs) as ask, output.open("x", encoding="utf-8") as sink:
        for shard in shards:
            for record_no, raw in enumerate(records(directory, shard)):
                obs = observation(raw)
                for t in range(len(obs["screens"])):
                    prefix = obs["screens"][:t+1]
                    status, pair = choose(ask, obs["instruction"], prefix)
                    row = [shard, record_no, t, status, pair]
                    print(json.dumps(row, separators=(",",":")), file=sink)
    output.chmod(0o400)
    return sha256(output.read_bytes()).hexdigest()


def tally(counter, status, answer, gold):
    counter["steps"] += 1
    counter[status] += 1
    if answer is None:
        return False
    counter["verb"] += int(answer[0] == gold[0])
    counter["target"] += int(answer[1] == gold[1])
    correct = tuple(answer) == tuple(gold)
    counter["exact" if correct else "wrong"] += 1
    return correct


def summary(counter):
    keys = ("steps","proposal","exact","wrong","abstain","invalid","exception","verb","target")
    result = {k:counter[k] for k in keys}
    if (result['steps'] != sum(result[k] for k in ("proposal","abstain","invalid","exception"))
            or result['proposal'] != result['exact'] + result['wrong']):
        raise ValueError("unbalanced counts")
    result['exact_rate'] = result['exact']/result['steps'] if result['steps'] else None
    return result


def word_overlap(instruction, screen):
    """Full utterance Jaccard baseline, with no history or gold alignment."""
    def words(s):
        return set(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", s).casefold()))
    query = words(instruction)
    candidates = []
    for node in screen:
        terms = words(node["text"])
        common = len(query & terms)
        if common:
            candidates.append((common/len(query | terms), int(node["clickable"]), -node["index"]))
    if candidates:
        return -max(candidates)[2]
    return next((node["index"] for node in screen if node["clickable"]), None)


def score_panel(shards, directory, source, sealed):
    snapshot = source.read_bytes()
    if sha256(snapshot).hexdigest() != sealed:
        raise ValueError("decision log changed")
    pred = iter(snapshot.splitlines())
    all_steps, first, later, naive = Counter(), Counter(), Counter(), Counter()
    complete, shares, absent = 0, [], 0
    lexical = Counter()
    for shard in shards:
        for record_no, raw in enumerate(records(directory, shard)):
            obs = observation(raw)
            screens = obs["screens"]
            refs = references(raw)
            hits = 0
            for t, (screen, gold) in enumerate(zip(screens, refs, strict=True)):
                row = json.loads(next(pred))
                if row[:3] != [shard, record_no, t]:
                    raise ValueError("wrong step order")
                status, pair = row[3:]
                absent += int(gold[1] not in {node["index"] for node in screen})
                hits += int(tally(all_steps, status, pair, gold))
                tally(first if t == 0 else later, status, pair, gold)
                idx = next((node["index"] for node in screen if node["clickable"]), None)
                tally(naive, "proposal" if idx is not None else "abstain",
                      [2, idx] if idx is not None else None, gold)
                lex = word_overlap(obs["instruction"], screen)
                tally(lexical, "proposal" if lex is not None else "abstain",
                      [2, lex] if lex is not None else None, gold)
            complete += int(hits == len(screens))
            shares.append(hits/len(screens))
    if next(pred, None) is not None:
        raise ValueError("extra decisions")
    return dict(tasks=len(shares), tasks_all_steps_correct=complete,
                task_macro_step_accuracy=sum(shares)/len(shares),
                reference_slot_absent=absent, overall=summary(all_steps),
                first=summary(first), later=summary(later),
                click_first_clickable=summary(naive), click_full_word_overlap=summary(lexical))


def run(panel, directory, model, out, expected=None, module_dirs=()):
    if panel not in ("dev","test"):
        raise ValueError("unknown panel")
    program = model.read_bytes()
    digest = sha256(program).hexdigest()
    if (panel == "test" or expected is not None) and expected != digest:
        raise ValueError("supply the pre-registered model hash")
    shards = (DEV,) if panel == "dev" else HELD
    module_dirs = tuple(Path(x).resolve(strict=True) for x in module_dirs)
    if any(not x.is_dir() for x in module_dirs):
        raise ValueError("expected import directories")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    path = out / "predictions.jsonl"
    ids = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in
           ("pixel_manifest.json", "pixel_data.py", "pixel_eval.py")}
    pre = dict(panel=panel, model_sha256=digest, inputs_sha256=ids, shards=shards)
    (out / "plan.json").write_text(json.dumps(pre, indent=2)+"\n")
    sealed = predict_panel(program, shards, directory, path, module_dirs)
    (out / "predictions.sha256").write_text(sealed+"  predictions.jsonl\n")
    result = score_panel(shards, directory, path, sealed)
    report = dict(**pre, decisions_sha256=sealed, **result)
    (out / "summary.json").write_text(json.dumps(report, indent=2)+"\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("dev","test"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--sha256", help="pre-registered model SHA-256, required for test")
    parser.add_argument("--module-dir", type=Path, action="append", default=[],
                        help="trusted import root for Python -I worker, repeat in precedence order")
    args = parser.parse_args()
    print(json.dumps(run(args.panel, args.directory, args.model, args.out, args.sha256, args.module_dir), indent=2))
