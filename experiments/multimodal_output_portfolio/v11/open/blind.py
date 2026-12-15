"""Offline, role-separated paired review. No server, tracking or external requests."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shutil

from corpus import inputs, facts, ROOT

QUESTIONS = ("facts", "intelligibility", "coherence", "overall")
CHOICES = ("A", "B", "tie")


def canonical(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def commit(d):
    return hashlib.sha256(canonical(d)).hexdigest()


def write(path, data):
    with path.open("xb") as out:
        out.write(canonical(data) + b"\n")


def read(path):
    def reject_duplicate(items):
        seen = {}
        for name, x in items:
            if name in seen:
                raise ValueError("duplicate JSON key")
            seen[name] = x
        return seen
    return json.loads(path.read_text(), object_pairs_hook=reject_duplicate)


def brief(r):
    sign, pct = facts(r)
    y, z = r["years"]
    x, b = r["values"]
    unit = "people" if r["measure"] == "population" else "births per woman"
    return (f'{r["place"]} | {r["measure"]} ({unit}) | {y} = {x} | {z} = {b}. '
            f"The estimate {sign} by {pct}% to the nearest whole percent.")


def split(rows):
    """One anonymous panel. Exactly three A-side follow-ups per batch of six."""
    rng = secrets.SystemRandom()
    if len(rows) % 6 or not rows:
        raise ValueError("need complete batches")
    assignments = {}
    for offset in range(0, len(rows), 6):
        sides = list("AAABBB")
        rng.shuffle(sides)
        for r, side in zip(rows[offset:offset + 6], sides, strict=True):
            assignments[secrets.token_hex(12)] = [r["id"], side]
    order = list(assignments)
    rng.shuffle(order)
    return {k: assignments[k] for k in order}


def create(root, target, n):
    if n < 3:
        raise ValueError("the panel needs at least three separate reviewers")
    rows = inputs()
    receipts = {}
    for p in ("draft", "edit"):
        receipts[p] = [json.loads(x) for x in (ROOT / (p + "_media.jsonl")).read_text().splitlines()]
        for r, v in zip(rows, receipts[p], strict=True):
            clip = root / p / ("%03d" % r["id"]) / "motion.mp4"
            if (v["part"] != p or r["id"] != v["row"] or
                    hashlib.sha256(clip.read_bytes()).hexdigest() != v["hashes"]["motion.mp4"]):
                raise ValueError("media bytes differ from verified receipts")
    target.mkdir(parents=True, exist_ok=False)
    private = target / "escrow"
    private.mkdir(mode=0o700)
    registry = {}
    key = {"nonce": secrets.token_hex(32), "panels": {}}
    template = (ROOT / "viewer.html").read_text()
    for _ in range(n):
        user, mapping = secrets.token_hex(12), split(rows)
        key["panels"][user] = mapping
        folder = target / "review" / user
        folder.mkdir(parents=True)
        items = []
        registry[user] = {}
        for code, (i, choice) in mapping.items():
            items.append([code, brief(rows[i])])
            hashes = []
            for side in ("A", "B"):
                p = "edit" if choice == side else "draft"
                path = root / p / ("%03d" % i) / "motion.mp4"
                dest = folder / f"{code}-{side}.mp4"
                shutil.copyfile(path, dest)
                hashes.append(hashlib.sha256(dest.read_bytes()).hexdigest())
            registry[user][code] = commit([key["nonce"], user, code, hashes])
        page = template.replace("$PANEL_JSON", canonical([user, items]).decode().replace("<", "\\u003c"))
        (folder / "index.html").write_text(page)
    write(private / "key.json", key)
    write(target / "register.json", {"commit": commit(key), "reviewers": registry})


def validate(assignment, votes):
    if not isinstance(votes, dict) or votes.keys() != assignment.keys():
        raise ValueError("absent or extra presentation")
    for answer in votes.values():
        if not isinstance(answer, dict) or set(answer) != set(QUESTIONS):
            raise ValueError("incomplete presentation")
        if any(choice not in CHOICES for choice in answer.values()):
            raise ValueError("invalid rating")


def freeze(registry, returns):
    responses = {}
    for packet in returns:
        if not isinstance(packet, dict) or set(packet) != {"panel", "votes"}:
            raise ValueError("unexpected response fields")
        k = packet["panel"]
        if k not in registry["reviewers"] or k in responses:
            raise ValueError("unknown or duplicate panel")
        validate(registry["reviewers"][k], packet["votes"])
        responses[k] = packet["votes"]
    if responses.keys() != registry["reviewers"].keys() or len(responses) < 3:
        raise ValueError("incomplete review panel")
    return {"register": registry, "responses": responses}


def verify_receipts(register, key):
    """After locking the votes, bind each side back to the audited file receipts."""
    if commit(key) != register["commit"]:
        raise ValueError("assignment commitment mismatch")
    receipts = {part: [json.loads(x)["hashes"]["motion.mp4"]
                       for x in (ROOT / f"{part}_media.jsonl").read_text().splitlines()]
                for part in ("draft", "edit")}
    for panel, order in key["panels"].items():
        for code, (i, side) in order.items():
            pair = [receipts["edit" if side == arm else "draft"][i] for arm in ("A", "B")]
            if commit([key["nonce"], panel, code, pair]) != register["reviewers"][panel][code]:
                raise ValueError("mismatched clip assignment")


def reveal(snapshot, digest, key):
    if commit(snapshot) != digest or commit(key) != snapshot["register"]["commit"]:
        raise ValueError("commitment mismatch")
    import numpy as np
    c = key["panels"]
    if c.keys() != snapshot["responses"].keys():
        raise ValueError("unmatched participants")
    totals = np.zeros((len(c), 60, len(QUESTIONS)), int)
    for j, (k, order) in enumerate(c.items()):
        if sorted(v[0] for v in order.values()) != list(range(60)):
            raise ValueError("unbalanced panel")
        answers = snapshot["responses"][k]
        validate(order, answers)
        for code, (i, side) in order.items():
            for m, q in enumerate(QUESTIONS):
                vote = answers[code][q]
                totals[j, i, m] = 0 if vote == "tie" else (1 if vote == side else -1)
    # Conditional on these readers. Resample batches of the same six items.
    ix = np.random.default_rng(414).integers(0, 10, (9999, 10))
    boot = totals.mean(0).reshape(10, 6, len(QUESTIONS)).mean(1)[ix].mean(1)
    results = {}
    for m, q in enumerate(QUESTIONS):
        x = totals[:, :, m]
        results[q] = dict(draft=int((x < 0).sum()), edit=int((x > 0).sum()), tie=int((x == 0).sum()),
                          net_edit=float(x.mean()), interval=np.quantile(boot[:, m], [.025, .975]).tolist())
    return dict(readers=len(c), results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(required=True, dest="action")
    setup = actions.add_parser("create")
    setup.add_argument("media", type=Path)
    setup.add_argument("target", type=Path)
    setup.add_argument("--readers", type=int, default=3)
    lock = actions.add_parser("freeze")
    lock.add_argument("register", type=Path)
    lock.add_argument("output", type=Path)
    lock.add_argument("returns", nargs="+", type=Path)
    show = actions.add_parser("reveal")
    show.add_argument("frozen", type=Path)
    show.add_argument("digest")
    show.add_argument("key", type=Path)
    args = parser.parse_args()
    if args.action == "create":
        create(args.media, args.target, args.readers)
    elif args.action == "freeze":
        locked = freeze(read(args.register), [read(p) for p in args.returns])
        write(args.output, locked)
        print(commit(locked))
    else:
        snapshot, key = read(args.frozen), read(args.key)
        verify_receipts(snapshot["register"], key)
        print(json.dumps(reveal(snapshot, args.digest, key), indent=2))
