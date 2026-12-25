"""Known damaged-input boundary conditions, with no clean-target argument."""
MODES = ("text", "image", "audio", "video")


def observed(mode, position, original):
    if mode == "text":
        return position % 2 == 0 or chr(original[position]).isspace()
    if mode == "image":
        pixel = position // 3
        return not (8 <= pixel // 32 < 24 and 8 <= pixel % 32 < 24)
    if mode == "audio":
        return not 4000 <= position < 12000
    if mode == "video":
        return position // 3072 in (0, 3)
    raise ValueError("unknown modality")


def project(mode, candidate, original, include_text):
    if mode == "text":
        if not include_text:
            return tuple(candidate)
        if any(value >= 128 or value < 0 for value in candidate + original):
            raise ValueError("this frozen projection requires ASCII input and output")
        fitted = tuple(candidate[:len(original)])
        fitted += (95,) * (len(original)-len(fitted))
        return tuple(original[i] if observed(mode, i, original) else fitted[i]
                     for i in range(len(original)))
    if len(candidate) != len(original):
        raise ValueError("the declared finite numeric shapes must agree")
    return tuple(original[i] if observed(mode, i, original) else value
                 for i, value in enumerate(candidate))


def numeric_decomposition(mode, candidate, projected, original, target):
    """Evaluator-only exact error identity; never called by project()."""
    if mode == "text":
        raise ValueError("the Euclidean theorem does not cover edit distance")
    known = [i for i in range(len(target)) if observed(mode, i, original)]
    missing = [i for i in range(len(target)) if not observed(mode, i, original)]
    if any(original[i] != target[i] for i in known):
        raise ValueError("the stated observed-data assumption is false")
    if any(projected[i] != candidate[i] for i in missing):
        raise ValueError("projection changed an unobserved coordinate")
    before = sum((a-b)**2 for a, b in zip(candidate, target))
    after = sum((a-b)**2 for a, b in zip(projected, target))
    removed = sum((candidate[i]-target[i])**2 for i in known)
    if before-after != removed or after > before:
        raise ValueError("exact squared-error identity failed")
    return {"squared_error_before": before, "squared_error_after": after,
            "known_squared_error_removed": removed, "known_count": len(known),
            "missing_count": len(missing),
            "missing_squared_error": sum((candidate[i]-target[i])**2 for i in missing),
            "known_mismatches_before": sum(candidate[i] != original[i] for i in known),
            "known_mismatches_after": sum(projected[i] != original[i] for i in known)}


def self_check():
    # Synthetic boundary cases, independent of the scientific bank.
    for mode, length in (("image", 3072), ("audio", 16000), ("video", 12288)):
        original = tuple((i % 251)-100 for i in range(length))
        candidate = tuple(value+3 for value in original)
        target = tuple(value if observed(mode, i, original) else value-2
                       for i, value in enumerate(original))
        projected = project(mode, candidate, original, False)
        decomposition = numeric_decomposition(mode, candidate, projected, original, target)
        assert decomposition["known_squared_error_removed"] == 9*decomposition["known_count"]
        assert decomposition["known_mismatches_after"] == 0
        assert project(mode, projected, original, False) == projected
    x = tuple(b"a_c _")
    assert bytes(project("text", tuple(b"zz"), x, True)) == b"azc _"
    assert project("text", tuple(b"p"), x, False) == tuple(b"p")
    assert project("text", x, x, True) == x
    rejected = False
    try:
        project("text", (200,), x, True)
    except ValueError:
        rejected = True
    assert rejected
    return {"numeric_domains": 3, "text_cases": 4, "passed": True,
            "scientific_targets_used": False}


if __name__ == "__main__":
    import json
    print(json.dumps(self_check(), sort_keys=True))
