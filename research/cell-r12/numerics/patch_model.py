"""Apply one bounded research-only norm correction to the pinned source copy."""
import difflib
import hashlib
import json
from pathlib import Path

BEFORE = '''        norm = np.sqrt(sum(np.sum(v**2) for v in grads.values()))
        if not np.isfinite(loss) or not np.isfinite(norm):
            raise FloatingPointError("nonfinite optimization step")
        if lr <= 0 or clip <= 0 or not np.isfinite([lr, clip]).all():
            raise ValueError("learning rate and clip must be finite and positive")
        if norm == 0.0:
            return loss  # Missing-only batches must not consume Adam momentum.
'''

AFTER = '''        magnitudes = [float(np.max(np.abs(v), initial=0.0)) for v in grads.values()]
        if not np.isfinite(loss) or not np.isfinite(magnitudes).all():
            raise FloatingPointError("nonfinite optimization step")
        if lr <= 0 or clip <= 0 or not np.isfinite([lr, clip]).all():
            raise ValueError("learning rate and clip must be finite and positive")
        largest = max(magnitudes, default=0.0)
        if largest == 0.0:
            return loss  # Only an exactly zero gradient skips Adam momentum.
        # At least one scaled coordinate has magnitude one. Squaring tiny
        # original gradients must not turn an informative batch into zero.
        norm = largest * float(np.sqrt(sum(
            float(np.sum((v / largest) ** 2)) for v in grads.values()
        )))
        if not np.isfinite(norm):
            raise FloatingPointError("nonfinite optimization step")
'''


def original_source(root):
    current = (root / "src/hepta_pred1/models.py").read_text()
    if current.count(AFTER) != 1:
        raise ValueError("expected exactly the recorded research correction")
    original = current.replace(AFTER, BEFORE).encode()
    source = json.loads((root / "UPSTREAM.json").read_text())
    entry = next(row for row in source["files"] if row["module"] == "hepta_pred1.models")
    if hashlib.sha256(original).hexdigest() != entry["sha256"]:
        raise ValueError("reversed norm correction differs from pinned upstream")
    return original


def main():
    root = Path(__file__).resolve().parent
    path = root / "src/hepta_pred1/models.py"
    original = path.read_bytes()
    manifest = json.loads((root / "UPSTREAM.json").read_text())
    entry = next(row for row in manifest["files"] if row["module"] == "hepta_pred1.models")
    if hashlib.sha256(original).hexdigest() != entry["sha256"]:
        raise ValueError("only the exact unmodified source copy may be patched")
    text = original.decode()
    if text.count(BEFORE) != 1:
        raise ValueError("recorded optimizer block is absent or ambiguous")
    corrected = text.replace(BEFORE, AFTER)
    path.write_text(corrected)
    (root / "NORM_CHANGE.patch").write_text("".join(difflib.unified_diff(
        text.splitlines(keepends=True), corrected.splitlines(keepends=True),
        fromfile="upstream/scripts/hepta_pred1/models.py", tofile="src/hepta_pred1/models.py")))
    assert original_source(root) == original
    print(json.dumps(dict(original_sha256=entry["sha256"],
        corrected_sha256=hashlib.sha256(path.read_bytes()).hexdigest()), sort_keys=True))


if __name__ == "__main__":
    main()
