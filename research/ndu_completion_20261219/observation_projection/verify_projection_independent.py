"""Independent finite masks and integer-loss checks; no bank/model is opened."""
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    path = HERE / "projection.py"
    spec = importlib.util.spec_from_file_location("projection_under_review", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    domains = {
        "image": (3072, {3*(32*y+x)+c for y in range(8, 24)
                         for x in range(8, 24) for c in range(3)}, 0, 255),
        "audio": (16000, set(range(4000, 12000)), -32768, 32767),
        "video": (12288, set(range(3072, 9216)), 0, 255),
    }
    numeric = []
    for mode, (length, missing, low, high) in domains.items():
        known = set(range(length)) - missing
        for fixture in range(4):
            original = tuple(low + (i*(fixture+1)) % (high-low+1) for i in range(length))
            if fixture == 0:
                candidate = original
            elif fixture == 1:
                candidate = (low,) * length
            elif fixture == 2:
                candidate = (high,) * length
            else:
                candidate = tuple(high if i % 2 else low for i in range(length))
            target = tuple(original[i] if i in known else low+(7*i) % (high-low+1)
                           for i in range(length))
            expected = tuple(original[i] if i in known else candidate[i] for i in range(length))
            actual = module.project(mode, candidate, original, False)
            assert actual == expected
            assert {i for i in range(length) if module.observed(mode, i, original)} == known
            assert module.project(mode, actual, original, False) == actual
            before = sum((candidate[i]-target[i])**2 for i in range(length))
            after = sum((actual[i]-target[i])**2 for i in range(length))
            gain = sum((candidate[i]-original[i])**2 for i in known)
            assert before-after == gain >= 0
            assert all(actual[i] == candidate[i] for i in missing)
            numeric.append({"mode": mode, "fixture": fixture, "known": len(known),
                            "missing": len(missing), "removed_squared_error": gain})
    texts = ((b"abcd", b"a_c_", (0, 2)),
             (b"a b\tc", b"a b\tc", (0, 1, 2, 3, 4)),
             (b"abcdef", b"a_c_e_", (0, 2, 4)))
    text_count = 0
    for target, damaged, known in texts:
        for candidate in (b"", b"p", b"zzzzzzzzzz", target):
            fitted = candidate[:len(target)].ljust(len(target), b"_")
            expected = bytes(damaged[i] if i in known else fitted[i] for i in range(len(target)))
            actual = bytes(module.project("text", tuple(candidate), tuple(damaged), True))
            assert actual == expected
            assert sum(a != b for a, b in zip(actual, target)) <= sum(a != b for a, b in zip(fitted, target))
            assert module.project("text", tuple(candidate), tuple(damaged), False) == tuple(candidate)
            text_count += 1
    for candidate in ((128,), (255,), (-1,)):
        try:
            module.project("text", candidate, tuple(b"a_"), True)
        except ValueError:
            pass
        else:
            raise AssertionError("ASCII-domain violation accepted")
    result = {"schema": "hepta.ndu.independent-projection-synthetic-review.v1", "passed": True,
              "projection_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "reviewer_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "numeric_cases": numeric, "text_cases": text_count, "invalid_ascii_rejections": 3,
              "expected_masks_use_production_observed": False,
              "scientific_bank_or_models_opened": False}
    (HERE/"independent_verification.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k != "numeric_cases"}, sort_keys=True))


if __name__ == "__main__":
    main()
