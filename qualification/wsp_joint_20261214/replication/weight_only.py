"""Blind repeat on exactly the same shuffled tensors with no observation trace."""
import hashlib
import json
import sys
from pathlib import Path

from paired import NEW_PROMPT, batch, check, np

ROOT = Path(__file__).resolve().parent
TASK = ROOT / "prompts" / "weight_only.txt"
INSTRUCTIONS = NEW_PROMPT.replace(
    "have a fault in the grammar, have an unsupported fault, or have corrupted external prediction logs.",
    "have a fault in the grammar, or have an unsupported fault.").replace(
    "Observable logs are fallible. ", "").replace(
    "labels beyond those here, or outside data allowed.", "labels, or outside data allowed.")
INSTRUCTIONS = (INSTRUCTIONS.split("64 observed examples")[0] +
                "Only network weights and the definition of the task are provided. " +
                "Displayed weights" + INSTRUCTIONS.split("Displayed weights")[1])


def render(data):
    lines = [INSTRUCTIONS]
    for case in data:
        label, _, _, faulty, _ = case
        lines.append("Case " + label)
        u, v, w = faulty
        assert np.all(u[:, :-1] == u[:, :1])
        for name, arr in (("s,b", u[:, [0, -1]]), ("V", v), ("W", w)):
            lines.append(name)
            for j, row in enumerate(arr):
                lines.append(str(j) + "  " + " ".join("%.6g" % t for t in row))
    return ("\n".join(lines) + "\n").encode()


def reorder():
    data, info = batch()
    new, mapping, labels = [], [], {}
    for label, idx in zip("JKLMNO", np.random.default_rng(542022).permutation(len(data))):
        old, kind, clean, broken, ids = data[idx]
        if kind == "corrupt_log":
            kind = "intact"
        labels[label] = old
        new.append((label, kind, clean, broken, ids))
        mapping.append(info[idx])
    return new, mapping, labels


if __name__ == "__main__":
    data, info, labels = reorder()
    text = render(data)
    digest = hashlib.sha256(text).hexdigest()
    print("prompt sha256", digest)
    if len(sys.argv) == 1:
        TASK.parent.mkdir(exist_ok=True, parents=True)
        TASK.write_bytes(text)
    else:
        answers = Path(sys.argv[1]).read_bytes()
        rows = check(data, info, json.loads(answers))
        for row in rows:
            row["paired_run"] = labels[row["case"]]
            del row["p1_unseen"]
        result = dict(prompt_sha256=digest,
                      answers_sha256=hashlib.sha256(answers).hexdigest(), rows=rows)
        (ROOT / "weight_only_result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(result)
