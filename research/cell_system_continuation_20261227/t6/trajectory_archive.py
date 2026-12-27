"""One complete behavior stream per world, shared by its four observed prefixes."""
from fractions import Fraction
import hashlib
import random
import time

from observed_model import Counts, EPISODE_BYTES, MAGIC, environment, observed_models, sample_episode
from t6_contract import append, digest, file_identity, save, sync


def sample_all(output, protocol):
    cpu, wall = time.process_time(), time.perf_counter()
    worlds, models, blocks = [], [], []
    path = output / "TRAJECTORIES.bin"
    with path.open("xb") as raw, (output / "OBSERVATION_PREFIXES.jsonl").open("xb") as prefixes:
        raw.write(MAGIC)
        for seed in protocol["replicate_seeds"]:
            began_cpu, began_wall = time.process_time(), time.perf_counter()
            spec = environment(seed)
            worlds.append(spec)
            gamma = Fraction(spec["gamma_numerator"], spec["gamma_denominator"])
            rng_seed = seed + protocol["sampling_seed_offset"]
            rng, counts, state = random.Random(rng_seed), Counts(), hashlib.sha256()
            offset = raw.tell()
            for episode in range(1, protocol["observation_budgets"][-1] + 1):
                encoded_episode = sample_episode(spec, rng)
                raw.write(encoded_episode)
                state.update(encoded_episode)
                counts.observe(encoded_episode)
                if episode in protocol["observation_budgets"]:
                    sync(raw)
                    observed = counts.snapshot()
                    point, box = observed_models(observed, gamma, protocol["confidence"])
                    record = {"seed": seed, "budget": episode, "sampling_rng_seed": rng_seed,
                              "trajectory_offset": offset, "trajectory_bytes": episode * EPISODE_BYTES,
                              "trajectory_prefix_sha256": state.hexdigest(), "counts": observed,
                              "point_model": point, "confidence_box": box,
                              "counts_sha256": digest(observed), "point_model_sha256": digest(point),
                              "confidence_box_sha256": digest(box),
                              "gamma": [gamma.numerator, gamma.denominator],
                              "cumulative_sampling_cpu_seconds": time.process_time() - began_cpu,
                              "cumulative_sampling_wall_seconds": time.perf_counter() - began_wall}
                    append(prefixes, record, durable=True)
                    models.append(record)
            blocks.append({"seed": seed, "offset": offset, "bytes": raw.tell() - offset,
                           "sha256": state.hexdigest(), "episodes": counts.episodes,
                           "sampling_rng_seed": rng_seed,
                           "cpu_seconds": time.process_time() - began_cpu,
                           "wall_seconds": time.perf_counter() - began_wall})
        sync(raw)
    identity = file_identity(path)
    if identity["bytes"] != protocol["expected_trajectory_bytes"]:
        raise AssertionError("Complete trajectory byte count differs")
    if sum(block["episodes"] for block in blocks) != protocol["expected_episodes"]:
        raise AssertionError("Complete episode count differs")
    manifest = {"schema": "hepta.cell.T6.complete-trajectories.v1", "file": path.name,
                **identity, "magic_hex": MAGIC.hex(), "episode_bytes": EPISODE_BYTES,
                "encoding": "initial_state; H10 bytes(action bit0,next_state bit1,reward_positive bit2); terminal_positive",
                "behavior_propensity": protocol["behavior_propensity"],
                "episodes": protocol["expected_episodes"], "transitions": protocol["expected_transitions"],
                "continuous_stream_per_world": True, "prefixes_are_shared_not_resampled": True,
                "blocks": blocks, "total_cpu_seconds": time.process_time() - cpu,
                "total_wall_seconds": time.perf_counter() - wall}
    save(output / "ENVIRONMENT_SPECS.json", worlds)
    save(output / "OBSERVED_MODELS.json", models)
    save(output / "TRAJECTORY_MANIFEST.json", manifest)
    return worlds, models, manifest
