"""Reconstruct only the published 257 final F32 words; never execute its program."""
from pathlib import Path
from common import contract, pin, read_json, require

def materialize(base, base_expected, child_expected, carrier_path):
    import numpy as np
    from weightcode.common.identity import params_sha256
    c = contract()
    expected = {k:c["child_carrier"][k] for k in ("bytes","sha256")}
    require(pin(carrier_path) == expected, "published final-word carrier differs")
    patch = read_json(carrier_path, 16384)
    require(patch["schema"] == "weightcode.public-scan-patch.v1" and
            patch["source_commit"] == c["source_commit"] and
            patch["base_sha256"] == base_expected == c["base_sha256"] and
            patch["child_sha256"] == child_expected == c["child_sha256"] and
            patch["program_sha256"] == c["program_sha256"] and
            patch["delta_artifact_sha256"] == c["original_delta"]["sha256"],
            "published-word provenance")
    require(params_sha256(base) == base_expected, "whole parent canonical")
    require(sum(v.size for v in base.values()) == c["parameter_scalars"], "parent extent")
    require(all(v.dtype == np.dtype("<f4") and np.isfinite(v).all() for v in base.values()),
            "finite binary32 parent")
    expected_keys = {"head.bias", "head.weight", "tok_emb.weight"}
    require(set(patch["patch"]) == expected_keys <= set(base), "fixed patch tensors")
    child = {k:np.array(v, dtype="<f4", order="C", copy=True) for k,v in base.items()}
    writes = 0
    for key, part in patch["patch"].items():
        require(set(part) == {"shape","indices","child_f32_bits"}, "patch row fields")
        require(part["shape"] == list(base[key].shape), "patch shape")
        indices, words = part["indices"], part["child_f32_bits"]
        require(len(indices) == len(words) and len(set(indices)) == len(indices),
                "patch sparse identity")
        require(all(type(i) is int and 0 <= i < base[key].size for i in indices),
                "patch index domain")
        require(all(type(w) is int and 0 <= w < 2**32 and
                    ((w >> 23) & 255) != 255 for w in words), "finite binary32 words")
        view = child[key].view("<u4").reshape(-1)
        for i, word in zip(indices, words):
            view[i] = word
            writes += 1
    require(writes == c["changed_scalars"], "exactly 257 saved-word writes")
    changed_words = sum(int(np.count_nonzero(
        np.ascontiguousarray(base[k],dtype="<f4").view("<u4") != v.view("<u4")))
        for k,v in child.items())
    changed_values = sum(int(np.count_nonzero(base[k] != v)) for k,v in child.items())
    require(changed_words == changed_values == c["changed_scalars"], "257 changed scalars")
    require(params_sha256(child) == child_expected and params_sha256(base) == base_expected,
            "whole child canonical / parent unchanged")
    return child, {"schema":"hepta.r21.final64.exact_published_word_materialization.v2",
                   "carrier":expected,"base_canonical_sha256":base_expected,
                   "child_canonical_sha256":child_expected,"changed_words":changed_words,
                   "changed_values":changed_values,"saved_word_writes":writes,
                   "original_delta_archive_recovered":False,"program_replays":0,
                   "new_candidate_selection":False}
