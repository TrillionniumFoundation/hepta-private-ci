"""Synthetic raw-path, typed-inference and convex-fit verification; no real labels."""
import copy
from fractions import Fraction as F
import json
import math
from pathlib import Path
import random

from critic_inference import decide as old_decide
from freeze_decisions import HERE, sha, write
from .fitting import fit_suite
from .inference import decide, raw_features
from .raw_validation import EOS_IDS, PRINTABLE, reconstruct_token_bytes, replay_completed_output
from .uncertainty_observation import step_statistics


def tokenizer_fixture():
    vocabulary = {(chr(byte) if byte != 32 else "\u0120"): byte for byte in PRINTABLE}
    vocabulary.update({"\"abc\"": 1000, "é": 1001, "": 1002, "x" * 64: 1003, "a_b": 1004,
                       "<eos_one>": EOS_IDS[0], "<eos_two>": EOS_IDS[1]})
    return {"decoder": {"type": "ByteLevel"}, "normalizer": None,
            "model": {"type": "BPE", "vocab": vocabulary}, "added_tokens": [
                {"id": token, "content": "<eos_one>" if i == 0 else "<eos_two>", "special": True}
                for i, token in enumerate(EOS_IDS)]}


def raw_fixture(high_entropy=False, whole_token=False):
    raw, damaged = '"abc"', '"_b_"'
    tokens = [1000] if whole_token else list(raw.encode())
    tokens += [EOS_IDS[0]]
    position, steps, observations = 0, [], []
    for index, token in enumerate(tokens):
        terminal = token in EOS_IDS
        end = position if terminal else position + (5 if token == 1000 else 1)
        steps.append([token, position, end])
        support = sorted({token, *range(33, 52)}) if high_entropy and position in (1, 3) and not terminal else [token]
        scores = [0.0] * len(support)
        observations.append({"step_index": index, "selected_token_id": token, "is_eos": terminal,
            "support_token_ids": support, "post_warper_scores": scores, **step_statistics(support, scores, token)})
        position = end
    return damaged, {"action": "initial", "raw_text": raw, "output_token_count": len(tokens), "output_token_ids": tokens,
                     "terminal_eos_id": tokens[-1], "maximum_new_tokens": 6,
                     "termination_record": {"schema": "hepta.ndu.ascii-mask-termination.v1", "steps": steps},
                     "token_observations": observations}


def main():
    checks = []
    definition = tokenizer_fixture()
    table = reconstruct_token_bytes(definition)
    expected = {byte: bytes([byte]) for byte in PRINTABLE}
    expected[1000] = b'"abc"'
    assert table == expected
    checks.append("independent byte alphabet: space, added/EOS exclusion, Unicode/empty/underscore/long rejection")
    for high, whole in ((False, False), (True, False), (False, True)):
        damaged, row = raw_fixture(high, whole)
        replay = replay_completed_output(damaged, row, table)
        assert replay["ascii_bytes"] == 5 and replay["complete_singleton_witness_states"] == 6
        assert raw_features(damaged, row, "raw7") == [1.0, 5/63, 0.0, 0.0, 0.0, 1.0, len(row["output_token_ids"])/64]
        assert len(raw_features(damaged, row, "uncertainty10")) == 10
    checks.append("raw quoted captions and both singleton/whole-token EOS paths replay without cleanup")
    low_mask, low = raw_fixture()
    high_mask, high = raw_fixture(True)
    assert raw_features(low_mask, low, "raw7") == raw_features(high_mask, high, "raw7")
    heads = {"stop": {"weights": [-0.4] + [0.0]*9}, "refine": {"weights": [-0.45] + [0.0]*6 + [1.0, 0.0, 0.0]}}
    assert decide(raw_features(low_mask, low, "uncertainty10"), 6, heads, "uncertainty10", "ndu", 1/256)["action"] == "refine"
    assert decide(raw_features(high_mask, high, "uncertainty10"), 6, heads, "uncertainty10", "ndu", 1/256)["action"] == "initial"
    checks.append("same raw7 observations, different initial score uncertainty can change ten-coordinate action")
    def forbidden_support(row):
        observation = row["token_observations"][0]
        observation.update(support_token_ids=[34, 35], post_warper_scores=[0.0, 0.0])
        observation.update(step_statistics([34, 35], [0.0, 0.0], 34))
    mutations = [("stripped quotes", lambda r: r.update(raw_text="abc")),
                 ("offset", lambda r: r["termination_record"]["steps"][1].__setitem__(2, 3)),
                 ("premature EOS", lambda r: r["output_token_ids"].__setitem__(1, EOS_IDS[0])),
                 ("wrong terminal", lambda r: r.update(terminal_eos_id=EOS_IDS[1])),
                 ("nonconforming finite support", forbidden_support),
                 ("changed confidence", lambda r: r["token_observations"][0].update(selected_normalized_score_nll=1.0)),
                 ("projection substitute", lambda r: r.update(known_projected=r["raw_text"]))]
    for name, mutate in mutations:
        row = copy.deepcopy(low); mutate(row)
        try:
            replay_completed_output(low_mask, row, table)
        except ValueError:
            checks.append("reject raw " + name)
        else:
            raise AssertionError("accepted " + name)
    missing = copy.deepcopy(definition); del missing["model"]["vocab"]["\u0120"]
    try:
        reconstruct_token_bytes(missing)
    except ValueError:
        checks.append("missing known-space singleton rejects before replay")
    else:
        raise AssertionError("accepted incomplete byte coverage")
    future = copy.deepcopy(low); future["action"] = "refine"
    try:
        raw_features(low_mask, future, "uncertainty10")
    except ValueError:
        checks.append("feature API rejects refinement records")
    else:
        raise AssertionError("accepted future response feature")
    rng = random.Random(20261220)
    for i in range(64):
        x = [1.0, (4 + i % 60)/63, 0.0, 0.0, 0.0, 1.0, (i % 65)/64]
        weights = {action: {"weights": [rng.uniform(-1, 1) for _ in range(7)]} for action in ("stop", "refine")}
        for method in ("ndu", "expected_value"):
            new = decide(x, i % 65, weights, "raw7", method, 1/256)
            prior = old_decide(x, i % 65, weights, method, 1/256)
            assert {key: value for key, value in new.items() if key != "feature_family"} == prior
        checks.append("raw7 retains frozen arithmetic " + str(i))
    training, calibration = [], []
    for index in range(64):
        n, tokens = 8 + index % 20, 2 + index % 7
        confidence = [(index % 5)/4, max((index % 5)/4, (index % 3)/2), (index % 7)/6]
        x = [1.0, n/63, 0.0, 0.0, 0.0, 1.0, tokens/64]
        q0 = F(1 + index % 7, 8)
        q1 = max(F(0), min(F(1), q0 + (F(1, 4) if index % 3 else -F(1, 4))))
        if index >= 32:
            q0 = q1 = F(1, 2)
        example = {"packet_index": index, "experimental_split": "train" if index < 32 else "calibration",
                   "participant_id": "synthetic_train" if index < 32 else "synthetic_calibration",
                   "features": {"raw7": x, "uncertainty10": x + confidence}, "initial_output_tokens": tokens,
                   "refine_output_tokens": 2 + index % 5, "quality": {"initial": str(q0), "refine": str(q1)}}
        (training if index < 32 else calibration).append(example)
    plan = json.loads((HERE / "constrained_controller/PLAN.json").read_text())
    suite = fit_suite(training, calibration, plan)
    assert len(suite["candidates"]) == 36 and len(suite["selected"]) == 12
    assert all(item["regularization"] == "1" for key, item in suite["selected"].items() if key.endswith("/eta_0"))
    maximum_residual = 0.0
    for candidate in suite["candidates"].values():
        family, method, eta = candidate["feature_family"], candidate["method"], float(F(candidate["eta"]))
        regularization = float(F(candidate["regularization"]))
        for action, data in candidate["heads"].items():
            w = data["weights"]
            residual_terms = []
            for row in training:
                x = row["features"][family]
                q = float(F(row["quality"]["initial" if action == "stop" else "refine"]))
                cost = 0 if action == "stop" else eta * row["refine_output_tokens"]
                predictor = math.fsum(a*b for a, b in zip(x, w))
                residual_terms.append((x, math.exp(predictor) - math.exp(cost-q) if method == "ndu" else predictor - (q-cost)))
            gradient = [math.fsum(x[j]*error for x, error in residual_terms)/32 + regularization*w[j] for j in range(len(w))]
            norm = math.sqrt(math.fsum(value*value for value in gradient))
            maximum_residual = max(maximum_residual, norm)
            assert norm <= 1e-9 and abs(w[0]-w[5]) <= 1e-9 and all(abs(w[j]) <= 1e-14 for j in (2,3,4))
    checks.append("all 72 typed heads satisfy independent scalar-loop gradients and duplicate/zero-column conditions")
    checks.append("36 candidates, 12 families and calibration ties choose largest lambda without test data")
    here = Path(__file__).resolve().parent
    report = {"schema": "hepta.ndu.constrained-controller-core-verification.v1", "passed": True, "check_count": len(checks),
              "checks": checks, "maximum_independent_gradient_norm": maximum_residual, "actual_model_calls": 0,
              "real_scoring_targets_read": False, "full_real_tokenizer_admission_claimed": False,
              "source_sha256": {name: sha((here/name).read_bytes()) for name in
                                ("inference.py", "raw_validation.py", "fitting.py", "verify_core.py")}}
    write(here / "CORE_VERIFICATION.json", report)
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}))


if __name__ == "__main__":
    main()
