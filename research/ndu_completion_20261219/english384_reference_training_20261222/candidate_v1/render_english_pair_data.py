"""Render only the fixed English-pair proposal; no model, training or file I/O.
The returned owner-input and outcome tables are distinct. A runtime policy must
receive only the selected visible text/packet, never these full owner tables.
"""
import hashlib
import json

SPEC_BYTES = 8236
SPEC_SHA256 = "8f249f97b02ed9fc3121c9fc521ed399f9f6c57536764f9c1fd7abe211b486d0"
SPLITS = ("fit", "calibration", "test")
COUNTS = {"fit": 64, "calibration": 32, "test": 32}


def need(value, rule):
    if not value:
        raise ValueError(rule)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def render_data(raw_spec):
    """Return six JSONL byte strings and one manifest, without writing them."""
    need(type(raw_spec) is bytes and pin(raw_spec) == {
        "bytes": SPEC_BYTES, "sha256": SPEC_SHA256}, "exact frozen DATA_SPEC")
    spec = json.loads(raw_spec, object_pairs_hook=unique_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError("nonfinite JSON constant")))
    need(len(spec["families"]) == 16 and len(spec["world_rows"]) == 8,
         "fixed sixteen by eight catalogue")
    owner = {split: [] for split in SPLITS}
    labels = {split: [] for split in SPLITS}
    ids = set()
    for family_index, family in enumerate(spec["families"]):
        family_id, split, left, right, short_template, final_template = family
        expected_split = "fit" if family_index < 8 else (
            "calibration" if family_index < 12 else "test")
        need(split == expected_split, "unchanged family split")
        for case, world in enumerate(spec["world_rows"]):
            need(world["case"] == case, "fixed world order")
            need(all(type(x) is int and x in (0, 1)
                     for field in ("initial", "flip", "terminal")
                     for x in world[field]), "binary world labels")
            need(all(world["initial"][side] ^ world["flip"][side]
                     == world["terminal"][side] for side in range(2)),
                 "independent final-state rule")
            episode = family_id + "/" + str(case).zfill(2)
            need(episode not in ids, "unique owner ID")
            ids.add(episode)
            sides = []
            for side, entity in enumerate((left, right)):
                short = short_template.format(
                    entity=entity, state=("closed", "open")[world["initial"][side]])
                tail = final_template.format(
                    entity=entity, state=("closed", "open")[world["terminal"][side]])
                full = short + " " + tail
                need(all(0 < len(text) <= 4096 and
                         len(text.encode("utf-8")) <= 16384
                         for text in (short, full)), "existing input character/byte caps")
                sides.append({"side": side, "prefix": short,
                              "continuation": tail, "full": full})
            owner[split].append({
                "schema": "hepta.english-pair.owner-input.v1",
                "episode_id": episode, "split": split, "sides": sides,
                "root_atom_weight": {"numerator": 1, "denominator": COUNTS[split]},
                "case_id_is_not_a_runtime_feature": True})
            labels[split].append({
                "schema": "hepta.english-pair.outcome.v1",
                "episode_id": episode, "terminal": list(world["terminal"]),
                "initial": list(world["initial"]), "flip": list(world["flip"]),
                "source": "fixed DATA_SPEC initial XOR flip"})
    need(len(ids) == 128, "all128 original episodes")
    output = {}
    for split in SPLITS:
        need(len(owner[split]) == len(labels[split]) == COUNTS[split], "split count")
        output[split + ".owner_inputs.jsonl"] = b"".join(
            canonical(row) + b"\n" for row in owner[split])
        output[split + ".outcomes.jsonl"] = b"".join(
            canonical(row) + b"\n" for row in labels[split])
    need(sum(map(len, output.values())) <= 2 << 20, "six-table total byte cap")
    manifest = {
        "schema": "hepta.english-pair.rendered-proposal.v1",
        "source_spec": pin(raw_spec), "files": {name: pin(raw)
            for name, raw in sorted(output.items())}, "counts": COUNTS,
        "root_law": "uniform original episode rows within each fixed split",
        "filtration": "condition on public selected text/returned packet/history only",
        "owner_table_is_not_the_runtime_feature_set": True,
        "outcomes_must_be_opened_after_output_commit": True,
        "tokenizer_observed": False, "token_count_below128": None,
        "model_calls": 0, "training_calls": 0, "execution_authority": False}
    output["DATA_MANIFEST.json"] = canonical(manifest) + b"\n"
    need(len(output["DATA_MANIFEST.json"]) <= 16384, "manifest cap")
    return output
