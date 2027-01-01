"""Read the saved arrays with separate probability-domain and integer oracles."""
from fractions import Fraction
import json
import math

import numpy as np

from diagnostic_contract import ARTIFACTS, FAMILIES, LENGTH, METHODS, PAIRS, SEED_BASE, SHAPES


def decode(path):
    with np.load(path, allow_pickle=False) as archive:
        return {k: archive[k].astype(np.float64) for k in
                ("prior", "transition", "emission", "readout", "regime_prior", "reset")}


def reference_step(weights, joint, observation, cursor):
    if cursor:
        rho = float(weights["reset"][0])
        pi = weights["regime_prior"]/weights["regime_prior"].sum()
        joint = (1-rho)*joint + rho*pi[:, None]*joint.sum(axis=0)[None, :]
        joint = np.einsum("kij,kj->ki", weights["transition"], joint)
    forecast = float((joint*weights["emission"][:, 1, :]).sum())
    result = joint*weights["emission"][:, (observation+1)//2, :]
    result = result/result.sum()
    return forecast, result


def integer_oracle(masses, observation, cursor, denominator):
    plus, minus = masses
    if cursor:
        plus, minus = ((denominator-1)*plus+minus, plus+(denominator-1)*minus)
    forecast = Fraction(4*plus+minus, 5*(plus+minus))
    plus, minus = ((4*plus, minus) if observation == 1 else (plus, 4*minus))
    return forecast, Fraction(plus, plus+minus), (plus, minus)


def verify_saved(root, out, call):
    arrays = {n: np.load(out/(n+".npy"), mmap_mode="r", allow_pickle=False) for n in SHAPES}
    for name, array in arrays.items():
        if array.shape != SHAPES[name] or array.dtype != np.dtype("<f8") or not np.isfinite(array).all():
            raise ValueError("saved array shape/type/finiteness")
    output = arrays["outputs"]
    maximum_readout_domain_error = max(0.0, -float(output.min()), float(output.max())-1)
    maximum_readout_normalization_error = float(np.max(abs(output.sum(axis=-1)-1)))
    if maximum_readout_domain_error > 1e-12 or maximum_readout_normalization_error > 1e-12:
        raise ValueError("saved unmodified readout numerical bounds")
    rows = [json.loads(s) for s in (out/"INPUTS.jsonl").read_text().splitlines()]
    records = [json.loads(s) for s in (out/"RECORDS.jsonl").read_text().splitlines()]
    if len(rows) != 256 or len(records) != 256:
        raise ValueError("saved complete stream count")
    expected = [(family, pair, mirror, SEED_BASE+100_000*i+pair, denominator)
                for i, (family, denominator) in enumerate(FAMILIES)
                for pair in range(PAIRS) for mirror in (1, -1)]
    errors = {n: 0.0 for n in ("joint", "forecast", "readout", "oracle", "mirror", "metric", "decomposition")}

    def compare(name, a, b, tolerance=1e-12):
        error = float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
        errors[name] = max(errors[name], error)
        if not math.isfinite(error) or error > tolerance:
            raise ValueError("independent saved comparison: "+name)

    weights = [call("independent_weight_decode", decode, root/"weights"/item[0]) for item in ARTIFACTS]
    for row_index, (row, record, identity) in enumerate(zip(rows, records, expected)):
        actual = tuple(row[k] for k in ("family", "pair", "mirror", "seed", "hazard_denominator"))
        if actual != identity or any(record[k] != row[k] for k in ("family", "pair", "mirror", "seed")):
            raise ValueError("saved input identity/order")
        if any(len(row[k]) != LENGTH or any(type(x) is not int or x not in (-1, 1) for x in row[k])
               for k in ("observations", "latent_truth")):
            raise ValueError("saved observation/latent sequence")
        if row_index % 2:
            if any(row[k] != [-x for x in rows[row_index-1][k]] for k in ("observations", "latent_truth")):
                raise ValueError("complete sign mirror")
            compare("mirror", arrays["log_joint"][:, row_index], arrays["log_joint"][:, row_index-1, :, :, ::-1])
            compare("mirror", arrays["forecast"][:, row_index]+arrays["forecast"][:, row_index-1], 1)
        masses = (1, 1)
        oracle_metrics = dict(observation_nll=0., observation_brier=0., latent_nll=0., latent_brier=0., latent_accuracy=0.)
        compare("oracle", arrays["oracle_posterior"][row_index, 0], 0.5)
        for cursor, (observation, truth) in enumerate(zip(row["observations"], row["latent_truth"])):
            forecast, q, masses = call("independent_exact_oracle_step", integer_oracle,
                                       masses, observation, cursor, identity[-1])
            compare("oracle", arrays["oracle_forecast"][row_index, cursor], float(forecast), 0)
            compare("oracle", arrays["oracle_posterior"][row_index, cursor+1], float(q), 0)
            oracle_metrics["observation_nll"] -= math.log(float(forecast if observation == 1 else 1-forecast))/LENGTH
            oracle_metrics["observation_brier"] += (float(forecast)-int(observation == 1))**2/LENGTH
            oracle_metrics["latent_nll"] -= math.log(float(q if truth == 1 else 1-q))/LENGTH
            oracle_metrics["latent_brier"] += (float(q)-int(truth == 1))**2/LENGTH
            oracle_metrics["latent_accuracy"] += int((q > Fraction(1, 2)) == (truth == 1))/LENGTH
        oracle_metrics["terminal_accuracy"] = int((q > Fraction(1, 2)) == (row["latent_truth"][-1] == 1))
        for name, value in oracle_metrics.items():
            compare("metric", record["metrics"]["oracle"][name], value, 1e-10)
        if record["oracle_terminal_fraction"] != [str(q.numerator), str(q.denominator)]:
            raise ValueError("terminal exact oracle identity")
        for method, model in enumerate(weights):
            joint = model["prior"]/model["prior"].sum()
            compare("joint", np.exp(arrays["log_joint"][method, row_index, 0]), joint)
            metrics = dict(observation_nll=0., observation_brier=0., latent_nll=0., latent_brier=0., latent_accuracy=0.)
            for cursor, (observation, truth) in enumerate(zip(row["observations"], row["latent_truth"])):
                w = joint.sum(axis=1)
                mus = (joint[:, 0]-joint[:, 1])/w
                mu = float(w@mus)
                gamma = 2*model["emission"][:, 1, 0]-1
                rho = float(model["reset"][0]) if cursor else 0.
                if cursor:
                    gamma = gamma*(1-2*model["transition"][:, 1, 0])
                pi = model["regime_prior"]/model["regime_prior"].sum()
                wg, wgm, pg = float(w@gamma), float(w@(gamma*mus)), float(pi@gamma)
                covariance = float(w@((gamma-wg)*(mus-mu)))
                gain = (1-rho)*wg+rho*pg
                marginal, term = gain*mu, (1-rho)*covariance
                forecast, joint = call("probability_reference_step", reference_step, model, joint, observation, cursor)
                compare("decomposition", arrays["decomposition"][method, row_index, cursor],
                        (mu, wg, wgm, covariance, pg, gain, marginal, term, marginal+term, marginal+term-(2*forecast-1)))
                output = model["readout"]@joint.ravel()
                compare("joint", np.exp(arrays["log_joint"][method, row_index, cursor+1]), joint)
                compare("forecast", arrays["forecast"][method, row_index, cursor], forecast)
                compare("readout", arrays["outputs"][method, row_index, cursor], output)
                metrics["observation_nll"] -= math.log(forecast if observation == 1 else 1-forecast)/LENGTH
                metrics["observation_brier"] += (forecast-int(observation == 1))**2/LENGTH
                metrics["latent_nll"] -= math.log(float(joint[:, 0 if truth == 1 else 1].sum()))/LENGTH
                metrics["latent_brier"] += (float(output[0])-int(truth == 1))**2/LENGTH
                saved_output = arrays["outputs"][method, row_index, cursor]
                metrics["latent_accuracy"] += int((saved_output[0] > saved_output[1]) == (truth == 1))/LENGTH
            metrics["terminal_accuracy"] = int((saved_output[0] > saved_output[1]) == (row["latent_truth"][-1] == 1))
            for name, value in metrics.items():
                compare("metric", record["metrics"][METHODS[method]][name], value, 1e-10)
    return dict(accepted=True, rows=256, seed_pairs=128, methods=2,
                maximum_readout_domain_error=maximum_readout_domain_error,
                maximum_readout_normalization_error=maximum_readout_normalization_error,
                saved_array_values=sum(x.size for x in arrays.values()), maximum_absolute_errors=errors,
                actor_imports_in_checker=0, regenerated_streams=0, original_r1_recovery=False,
                note="Independent probability-domain filter and integer-mass oracle; exact runtime actor decisions preserved near ties.")
