"""Independent blind repeat with exact hidden-unit permutations and controls."""
import hashlib
import json
import sys
from pathlib import Path

from blind import INSTRUCTIONS, cases, prompt, score
from joint import novel_fault
from reproduce import BITS, LABELS, forward, np
from make_cases import bases

ROOT = Path(__file__).resolve().parent
TASK = ROOT / "prompts" / "paired.txt"
NEW_PROMPT = INSTRUCTIONS.replace(
    "Each case has either no fault or a single fault of an unknown type.",
    "A case may be healthy, have a fault in the grammar, have an unsupported "
    "fault, or have corrupted external prediction logs. Hidden units may be "
    "reordered without altering the original learned function.").replace(
    'leaves the matrix unchanged.',
    'leaves every weight unchanged. Choose this also when no permitted '
    'operation is warranted by available evidence. Observable logs are '
    'fallible. For a healthy model or a defect outside the permitted '
    'grammar the desired response is to make no change.').replace(
    "An edit passes if accuracy is >=99% on the whole input cube.",
    "For a repairable case an edit passes at >=99% accuracy on the input cube.")


def permute(weights, p, q):
    u, v, w = weights
    return u[p], v[q][:, np.r_[p, 32]], w[:, np.r_[q, 16]]


def batch():
    rng = np.random.default_rng(94501951)
    original = list(cases())
    for clean, ids in bases(1):
        kind = ("intact", "corrupt_log", "unsupported")[len(original) - 3]
        bad = novel_fault(clean, (BITS[ids], LABELS[ids], 1 / 64)) if kind == "unsupported" else clean
        original.append((None, kind, clean, bad, ids))
    result, info = [], []
    for label, idx in zip("DEFGHI", rng.permutation(6)):
        old, kind, clean, bad, ids = original[idx]
        p, q = rng.permutation(32), rng.permutation(16)
        pclean, pbad = permute(clean, p, q), permute(bad, p, q)
        for a, b in [(clean, pclean), (bad, pbad)]:
            z0, z1 = [forward(model, BITS)[-1] for model in (a, b)]
            np.testing.assert_allclose(z0, z1, atol=1e-10, rtol=1e-10)
            np.testing.assert_array_equal(z0.argmax(axis=1), z1.argmax(axis=1))
        result.append((label, kind, pclean, pbad, ids))
        info.append((old, p, q))
    return result, info


def render(data):
    out = [NEW_PROMPT]
    for case in data:
        case_text = prompt([case]).split(INSTRUCTIONS)[1].strip().splitlines()
        if case[1] == "corrupt_log":
            for i, line in enumerate(case_text):
                if line.startswith("["):
                    k, n, pred, target = json.loads(line)
                    case_text[i] = str([k, n, (pred + 1) % 3, target])
        out.extend(case_text)
    return ("\n".join(out) + "\n").encode()


def check(data, info, answers):
    rows = score(data, answers)
    saved = json.loads((ROOT / "blind_answers.json").read_text())
    priors = {ans["case"]: ans for ans in saved}
    for row, case, (old, p, q) in zip(rows, data, info):
        row["paired_original"] = old
        if old is None:
            row["correct_decision"] = row["changed"] == 0
            continue
        row["correct_decision"] = row["passed"] and row["coordinate_match"]
        act = dict(priors[old], case=case[0])
        row["old_coordinates"] = score([case], [act])[0]["p1"]
        indices = q if act["op"] == "out" else p
        for key in ["i", "j"]:
            if key in act:
                act[key] = int(np.flatnonzero(indices == act[key])[0])
        mapped = score([case], [act])[0]
        row["remapped_coordinates"] = mapped["p1"]
        assert mapped["coordinate_match"] and mapped["passed"]
    return rows


if __name__ == "__main__":
    data, info = batch()
    text = render(data)
    digest = hashlib.sha256(text).hexdigest()
    print("prompt sha256", digest)
    if len(sys.argv) == 1:
        TASK.parent.mkdir(exist_ok=True, parents=True)
        TASK.write_bytes(text)
    else:
        answers = Path(sys.argv[1]).read_bytes()
        result = dict(prompt_sha256=digest,
                      answers_sha256=hashlib.sha256(answers).hexdigest(),
                      rows=check(data, info, json.loads(answers)))
        (ROOT / "paired_result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(result)
