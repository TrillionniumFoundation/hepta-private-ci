"""Exact two-bias byte selection from one retained STEP600 and one saved mixed slot."""
from hashlib import sha256
import struct
from checkpoint_snapshot import (SIZE, EXPONENT, archive, npy, json_value, read_pin,
                                 wire, need, clock, check_model as check_original_model)

SELECTIONS = (
    ("parameter::theta.image_refiner__2__bias", 75672, 512),
    ("parameter::theta.image_refiner__0__bias", 52376, 256),
)
WORDS, WIDTH = 96, 768


def check_model(raw, table):
    check_original_model(raw, table)
    offset, seen = 0, []
    for name in sorted(table):
        count = 1
        for n in table[name]["shape"]:
            count *= n
        if name in {s[0] for s in SELECTIONS}:
            seen.append((name, offset, 8 * count))
        offset += 8 * count
    need(sorted(seen) == sorted(SELECTIONS), "mixed96_actual_selection_layout")


def selected(raw):
    need(type(raw) is bytes and len(raw) == SIZE, "mixed96_full_model_extent")
    return b"".join(raw[offset:offset + width] for _, offset, width in SELECTIONS)


def scatter(raw, selection):
    need(type(raw) is bytes and len(raw) == SIZE and type(selection) is bytes
         and len(selection) == WIDTH, "mixed96_scatter_extent")
    result, cursor = bytearray(raw), 0
    for _, offset, width in SELECTIONS:
        result[offset:offset + width] = selection[cursor:cursor + width]
        cursor += width
    return bytes(result)


def hex_bytes(values, count):
    need(type(values) is list and len(values) == count
         and all(type(v) is str and len(v) <= 32 for v in values), "mixed96_hex_extent")
    decoded = [float.fromhex(v) for v in values]
    need([v.hex() for v in decoded] == values, "mixed96_canonical_hex")
    raw = struct.pack("<" + str(count) + "d", *decoded)
    need(all((v & EXPONENT) != EXPONENT for (v,) in struct.iter_unpack("<Q", raw)),
         "mixed96_finite_words")
    return raw


def baseline(blobs, base, deadline):
    original = base["original_identity"]
    for name in ("checkpoint", "generator", "actor"):
        archive(blobs[name], base["npz_inventory"][name], deadline)
    meta = json_value(npy(blobs["checkpoint"], "metadata.npy", deadline,
                          shape=(1892,), descriptor="|u1"))
    need(meta["schema"] == "hepta.ndu.selected-checkpoint.v1"
         and meta["seed"] == 7103 and meta["step"] == 600, "mixed96_retained_STEP600")
    params = [name for name in original if name.startswith("parameter::")]
    expected = {"parameter::model." + name.removeprefix("parameter::") + ".npy" for name in params}
    observed = {i["name"] for i in base["npz_inventory"]["checkpoint"]
                if i["name"].startswith("parameter::model.")}
    need(len(params) == 18 and expected == observed, "mixed96_complete_parameters")
    payloads = {}
    for name in params:
        param = name.removeprefix("parameter::")
        saved = npy(blobs["checkpoint"], "parameter::model." + param + ".npy",
                    deadline, shape=original[name]["shape"])
        if param.startswith("theta."):
            other = npy(blobs["generator"], param[6:].replace("__", ".") + ".npy",
                        deadline, shape=original[name]["shape"])
        else:
            need(param in ("alpha", "beta"), "mixed96_fixed_actor_role")
            other = npy(blobs["actor"], {"alpha": "standard_weight.npy", "beta": "standard_bias.npy"}[param],
                        deadline, shape=original[name]["shape"])
        need(saved == other, "mixed96_checkpoint_export_equal")
        payloads[name] = saved
    for name in ("mean", "scale"):
        payloads["buffer::" + name] = npy(blobs["actor"], name + ".npy", deadline, shape=(96,))
    costs = [c for c, n in zip((6080, 9568, 14496, 11296, 14496), (10, 100, 100, 10, 100))
             for _ in range(n)]
    payloads["buffer::costs"] = struct.pack("<320d", *costs)
    need(set(payloads) == set(original) and meta["buffers"] == {
        k.removeprefix("buffer::"): original[k] for k in original if k.startswith("buffer::")},
        "mixed96_complete_buffers")
    raw = b"".join(payloads[name] for name in sorted(payloads))
    check_model(raw, original)
    return raw


def load_pair(spec, deadline, log):
    need(spec["schema"] == "ndu.hia.mixed96-model-inputs.v1"
         and spec["seed"] == 7103 and spec["slot"] == 0
         and spec["selections"] == [list(s) for s in SELECTIONS], "mixed96_predeclared_selection")
    blobs = {name: read_pin(pin, deadline, log) for name, pin in spec["files"].items()}
    base = json_value(blobs["base_spec"])
    need(base["seed"] == 7103 and base["original_identity"] == spec["original_identity"],
         "mixed96_same_baseline_roles")
    for name in ("checkpoint", "generator", "actor", "model_source", "loader_source"):
        need(base["files"][name] == spec["files"][name], "mixed96_same_baseline_inputs")
    mapping, old_run = json_value(blobs["r3_mapping"]), json_value(blobs["r3_result"])
    need(mapping["original_identity"] == spec["original_identity"]
         and mapping["full_parent_sha256"] == spec["full_parent_sha256"]
         and old_run["passed"] is True and old_run["child"]["summary"]["native_calls"] == 128
         and old_run["after_inputs"]["source_and_runtime_unchanged"] is True,
         "mixed96_prior_actual_baseline_scope")
    manifest = json_value(blobs["mixed_manifest"])
    need(manifest["schema"] == "hepta.e96.mixed96.saved-output-manifest.v1",
         "mixed96_saved_manifest_schema")
    names = {"candidate": "7103/CANDIDATE_0.json", "verification": "7103/VERIFICATION_0.json",
             "original_words": "7103/ORIGINAL_WORDS.json", "mixed_result": "RESULT.json"}
    for key, name in names.items():
        need(manifest["files"][name] == {k: spec["files"][key][k] for k in ("bytes", "sha256")},
             "mixed96_saved_manifest_binding")
    proposal = json_value(blobs["candidate"])
    verify, originals = json_value(blobs["verification"]), json_value(blobs["original_words"])
    need(proposal["schema"] == "hepta.e96.strict-plus-sparse.slot.v1"
         and verify["schema"] == "hepta.e96.mixed96.slot-verification.v1"
         and proposal["seed"] == verify["seed"] == originals["seed"] == 7103
         and proposal["k"] == verify["k"] == 0
         and proposal["qualified"] is verify["qualified"] is True
         and proposal["endpoint_evaluated"] is verify["endpoint_evaluated"] is False,
         "mixed96_saved_word_qualification_only")
    need(verify["candidate_file"] == names["candidate"]
         and verify["candidate_pin"] == manifest["files"][names["candidate"]]
         and all(verify[k]["complete"] is True and verify[k]["qualified"] is True
                 for k in ("form_observation", "verification_observation")),
         "mixed96_completed_saved_form_and_verify")
    parent = baseline(blobs, base, deadline)
    need(sha256(parent).hexdigest() == spec["full_parent_sha256"],
         "mixed96_actual_complete_parent_identity")
    old = hex_bytes(proposal["old_original_bias_hex"], 64)
    new = hex_bytes(proposal["new_original_bias_hex"], 32)
    need(selected(parent) == old + new
         and old == hex_bytes(originals["old_bias_hex"], 64)
         and new == hex_bytes(originals["new_bias_hex"], 32)
         and originals["original_checkpoint_pin"] == {
             k: spec["files"]["checkpoint"][k] for k in ("bytes", "sha256")},
         "mixed96_saved_original_matches_checkpoint")
    proposed = (hex_bytes(proposal["old_proposed_bias_hex"], 64),
                hex_bytes(proposal["new_proposed_bias_hex"], 32))
    for i, key in enumerate(("old_candidate_bias_sha256", "new_candidate_bias_sha256")):
        need(sha256(proposed[i]).hexdigest() == proposal[key]
             == spec["candidate_identity"][SELECTIONS[i][0]]["sha256"], "mixed96_saved_candidate_words")
    original, candidate = spec["original_identity"], spec["candidate_identity"]
    keep = lambda table: {k: v for k, v in table.items() if k not in {s[0] for s in SELECTIONS}}
    need(keep(original) == keep(candidate) and len(keep(original)) == 19,
         "mixed96_other_19_roles_unchanged")
    ids = spec["identities"]
    for value, key in ((original, "original_identity_sha256"),
                       (candidate, "candidate_identity_sha256"),
                       (keep(original), "unchanged_roles_sha256")):
        need(sha256(wire(value)).hexdigest() == ids[key], "mixed96_role_table_identity")
    changed = scatter(parent, b"".join(proposed))
    check_model(changed, candidate)
    counts = [sum(a != b for (a,), (b,) in zip(struct.iter_unpack("<Q", before),
                                              struct.iter_unpack("<Q", after)))
              for before, after in zip((old, new), proposed)]
    need(counts[1] == proposal["new_changed_words"] == 4, "mixed96_four_new_changed_words")
    clock(deadline)
    return {"parent": parent, "candidate": changed, "original_identity": original,
            "candidate_identity": candidate, "model_inputs": spec["files"],
            "role_table_ids": ids, "full_parent_sha256": sha256(parent).hexdigest(),
            "full_candidate_sha256": sha256(changed).hexdigest(), "selections": spec["selections"],
            "word_slots": WORDS, "changed_words_by_selection": counts,
            "candidate_seed": 7103, "candidate_slot": 0, "endpoint_acceptance_claimed": False}
