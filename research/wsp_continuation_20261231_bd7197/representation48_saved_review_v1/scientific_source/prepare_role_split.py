"""DRAFT saved-data custody split; never a freshness or unread-label claim.

The original INPUTS.json files mix observations and latent labels. Parsing this
function reads all 4096 already exposed labels. Only 64 terminal labels are
emitted to the evaluation role, and none are supplied to prediction_panel.
No generator is invoked, no new seed is selected, no actor is loaded.
"""
import hashlib
import json

SEED_BASE, FAMILY_OFFSET = 202701030900000, 10000
FAMILIES = (("markov_iid", 8), ("markov_high_hazard", 4))
KEYS = {"family", "family_index", "pair", "seed", "mirror",
        "hazard_denominator", "latent_truth", "observations"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate input key")
        result[k] = v
    return result


def split_original_inputs(raw_families, expected_sha256s):
    need(type(raw_families) is tuple and len(raw_families) == 2
         and type(expected_sha256s) is tuple and len(expected_sha256s) == 2, "two fixed input files")
    observations, targets, metadata = [], [], []
    for family_index, ((family, h_den), raw, digest) in enumerate(
            zip(FAMILIES, raw_families, expected_sha256s)):
        need(type(raw) is bytes and len(raw) <= 65536
             and hashlib.sha256(raw).hexdigest() == digest, "original input bytes")
        rows = json.loads(raw, object_pairs_hook=unique)
        need(type(rows) is list and len(rows) == 32, "original family rows")
        for local, row in enumerate(rows):
            pair, position = divmod(local, 2)
            mirror = (1, -1)[position]
            need(type(row) is dict and set(row) == KEYS, "complete mixed input schema")
            need(type(row["family"]) is str and row["family"] == family, "family identity")
            for key, value in (("family_index", family_index), ("pair", pair),
                               ("seed", SEED_BASE+family_index*FAMILY_OFFSET+pair),
                               ("mirror", mirror), ("hazard_denominator", h_den)):
                need(type(row[key]) is int and row[key] == value, "fixed row identity: "+key)
            for key in ("observations", "latent_truth"):
                need(type(row[key]) is list and len(row[key]) == 64
                     and all(type(x) is int and x in (-1, 1) for x in row[key]), "fixed event sequence")
            if position:
                previous = rows[local-1]
                need(all(x == -y for x, y in zip(row["observations"], previous["observations"]))
                     and all(x == -y for x, y in zip(row["latent_truth"], previous["latent_truth"])),
                     "dependent mirror identity")
            observations.append(tuple(row["observations"]))
            targets.append(row["latent_truth"][-1])
            metadata.append(dict(flow=family_index*32+local, family=family,
                                 family_index=family_index, pair=pair,
                                 original_seed=row["seed"], mirror=mirror))
    return dict(observations=tuple(observations), terminal_targets=tuple(targets),
                evaluation_metadata=tuple(metadata),
                counters=dict(mixed_json_objects_decoded=64, original_observation_values_read=4096,
                    original_latent_values_read=4096, emitted_terminal_labels=64,
                    new_labels=0, new_samples=0, rng_calls=0),
                prior_exposure="ALREADY_OBSERVED_DIAGNOSTIC_PANEL",
                actor_receives_only="observations; no targets or metadata")
