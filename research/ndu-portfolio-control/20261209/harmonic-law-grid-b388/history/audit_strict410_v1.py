"""Retrospective information-timing audit of unchanged, already frozen laws.

No policy is fitted or selected on these historical TEST rows. All four
information schedules have exactly the same complete multimodal output law.
The alternative schedules have not been executed on a neural generator.
"""

from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import sys
import time

import numpy as np

import native_interval_reference as native


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def fraction_pair(value):
    return F(int(value[0]), int(value[1]))


def encoded_interval(pair):
    return dict(lower=str(pair[0]), upper=str(pair[1]), denominator=str(native.G),
                lower_float_diagnostic=pair[0] / native.G,
                upper_float_diagnostic=pair[1] / native.G)


def execute(parent, output):
    parent, output = Path(parent), Path(output)
    started = time.monotonic()
    output.mkdir(exist_ok=False)
    manifest = read(parent / "MANIFEST.json")
    for name, (length, expected) in manifest.items():
        path = parent / name
        assert path.stat().st_size == length and sha(path) == expected, name
    assert sha(Path(native.__file__)) == manifest["independent/physical_reference.py"][1]
    models = {row["fold"]: row for row in read(parent / "fit/MODELS.json") if row["codebook"] == "train"}
    folds = {row["fold"]: row for row in read(parent / "fit/FOLDS.json")}
    contexts = read(parent / "fit/CONTEXTS.json")
    groups = {row["group_id"]: row for row in read(parent / "POSTERIOR.json")["groups"]}
    predictions = [row for row in read(parent / "fit/PREDICTIONS.json")
                   if row["codebook"] == "train" and row["arm"] == "learned_distribution"]
    assert len(predictions) == len({row["index"] for row in predictions}) == 410
    refs = read(parent / "TARGETS.json")
    decoded = [native.read_output(parent / "media", row) for row in refs]
    assert len(decoded) == 64
    with np.load(parent / "targets.npz", allow_pickle=False) as arrays:
        for j, (modalities, text) in enumerate(decoded):
            assert tuple(arrays["text"][j]) == text
            for name, values in zip(("image", "audio", "video"), modalities, strict=True):
                assert np.array_equal(arrays[name][j].ravel(), values)
    gram, terminal, distances = {}, {}, {}
    for i in range(64):
        vi, ti = decoded[i]
        for j in range(i + 1):
            vj, tj = decoded[j]
            distance = F(sum(a != b for a, b in zip(ti, tj, strict=True)))
            for left, right, scale in zip(vi, vj, (255, 32767, 255), strict=True):
                integer_square = int(left @ left) + int(right @ right) - 2 * int(left @ right)
                distance += F(integer_square, len(left) * scale * scale)
            assert 0 <= distance <= 8 and (i == j) == (distance == 0)
            values = [native.expneg(distance * band) for band in (F(1, 2), F(50, 9), F(50))]
            kernel = (sum(v[0] for v in values) // 3, -((-sum(v[1] for v in values)) // 3))
            inverse = native.interval(1 / (F(81, 76) + F(kernel[1], native.G)),
                                      1 / (F(81, 76) + F(kernel[0], native.G)))
            for key in ((i, j), (j, i)):
                gram[key], terminal[key], distances[key] = kernel, inverse, distance
    records = []
    strict_adjacent, exact_ties, unresolved = [0] * 3, 0, 0
    for prediction in sorted(predictions, key=lambda row: row["index"]):
        index, fold = prediction["index"], prediction["fold"]
        context, partition = contexts[index], folds[fold]
        group = groups[context["group"]]
        assert index in partition["test"] and index not in partition["fit"] and index not in partition["dev"]
        assert prediction["public_sha256"] == context["public_sha256"] == group["public_sha256"]
        active = models[fold]["model"]["active"]
        assert active == partition["fit_config"] and len(active) == 32
        assert set(active).isdisjoint(partition["test_config"])
        assert prediction["credits"] == 140 and [row[0] for row in prediction["history"]] == ["text"] * 3
        counts = {int(key): value for key, value in prediction["counts"].items() if value}
        assert set(counts) <= set(active) and sum(counts.values()) == 1 << 48
        probabilities = {key: F(value, 1 << 48) for key, value in counts.items()}
        target = {row["representative_config_id"]: fraction_pair(row["weight"])
                  for row in group["observable_law"]}
        assert sum(target.values()) == 1
        values = {atom: native.mixed(target.values(), [terminal[atom, truth] for truth in target])
                  for atom in probabilities}
        signatures = []
        for atom in probabilities:
            weights = Counter()
            for truth, probability in target.items():
                weights[distances[atom, truth]] += probability
            signatures.append(tuple(sorted(weights.items())))
        exact_constant = len(set(signatures)) == 1
        timings = []
        for elapsed in range(4):
            after = [native.inv(values[atom], F(3 - elapsed, 16)) for atom in probabilities]
            mixed = native.mixed(probabilities.values(), after)
            timings.append(native.inv(mixed, F(elapsed, 16)))
        difference = {j: probabilities.get(j, F(0)) - target.get(j, F(0))
                      for j in set(probabilities) | set(target)}
        signed = [(a * b, gram[i, j]) for i, a in difference.items() for j, b in difference.items() if a * b]
        law_risk = native.mixed([p for p, _ in signed], [iv for _, iv in signed])
        if exact_constant:
            exact_ties += 1
            assert all(max(v[0] for v in timings) <= min(v[1] for v in timings) for _ in (0,))
        else:
            local_strict = []
            for time_index in range(3):
                strict = timings[time_index][1] < timings[time_index + 1][0]
                strict_adjacent[time_index] += int(strict)
                local_strict.append(strict)
            if not all(local_strict):
                unresolved += 1
        records.append(dict(index=index, fold=fold, mask=context["mask"], public_sha256=context["public_sha256"],
                            input_mass=group["input_mass"], active_fit_atoms=active,
                            unchanged_counts=prediction["counts"], positive_atom_count=len(probabilities),
                            same_joint_law_at_all_timings=True, exact_constant_terminal_inverse=exact_constant,
                            risk=encoded_interval(law_risk),
                            inverse_by_reveal_time=[encoded_interval(value) for value in timings]))
    masses = [fraction_pair(row["input_mass"]) for row in records]
    total_mass = sum(masses)
    weights = [mass / total_mass for mass in masses]
    global_values = []
    for elapsed in range(4):
        pairs = [(int(row["inverse_by_reveal_time"][elapsed]["lower"]),
                  int(row["inverse_by_reveal_time"][elapsed]["upper"])) for row in records]
        inverse = native.mixed(weights, pairs)
        utility = native.interval(F(native.G, inverse[1]), F(native.G, inverse[0]))
        global_values.append(dict(reveal_time=elapsed, inverse=encoded_interval(inverse), utility=encoded_interval(utility)))
    global_risk = native.mixed(weights, [(int(row["risk"]["lower"]), int(row["risk"]["upper"])) for row in records])
    write(output / "ALL_410_TIMING_INTERVALS.json", records)
    result = dict(
        passed=unresolved == 0,
        scope="Retrospective objective-semantics audit of byte-frozen historical laws, not new policy selection or neural delivery",
        source_sha256=sha(__file__), protocol_sha256=sha(Path(__file__).with_name("PROTOCOL.json")),
        parent_manifest_sha256=sha(parent / "MANIFEST.json"), parent_manifest_members=len(manifest),
        parent_manifest_bytes=sum(value[0] for value in manifest.values()),
        copied_native_reference_sha256=sha(Path(native.__file__)), complete_media_templates=64,
        codec_decodes=256, media_gram_pairs=2080, original_prediction_count=410,
        root_draw_weights_bits=48, source_population_mass=str(total_mass),
        conditional_external_target_source_sha256=sha(parent / "POSTERIOR.json"),
        complete_output_laws_changed=0, fitted_models_changed=0, new_test_policy_selection=False,
        alternative_reveal_schedules_physically_executed=False,
        strict_adjacent_order_counts=strict_adjacent, exact_all_timing_tie_count=exact_ties,
        unresolved_nonconstant_rows=unresolved, global_values=global_values, identical_global_risk=encoded_interval(global_risk),
        all_rows_sha256=sha(output / "ALL_410_TIMING_INTERVALS.json"), neural_paths=0, optimizer_updates=0,
        seconds=time.monotonic() - started,
        applicability="The three positive income stages are the historical atom-revealed convention. These terminal formulas do not identify the conditional continuation values of a neural 3-shared stochastic path.",
    )
    write(output / "STRICT410_RESULT.json", result)
    print(json.dumps({key: result[key] for key in ("passed", "strict_adjacent_order_counts", "exact_all_timing_tie_count", "unresolved_nonconstant_rows", "seconds")}))


if __name__ == "__main__":
    execute(*sys.argv[1:])
