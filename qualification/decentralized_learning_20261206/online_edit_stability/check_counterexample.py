#!/usr/bin/env python3
"""Exact finite certificate for a population-versus-pathwise spectral claim."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from math import comb
import os
from pathlib import Path
import platform
import resource
import sys
import time


def delta(t, large_keys):
    return F(4 * (t + 3 * large_keys), 16 + t + 15 * large_keys)


def violates(t, large_keys):
    return 9 * t - 69 * large_keys > 128


def crossing(horizon):
    alive, absorbed, first = {0: F(1)}, F(0), []
    for t in range(1, horizon + 1):
        next_alive, newly_absorbed = {}, F(0)
        for count, mass in alive.items():
            for bit in (0, 1):
                current = count + bit
                assert violates(t, current) == (delta(t, current) > F(32, 17))
                if violates(t, current):
                    newly_absorbed += mass / 2
                else:
                    next_alive[current] = next_alive.get(current, F(0)) + mass / 2
        absorbed += newly_absorbed
        alive = next_alive
        assert absorbed + sum(alive.values(), F(0)) == 1
        first.append({"time": t, "first_crossing_probability": newly_absorbed,
                      "ever_crossing_probability": absorbed,
                      "surviving_count_states": len(alive)})
    return absorbed, first


def encode(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator),
                "display_float": float(value)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def write(path, value):
    b = (json.dumps(encode(value), sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(b)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(b).hexdigest()


def study():
    second_moment = (F(1, 4) ** 2 + 1) / 2
    assert second_moment == F(17, 32)
    fixed = []
    terminal_violation = F(0)
    for count in range(17):
        probability = F(comb(16, count), 2 ** 16)
        bad = delta(16, count) > 1 / second_moment
        fixed.append({"large_key_count": count, "probability": probability,
                      "weight_delta": delta(16, count), "violates_population_bound": bad})
        if bad:
            terminal_violation += probability
    assert sum(x["probability"] for x in fixed) == 1
    assert terminal_violation == F(1, 2 ** 16)
    assert delta(16, 0) == F(2)
    ever, first = crossing(128)
    enum_crossing, enum_terminal = 0, 0
    for bits in range(2 ** 16):
        count, ever_hit = 0, False
        for t in range(1, 17):
            count += (bits >> (t - 1)) & 1
            if violates(t, count):
                ever_hit = True
        enum_crossing += int(ever_hit)
        enum_terminal += int(violates(16, count))
    assert first[15]["ever_crossing_probability"] == F(enum_crossing, 2 ** 16)
    assert terminal_violation == F(enum_terminal, 2 ** 16)
    assert first[13]["ever_crossing_probability"] == 0
    assert first[14]["ever_crossing_probability"] == F(1, 2 ** 15)
    correlated = []
    for label, all_large in (("all_small", False), ("all_large", True)):
        values = [delta(t, t if all_large else 0) for t in range(1, 129)]
        hits = [t for t, value in enumerate(values, 1) if value > F(32, 17)]
        correlated.append({"latent_path": label, "probability": F(1, 2),
                           "first_crossing": hits[0] if hits else None,
                           "weight_deltas": values,
                           "conditional_second_moment_after_first": F(1) if all_large else F(1, 16)})
    assert correlated[0]["first_crossing"] == 15 and correlated[1]["first_crossing"] is None
    return {"schema": "hepta.online-edit-stability.exact-certificate.v1",
            "population_second_moment": second_moment, "candidate_population_bound": 1 / second_moment,
            "fixed_t16": fixed, "terminal_violation_probability_t16": terminal_violation,
            "iid_ever_violation_through_t128": ever, "iid_first_crossings": first,
            "enumeration": {"paths": 2 ** 16, "ever_crossing_paths": enum_crossing,
                            "terminal_crossing_paths": enum_terminal, "horizon": 16},
            "shared_latent_paths": correlated,
            "correlated_ever_violation_through_t128": F(1, 2),
            "sqrt_t_bound_t16": F(2), "all_small_delta_t16": delta(16, 0),
            "counts": {"fixed_count_cases": 17, "dp_prefixes": 128,
                       "enumerated_binary_paths": 2 ** 16, "correlated_paths": 2,
                       "provider_calls": 0, "model_fits": 0, "BP_calls": 0},
            "claims": {"population_alone_implies_pathwise_bound": False,
                       "batch_equivalence_refuted": False, "paper_LLM_experiments_reproduced": False,
                       "real_hepta_conditional_excitation_established": False,
                       "quality_gain_established": False, "pouw_established": False}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=False, exist_ok=False, mode=0o700)
    code = Path(__file__).read_bytes()
    protocol = Path(__file__).with_name("PROTOCOL.json").read_bytes()
    write(args.output / "INTENT.json", {"schema": "hepta.online-edit-stability.intent.v1",
          "started_unix_seconds": time.time(), "source_sha256": hashlib.sha256(code).hexdigest(),
          "protocol_sha256": hashlib.sha256(protocol).hexdigest(),
          "python": sys.version, "platform": platform.platform(), "automatic_retry": False})
    started = time.perf_counter()
    result = study()
    elapsed = time.perf_counter() - started
    digest = write(args.output / "RESULTS.json", result)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    write(args.output / "EXECUTION.json", {"schema": "hepta.online-edit-stability.execution.v1",
          "status": "completed", "exit_code": 0, "study_wall_seconds": elapsed,
          "user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
          "max_rss_host_units": usage.ru_maxrss, "results_sha256": digest,
          "counts": result["counts"], "finished_unix_seconds": time.time()})
    print(json.dumps(encode({"status": "completed", "counts": result["counts"],
          "iid_ever_through_128": result["iid_ever_violation_through_t128"],
          "correlated_ever_through_128": F(1, 2), "results_sha256": digest,
          "study_wall_seconds": elapsed}), sort_keys=True))


if __name__ == "__main__":
    main()
