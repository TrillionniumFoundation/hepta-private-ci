"""Independent consistency probes; preserve initial failures before repairs."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.belief_organ_20261231 import owner as module
from tools.hcsn.belief_organ_20261231.owner import OrganOwner, canonical, sha
from tools.hcsn.numeric_belief_20261231.compiler import compile_bank


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def setup(directory):
    instance = OrganOwner(Path(directory)/"review.sqlite3")
    models = [compile_bank((p,), (h,))[0] for p, h in ((.75, .125), (.625, .25))]
    instance.create("review", list(zip(("slow", "fast"), models)),
                    np.array([.25, .75], dtype="<f4"))
    return instance, models


def change_event(instance, sequence, changer):
    observation, raw = instance.db.execute(
        "SELECT observation,result FROM belief_organ_events WHERE organ=? AND seq=?",
        ("review", sequence)).fetchone()
    result = json.loads(raw)
    result.pop("commit")
    observation = changer(result, observation)
    result["commit"] = sha(canonical(result))
    raw = canonical(result)
    instance.db.execute("UPDATE belief_organ_events SET observation=?,result=?,result_sha=? "
                        "WHERE organ=? AND seq=?", (observation, raw, sha(raw), "review", sequence))


def corrupt_observation(result, observation):
    observation = -observation
    result["observation"] = observation
    result["input_sha"] = sha(canonical(observation))
    return observation


def corrupt_values(result, observation):
    result["values"] = [-.25, 1.25]
    return observation


def corrupt_previous(result, observation):
    result["previous"] = "0"*64
    return observation


def corrupt_schema(result, observation):
    result["schema"] = "unrelated.schema.v1"
    return observation


def rejection_probe(name, mutation, retry_observation=1):
    with tempfile.TemporaryDirectory() as directory:
        instance, models = setup(directory)
        try:
            for sequence, observation in enumerate((1, -1, 1)):
                instance.observe("review", sequence, observation)
            mutation(instance, models)
            try:
                result = instance.observe("review", 0, retry_observation)
            except ValueError as error:
                return dict(name=name, rejected=True, error=str(error))
            return dict(name=name, rejected=False, returned_observation=result["observation"],
                        returned_values=result["values"], returned_schema=result["schema"])
        finally:
            instance.close()


def rational_oracle(observations, p, h):
    total, plus = F(0), F(0)
    for hidden in product((-1, 1), repeat=len(observations)):
        value = F(1, 2)
        for i, (observed, latent) in enumerate(zip(observations, hidden)):
            value *= p if observed == latent else 1-p
            if i:
                value *= 1-h if latent == hidden[i-1] else h
        total += value
        if hidden[-1] == 1:
            plus += value
    return total, plus


def oracle_probe():
    priors = (F(1, 4), F(3, 4))
    channels = ((F(3, 4), F(1, 8)), (F(5, 8), F(1, 4)))
    max_error, count = 0., 0
    with tempfile.TemporaryDirectory() as directory:
        instance, models = setup(directory)
        try:
            for index, observations in enumerate(product((-1, 1), repeat=5)):
                name = "oracle/"+str(index)
                instance.create(name, list(zip(("slow", "fast"), models)),
                                np.array([.25, .75], dtype="<f4"))
                previous_mass = F(1)
                for sequence, observation in enumerate(observations):
                    pairs = [rational_oracle(observations[:sequence+1], p, h) for p, h in channels]
                    mass = sum(weight*pair[0] for weight, pair in zip(priors, pairs))
                    plus = sum(weight*pair[1] for weight, pair in zip(priors, pairs))
                    result = instance.observe(name, sequence, observation)
                    errors = [abs(result["evidence"]-float(mass/previous_mass)),
                              abs(result["values"][0]-float(plus/mass)),
                              abs(result["cumulative_log_evidence"]-np.log(float(mass)))]
                    errors.extend(abs(result["model_weights"][i]-float(priors[i]*pairs[i][0]/mass))
                                  for i in range(2))
                    max_error = max(max_error, *errors)
                    for prior, pair in zip(priors, pairs):
                        assert -result["cumulative_log_evidence"] <= -np.log(float(pair[0]))-np.log(float(prior))+1e-12
                    previous_mass = mass
                    count += 1
            assert max_error < 1e-12
            return dict(name="independent_asymmetric_prior_rational_oracle", passed=True,
                        full_sequences=32, prefix_events=count, max_absolute_error=float(max_error))
        finally:
            instance.close()


def atomic_insert_failure():
    with tempfile.TemporaryDirectory() as directory:
        instance, _ = setup(directory)
        try:
            before = instance.snapshot_organ("review")
            instance.db.execute("CREATE TRIGGER organ_insert_failure BEFORE INSERT ON belief_organ_events "
                                "BEGIN SELECT RAISE(ABORT,'independent-insert-fault'); END")
            try:
                instance.observe("review", 0, 1)
            except Exception as error:
                if "independent-insert-fault" not in str(error):
                    raise
            else:
                raise AssertionError("injected insertion fault did not fire")
            instance.db.execute("DROP TRIGGER organ_insert_failure")
            after = instance.snapshot_organ("review")
            child_events = instance.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            organ_events = instance.db.execute("SELECT COUNT(*) FROM belief_organ_events").fetchone()[0]
            assert before == after and child_events == organ_events == 0
            return dict(name="organ_event_insert_failure_rollback", passed=True,
                        child_events=child_events, organ_events=organ_events, unchanged=before == after)
        finally:
            instance.close()


def probes():
    result = []
    for name, change, request in (("historical_input_rewrite", corrupt_observation, -1),
                                  ("historical_invalid_probability", corrupt_values, 1),
                                  ("historical_chain_rewrite", corrupt_previous, 1),
                                  ("historical_schema_rewrite", corrupt_schema, 1)):
        result.append(rejection_probe(name, lambda instance, models, change=change:
                                      change_event(instance, 0, change), request))
    result.append(rejection_probe("closed_child_rejected", lambda instance, models:
                  instance.db.execute("UPDATE sessions SET closed=1 WHERE id='review/lease/1'")))
    result.append(rejection_probe("revoked_child_model_rejected", lambda instance, models:
                  instance.db.execute("UPDATE models SET revoked=1 WHERE id=?", (models[1].identity,))))
    result.append(rejection_probe("copied_child_scope_rejected", lambda instance, models:
                  instance.db.execute("UPDATE sessions SET cell='review/cell/0' WHERE id='review/lease/1'")))
    result.append(atomic_insert_failure())
    result.append(oracle_probe())
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    source_before = digest(module.__file__)
    outcomes = probes()
    assert digest(module.__file__) == source_before
    record = dict(schema="hepta.belief-organ-independent-review.v1", owner_source_sha256=source_before,
                  owner_runtime=module.RUNTIME, reviewer_source_sha256=digest(__file__),
                  observations="no scientific quality panel; synthetic functional probes only",
                  results=outcomes, all_required_rejections=all(row.get("rejected", True) for row in outcomes))
    Path(arguments.output).write_bytes(json.dumps(record, sort_keys=True, indent=2, allow_nan=False).encode()+b"\n")
    print(json.dumps(record, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
