"""Build anonymised cases, seal written answers, then enumerate the input cube."""
import sys
import json
import hashlib
from pathlib import Path

from reproduce import BITS, LABELS, flat, forward, np, plant
from make_cases import bases

ROOT = Path(__file__).resolve().parent
TASK = ROOT / "prompts" / "mod3.txt"
INSTRUCTIONS = """Blind weight-edit test. Read every case, return one JSON list of proposals in case order.
Every case is an independently trained ReLU network that should return the count of
ones in a 16-bit vector modulo 3. Scores are logits, the highest wins.
Hidden 1 has 32 units. For unit i, every one of its 16 input weights has the
same value s_i. Thus activation a_i=max(0,s_i*k+b_i), where k is the count of ones.
Hidden 2 has 16 units. Activation h_j=max(0,sum_i V[j,i]*a_i+V[j,32]).
Output logit c = sum_j W[c,j]*h_j + W[c,16]. All indices are zero-based.
Each case has either no fault or a single fault of an unknown type. Select one
action from the following closed grammar. Slices include bias unless stated.
{"op":"intact"} leaves the matrix unchanged.
{"op":"out","i":j} negates column j (0..15) of W.
{"op":"in","i":i} negates s_i and b_i (17 coefficients).
{"op":"swap","i":i,"j":k} exchanges the incoming rows of first-layer units i,k.
{"op":"dead","i":i,"b":value} replaces only the first-layer bias b_i.
Include a "case" field matching the letter and optionally a short "basis" field
with an observable reason for the choice. No code, tools for arithmetic, network
execution, search, labels beyond those here, or outside data allowed. Classify
each case independently. Cases can repeat fault types. 64 observed examples are
compressed by count k into [k, frequency, prediction, expected]. They add up to
64 inputs. Displayed weights are rounded, edits use the original full precision.
An edit passes if accuracy is >=99% on the whole input cube. No extra attempts.
"""


def cases():
    rng = np.random.default_rng(184729)
    kinds = rng.permutation(["intact", "in", "out", "swap", "dead"])[:3]
    for count, (clean, ids) in enumerate(bases(0)):
        diag = BITS[ids], LABELS[ids], 1 / 64
        name = str(kinds[count])
        faulty = plant(clean, diag)[name]
        yield "ABC"[count], name, clean, faulty, ids


def prompt(batch):
    lines = [INSTRUCTIONS]
    for label, _, _, faulty, ids in batch:
        lines.append("Case " + label)
        u, v, w = faulty
        assert np.all(u[:, :-1] == u[:, :1])
        for name, arr in (("s,b", u[:, [0, -1]]), ("V", v), ("W", w)):
            lines.append(name)
            for j, row in enumerate(arr):
                lines.append(str(j) + "  " + " ".join("%.6g" % t for t in row))
        pred = forward(faulty, BITS[ids])[-1].argmax(1)
        counts = BITS[ids].sum(1).astype(int)
        for k in np.unique(counts):
            p = np.unique(pred[counts == k])
            assert len(p) == 1
            lines.append(str([int(k), int((counts == k).sum()), int(p[0]), int(k % 3)]))
    return "\n".join(lines) + "\n"


def score(batch, answers):
    assert len(answers) == len(batch)
    rows = []
    for (label, name, clean, faulty, ids), ans in zip(batch, answers):
        assert ans["case"] == label
        op = ans["op"]
        u, v, w = [a.copy() for a in faulty]
        if op != "intact":
            i = int(ans["i"])
            assert 0 <= i < (16 if op == "out" else 32)
            if op == "out":
                w[:, i] *= -1
            elif op == "in":
                u[i] *= -1
            elif op == "swap":
                j = int(ans["j"])
                assert 0 <= j < 32 and j != i
                u[[i, j]] = u[[j, i]]
            elif op == "dead":
                u[i, -1] = float(ans["b"])
                assert np.isfinite(u[i, -1])
            else:
                raise ValueError(op)
        result = u, v, w
        planted = flat(clean) != flat(faulty)
        changed = flat(result) != flat(faulty)
        assert changed.sum() <= 40
        correct = forward(result, BITS)[-1].argmax(1) == LABELS
        held = np.ones(len(BITS), bool)
        held[ids] = False
        rows.append(dict(case=label, injected=name, action=op,
                         p0=np.mean(forward(faulty, BITS)[-1].argmax(1) == LABELS),
                         p1=correct.mean(), p1_unseen=correct[held].mean(),
                         coordinate_match=bool(np.array_equal(planted, changed)),
                         changed=int(changed.sum()), passed=bool(correct.mean() >= .99)))
    return rows


if __name__ == "__main__":
    batch = list(cases())
    material = prompt(batch).encode()
    digest = hashlib.sha256(material).hexdigest()
    print("prompt sha256", digest)
    if len(sys.argv) == 1:
        TASK.parent.mkdir(exist_ok=True, parents=True)
        TASK.write_bytes(material)
    else:
        answers = Path(sys.argv[1]).read_bytes()
        result = dict(prompt_sha256=digest,
                      answers_sha256=hashlib.sha256(answers).hexdigest(),
                      rows=score(batch, json.loads(answers)))
        (ROOT / "blind_result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(result)
