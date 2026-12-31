"""Post-hoc arithmetic on saved records only; no model, filter or optimizer imports."""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
from itertools import combinations_with_replacement
import json
from pathlib import Path
import platform
import struct
import time
import uuid
import zipfile

VALIDATION_SHA = "72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c"
TRAIN_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
FIT_SHA = "19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d"
TRAIN_MEMBER_SHA = "4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
EPISODES_SHA = "6554f7392a506403b9941f19a2d0af0b795a35457171ef638ee70171310aeb0a"
FIELD_SHA = "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
MODES = ("erase_fast", "erase_slow", "erase_both", "reset_belief", "erase_both_reset_belief")


def verified_archive(path, expected):
    raw = Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    return zipfile.ZipFile(io.BytesIO(raw))


def prediction(value):
    return 1 if value > 0 else -1


def correct(row, method):
    return prediction(row["scores"][method]) == row["label"]


def comparison(rows, method, reference):
    a = [correct(row, method) for row in rows]
    b = [correct(row, reference) for row in rows]
    return dict(n=len(rows), correct=sum(a), accuracy=sum(a)/len(a),
        repairs=sum(x and not y for x, y in zip(a, b)),
        regressions=sum(y and not x for x, y in zip(a, b)),
        both_correct=sum(x and y for x, y in zip(a, b)),
        both_wrong=sum(not x and not y for x, y in zip(a, b)),
        mean_accuracy_change=(sum(a)-sum(b))/len(a))


def read_f32_field(raw, name):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        data = archive.read(name+".npy")
    assert data[:6] == b"\x93NUMPY"
    version = tuple(data[6:8])
    assert version == (1, 0)
    length = struct.unpack("<H", data[8:10])[0]
    header = ast.literal_eval(data[10:10+length].decode("latin1"))
    assert header == dict(descr="<f4", fortran_order=False, shape=(2, 48))
    values = struct.unpack("<96f", data[10+length:])
    return [Fraction.from_float(values[48+j])-Fraction.from_float(values[j]) for j in range(48)]


def dot(weights, values):
    return sum((w*Fraction.from_float(float(v)) for w, v in zip(weights, values)), Fraction(0))


def analyze(validation_path, training_path, fit_path, output_path):
    started = time.perf_counter()
    with verified_archive(validation_path, VALIDATION_SHA) as archive:
        raw_rows = archive.read("results/science/EPISODES.jsonl.gz")
        assert hashlib.sha256(raw_rows).hexdigest() == EPISODES_SHA
        rows = [json.loads(line) for line in gzip.decompress(raw_rows).splitlines()]
        frozen_result = json.loads(archive.read("results/science/RESULTS.json"))
        field_raw = archive.read("results/INPUT_FIELDS.npz")
        assert hashlib.sha256(field_raw).hexdigest() == FIELD_SHA
    with verified_archive(training_path, TRAIN_SHA) as archive:
        train_raw = archive.read("results/TRAIN_EPISODES.jsonl.gz")
        assert hashlib.sha256(train_raw).hexdigest() == TRAIN_MEMBER_SHA
        train = [json.loads(line) for line in gzip.decompress(train_raw).splitlines()]
    with verified_archive(fit_path, FIT_SHA) as archive:
        fit = json.loads(archive.read("results/science/RESULTS.json"))
    assert len(rows) == 1536 and len(train) == 384
    assert all(row["split"] == "train" for row in train)
    assert len({row["row_id"] for row in rows}) == 1536
    result = dict(schema="hepta.hcsn.posterior-validation-posthoc-records.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(), source_validation_commit="93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
        input_sha256=dict(validation=VALIDATION_SHA, training=TRAIN_SHA, fit=FIT_SHA),
        posthoc=True, new_seeds=0, model_forward_calls=0, filter_calls=0,
        optimizer_calls=0, lp_calls=0, candidate_changes=0, threshold_changes=0,
        arithmetic_scope="Saved predictions and exact linear decompositions only; no model imports or generator replay.",
        per_family={}, high_hazard={}, training_belief={}, stored_coefficients={})
    names = [item["name"] for item in frozen_result["scenarios"]]
    feature_names = ["u"+str(i) for i in range(4)] + [
        "u"+"".join(map(str, ids)) for ids in combinations_with_replacement(range(4), 3)]
    for name in names:
        group = [row for row in rows if row["scenario"] == name]
        assert len(group) == 256 and len({row["seed"] for row in group}) == 128
        result["per_family"][name] = {}
        for representation in ("hcsn", "ewma"):
            parent, candidate = representation+"_parent", representation+"_posterior"
            methods = [parent, candidate, "unknown_bayes", "known_process_bayes"] + [candidate+"_"+m for m in MODES]
            panel = {m:dict(vs_parent=comparison(group, m, parent),
                           vs_candidate=comparison(group, m, candidate)) for m in methods}
            for m in methods:
                assert panel[m]["vs_parent"]["accuracy"] == frozen_result["summaries"][name]["methods"][m]["accuracy"]
            recorded = frozen_result["summaries"][name]["comparisons"][candidate+"__vs__"+parent]
            assert all(panel[candidate]["vs_parent"][k] == recorded[k] for k in (
                "repairs", "regressions", "both_correct", "both_wrong", "mean_accuracy_change"))
            result["per_family"][name][representation] = panel
    hazardous = [row for row in rows if row["scenario"] == "markov_high_hazard"]
    for representation in ("hcsn", "ewma"):
        parent, candidate = representation+"_parent", representation+"_posterior"
        methods = ["unknown_bayes", "known_process_bayes"] + [candidate+"_"+m for m in MODES]
        regressed = [row for row in hazardous if correct(row, parent) and not correct(row, candidate)]
        ids = {row["row_id"] for row in regressed}
        weights = read_f32_field(field_raw, representation+"_posterior_probe")
        priors = read_f32_field(field_raw, representation+"_prior")
        assert all(weights[24+2*i] == -weights[25+2*i] for i in range(12))
        result["stored_coefficients"][representation] = dict(
            old_feature_support={feature_names[j]:float(w) for j, w in enumerate(weights[:24]) if w},
            posterior_plus_coefficients={str(j):float(weights[24+2*j]) for j in range(12) if weights[24+2*j]},
            q_pairs_exactly_antisymmetric=True,
            q_uniform_prior_exact_score=str(sum(weights[24:], Fraction(0))/24))
        interventions = {}
        for method in methods:
            current = {row["row_id"] for row in hazardous if correct(row, parent) and not correct(row, method)}
            interventions[method] = dict(
                comparison_to_parent=comparison(hazardous, method, parent),
                comparison_to_candidate=comparison(hazardous, method, candidate),
                original_regressions_rescued=len(ids-current),
                original_regressions_remaining=len(ids&current),
                new_regressions_outside_original=len(current-ids),
                rescued_row_ids=sorted(ids-current), remaining_row_ids=sorted(ids&current),
                new_regression_row_ids=sorted(current-ids))
        detailed = []
        for row in regressed:
            old = dot(weights[:24], row["features"][representation])
            q = dot(weights[24:], row["joint"])
            prior = dot(priors[:24], row["features"][representation])
            label = row["label"]
            detailed.append(dict(
                row_id=row["row_id"], seed=row["seed"], mirror=row["mirror"], label=label,
                stored_scores={m:row["scores"][m] for m in [parent, candidate]+methods},
                correct={m:correct(row, m) for m in [parent, candidate]+methods},
                exact_linear_decomposition=dict(
                    signed_parent=float(label*prior), signed_old_feature_part=float(label*old),
                    signed_q_part=float(label*q), signed_total=float(label*(old+q)),
                    signed_old_part_change=float(label*(old-prior)),
                    old_part_prediction_correct=prediction(old)==label,
                    q_part_prediction_correct=prediction(q)==label,
                    total_prediction_correct=prediction(old+q)==label,
                    exact_signed_old_part=str(label*old), exact_signed_q_part=str(label*q))))
            assert prediction(old+q) == prediction(row["scores"][candidate])
        result["high_hazard"][representation] = dict(
            original_regressions=len(ids), original_regression_row_ids=sorted(ids),
            independent_seed_count=len({row["seed"] for row in regressed}),
            interventions=interventions, regression_records=detailed)
        plan = fit["probes"][representation]
        failures, categories = [], Counter()
        for k, (index, sign, margin, role) in enumerate(zip(
                plan["old_constraint_row_indices"], plan["constraint_signs"],
                plan["required_margins"], plan["constraint_roles"])):
            row = train[index]
            value = row["scores"]["unknown_bayes"]
            signed = Fraction(sign)*Fraction.from_float(value)
            required = Fraction.from_float(margin)
            if signed >= required:
                continue
            kind = "opposite_sign" if signed < 0 else ("zero_margin" if signed == 0 else "positive_but_insufficient_margin")
            categories[kind] += 1
            failures.append(dict(constraint_index=k, train_row_index=index,
                row_id=row["row_id"], seed=row["seed"], mirror=row["mirror"],
                kind=row["kind"], constraint_role=role, required_sign=sign,
                true_label=row["label"], belief_prediction=prediction(value),
                belief_score=value, signed_belief_margin=float(signed), required_margin=margin,
                failure_kind=kind, prediction_matches_required=prediction(value)==sign,
                required_sign_matches_truth=sign==row["label"],
                belief_prediction_matches_truth=prediction(value)==row["label"]))
        assert len(failures) == plan["belief_alone_failed_constraints"] == 16
        result["training_belief"][representation] = dict(
            protected_rows=len(plan["old_constraint_row_indices"]), failures=len(failures),
            categories=dict(categories), positive_margin_only_failures=categories["positive_but_insufficient_margin"],
            failed_predictions_wrong_against_required=sum(not x["prediction_matches_required"] for x in failures),
            failed_predictions_correct_against_truth=sum(x["belief_prediction_matches_truth"] for x in failures),
            protected_signs_wrong_against_truth=sum(not x["required_sign_matches_truth"] for x in failures),
            by_role=dict(Counter(x["constraint_role"] for x in failures)),
            by_kind=dict(Counter(x["kind"] for x in failures)), records=failures)
    h = set(result["high_hazard"]["hcsn"]["original_regression_row_ids"])
    e = set(result["high_hazard"]["ewma"]["original_regression_row_ids"])
    result["high_hazard_overlap"] = dict(intersection=sorted(h&e), hcsn_only=sorted(h-e), ewma_only=sorted(e-h))
    result["elapsed_seconds"] = time.perf_counter()-started
    result["status"] = "completed"
    payload = "{\n"+",\n".join("  "+json.dumps(k)+": "+json.dumps(v, ensure_ascii=False, allow_nan=False) for k, v in result.items())+"\n}\n"
    with Path(output_path).open("x", encoding="utf-8") as handle:
        handle.write(payload)
    print(payload, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("validation-archive", "training-archive", "fit-archive", "output-file"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    analyze(args.validation_archive, args.training_archive, args.fit_archive, args.output_file)
