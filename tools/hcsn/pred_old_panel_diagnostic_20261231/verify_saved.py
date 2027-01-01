"""Independent saved-trace checks; never imports an actor or its compiler."""
import argparse
from fractions import Fraction
import io
import json
import math
from pathlib import Path

from contract import ARRAYS, ARRAY_BYTES, MODEL_ID, WEIGHT_SHA, line
from contract import read_bounded, read_panel, require, sha


def verify_saved(output, archive, observed_work=None):
    import numpy as np

    observed_work = {} if observed_work is None else observed_work
    for key in ("independent_weight_decode", "saved_probability_reference_steps",
                "saved_independent_exact_oracle_updates"):
        observed_work.setdefault(key, 0)
    output = Path(output)
    rows, _ = read_panel(archive)
    selected = b"".join(line(row) for row in rows)
    require(read_bounded(output / "SELECTED_ORIGINAL_RECORDS.jsonl", 4*1024*1024)
            == selected, "selected original records")
    raw = read_bounded(output / "ORIGINAL_REGIME.npz", 2682)
    require(sha(raw) == WEIGHT_SHA, "checker original weights")
    observed_work["independent_weight_decode"] += 1
    with np.load(io.BytesIO(raw), allow_pickle=False) as stored:
        parameters = {name: np.array(stored[name], dtype=np.float64)
                      for name in ("prior", "transition", "emission", "readout",
                                   "regime_prior", "reset")}
        metadata = json.loads(stored["metadata"].tobytes())
    require(metadata["identity"] == MODEL_ID, "checker model identity")
    prior, transition, emission = (parameters[k] for k in ("prior", "transition", "emission"))
    readout = parameters["readout"]
    redraw = parameters["regime_prior"] / parameters["regime_prior"].sum()
    rho = float(parameters["reset"][0])
    require(prior.shape == (12, 2) and np.array_equal(prior, np.ones((12, 2)))
            and np.array_equal(readout[0], np.tile([1., 0.], 12))
            and np.array_equal(readout[1], np.tile([0., 1.], 12))
            and rho == 1/128, "probability readout profile")
    p, hazard = emission[:, 1, 0], transition[:, 1, 0]
    require(np.array_equal(transition[:, 0, 0], 1-hazard)
            and np.array_equal(transition[:, 0, 1], hazard)
            and np.array_equal(transition[:, 1, 1], 1-hazard)
            and np.array_equal(emission[:, 0, 0], 1-p)
            and np.array_equal(emission[:, 0, 1], p)
            and np.array_equal(emission[:, 1, 1], 1-p), "symmetric frozen law")
    arrays, payload = {}, 0
    for name, shape in ARRAYS.items():
        file = output / (name + ".npy")
        expected = math.prod(shape) * 8
        require(file.stat().st_size <= expected + 256, "NPY header bound")
        array = np.load(file, allow_pickle=False, mmap_mode="r")
        require(array.shape == shape and array.dtype.str == "<f8"
                and np.isfinite(array).all(), "complete finite array: " + name)
        arrays[name] = array
        payload += array.nbytes
    require(payload == ARRAY_BYTES, "fixed total array payload")
    episodes_raw = read_bounded(output / "EPISODES.jsonl", 4*1024*1024)
    require(episodes_raw.endswith(b"\n"), "complete episodes")
    episodes = [json.loads(item) for item in episodes_raw.splitlines()]
    require(len(episodes) == 512, "complete episode count")
    maximum = {key: 0. for key in ("joint", "log_joint_projection", "forecast",
        "outputs", "decomposition", "oracle", "saved_score", "saved_nll",
        "episode_metrics", "mirror")}
    steps = oracle_updates = reference_sign_uncertain = 0

    def close(name, a, b, tolerance):
        error = float(np.max(np.abs(np.asarray(a) - np.asarray(b))))
        require(math.isfinite(error) and error <= tolerance, "checker mismatch: " + name)
        maximum[name] = max(maximum[name], error)

    for index, (row, episode) in enumerate(zip(rows, episodes)):
        require(episode["index"] == index and episode["input_sha256"] == row["input_sha256"]
                and episode["family"] == row["family"] and episode["pair"] == row["pair"]
                and episode["mirror"] == row["mirror"], "episode identity")
        require(type(episode.get("cursor")) is int and episode["cursor"] == 64
                and type(episode.get("terminal_label")) is int
                and episode["terminal_label"] == row["label"]
                and episode.get("per_step_latent_truth_available") is False,
                "terminal-only observation and label contract")
        require(set(episode["saved_baselines"]) == {"base", "hcsn_fast"},
                "exact saved baseline inventory")
        for name in ("base", "hcsn_fast"):
            expected_saved = {
                "score": row["scores"][name],
                "observation_nll": row["prequential_log_loss"][name],
                "correct": int((1 if row["scores"][name] > 0 else -1) == row["label"]),
            }
            actual_saved = episode["saved_baselines"][name]
            require(actual_saved == expected_saved
                    and all(type(actual_saved[key]) is type(value)
                            for key, value in expected_saved.items()),
                    "original saved baseline values and types: " + name)
        joint = prior / prior.sum()
        close("joint", arrays["joint"][index, 0], joint, 1e-12)
        close("log_joint_projection", np.exp(arrays["log_joint"][index]),
              arrays["joint"][index], 1e-14)
        close("joint", arrays["joint"][index].sum(axis=(1, 2)), 1., 1e-12)
        oracle_plus = oracle_minus = Fraction(1, 2)
        op = Fraction(4, 5)
        oh = Fraction(1, 8) if row["family"] == "markov_iid" else Fraction(1, 4)
        close("oracle", arrays["oracle_posterior_plus"][index, 0], .5, 0.)
        nll = brier = oracle_nll = oracle_brier = 0.
        for t, sign in enumerate(row["observations"]):
            observed_work["saved_probability_reference_steps"] += 1
            # Independent probability-domain reference; does not call log-state code.
            current_gamma = (2*p-1) * (1-2*hazard) if t else 2*p-1
            effective_rho = rho if t else 0.
            saved = arrays["joint"][index, t]
            w = saved.sum(axis=1)
            mean = float((saved[:, 0]-saved[:, 1]).sum())
            eg = float(np.dot(w, current_gamma))
            cross = float(np.dot(current_gamma, saved[:, 0]-saved[:, 1]))
            covariance = cross-eg*mean
            redraw_gamma = float(np.dot(redraw, current_gamma))
            gain = (1-effective_rho)*eg + effective_rho*redraw_gamma
            marginal, correlated = gain*mean, (1-effective_rho)*covariance
            predicted_mean = marginal+correlated
            decomposition = [mean, eg, cross, covariance, redraw_gamma, gain,
                             marginal, correlated, predicted_mean,
                             predicted_mean-(2*arrays["forecast_plus"][index, t]-1)]
            close("decomposition", arrays["decomposition"][index, t],
                  decomposition, 1e-12)
            require(abs(decomposition[-1]) <= 1e-12, "forecast decomposition gate")
            if t:
                mixed = (1-rho)*joint + rho*redraw[:, None]*joint.sum(axis=0)
                before = np.einsum("mij,mj->mi", transition, mixed)
                next_plus = (1-oh)*oracle_plus+oh*oracle_minus
                next_minus = oh*oracle_plus+(1-oh)*oracle_minus
            else:
                before = joint
                next_plus, next_minus = oracle_plus, oracle_minus
            forecast = float(np.sum(before*emission[:, 1, :]))
            close("forecast", arrays["forecast_plus"][index, t], forecast, 1e-12)
            plus = sign == "+"
            probability = forecast if plus else 1-forecast
            nll -= math.log(probability)
            brier += (forecast-int(plus))**2
            weighted = before*emission[:, int(plus), :]
            joint = weighted/weighted.sum()
            close("joint", arrays["joint"][index, t+1], joint, 1e-12)
            close("outputs", arrays["outputs"][index, t], readout @ joint.ravel(), 1e-12)
            steps += 1
            observed_work["saved_independent_exact_oracle_updates"] += 1
            oracle_forecast = op*next_plus+(1-op)*next_minus
            close("oracle", arrays["oracle_forecast_plus"][index, t],
                  float(oracle_forecast), 0.)
            evidence_plus = next_plus*(op if plus else 1-op)
            evidence_minus = next_minus*(1-op if plus else op)
            total = evidence_plus+evidence_minus
            oracle_plus, oracle_minus = evidence_plus/total, evidence_minus/total
            close("oracle", arrays["oracle_posterior_plus"][index, t+1],
                  float(oracle_plus), 0.)
            oracle_nll -= math.log(float(oracle_forecast if plus else 1-oracle_forecast))
            oracle_brier += (float(oracle_forecast)-int(plus))**2
            oracle_updates += 1
        require(episode["oracle_terminal_exact"] ==
                [str(oracle_plus.numerator), str(oracle_plus.denominator)],
                "exact terminal oracle")
        score = float(joint[:, 0].sum()-joint[:, 1].sum())
        close("saved_score", score, row["scores"]["regime"], 1e-12)
        close("saved_nll", nll, row["prequential_log_loss"]["regime"], 1e-10)
        actual_score = float(arrays["outputs"][index, -1, 0]-arrays["outputs"][index, -1, 1])
        require((actual_score > 0) == (row["scores"]["regime"] > 0),
                "original terminal decision preserved, including ties")
        if abs(score) <= 1e-12:
            reference_sign_uncertain += 1
        else:
            require((score > 0) == (actual_score > 0), "reference non-marginal decision")
        target = int(row["label"] == 1)
        probability_correct = float(joint[:, 0 if target else 1].sum())
        expected = {
            "observation_nll": nll, "observation_brier": brier,
            "terminal_nll": -math.log(probability_correct),
            "terminal_brier": (float(joint[:, 0].sum())-target)**2,
            "correct": int((1 if actual_score > 0 else -1) == row["label"]),
        }
        oracle_correct = oracle_plus if target else oracle_minus
        oracle_expected = {
            "observation_nll": oracle_nll, "observation_brier": oracle_brier,
            "terminal_nll": -math.log(float(oracle_correct)),
            "terminal_brier": (float(oracle_plus)-target)**2,
            "correct": int((1 if oracle_plus > Fraction(1, 2) else -1) == row["label"]),
        }
        for name, metrics in (("regime", expected), ("oracle", oracle_expected)):
            for key, value in metrics.items():
                close("episode_metrics", episode[name][key], value,
                      0. if key == "correct" else 1e-10)
    for index in range(0, 512, 2):
        close("mirror", arrays["joint"][index, :, :, ::-1],
              arrays["joint"][index+1], 1e-12)
        close("mirror", 1-arrays["oracle_posterior_plus"][index],
              arrays["oracle_posterior_plus"][index+1], 1e-15)
    require(steps == oracle_updates == 32768, "reference work count")
    return {
        "accepted": True, "records": 512, "paired_units": 256,
        "probability_domain_reference_steps": steps,
        "independent_exact_oracle_updates": oracle_updates,
        "reference_scores_within_1e_minus_12_of_decision_boundary": reference_sign_uncertain,
        "actor_imports": 0, "actor_calls": 0, "latent_path_generation": 0,
        "raw_weight_decodes": 1,
        "max_absolute_discrepancy": maximum,
        "scope": "Saved full-trace agreement and old endpoints, not new holdout or population qualification.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify_saved(args.output, args.archive), sort_keys=True, allow_nan=False))
