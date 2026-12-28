"""Dependent once-only exposed177 evaluation of A's sole retained stored point."""
from fractions import Fraction as F
from types import SimpleNamespace
import hashlib
import io
import json
import time
import zipfile
from artifact_binding import ParentBundle, SidecarBinding, Pin, load_sidecar, one_gzip
import semantic_policy
import semantic_taps
from exact_words import Counts
import frozen_value_core
import quality177

PROGRAM = "9504b90af0e78a8972dc3d5948e1ade93d733e38467fa2e1d40e3f9248559e29"
PARENT = "90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff"

def need(ok, message):
    if not ok: raise ValueError(message)

def pin(raw): return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def run(spec, input_reader, parent_sources, evidence, budget, count):
    cpu0, wall0 = time.process_time(), time.monotonic()
    raw = b"".join(input_reader(x) for x in spec["input_parts"])
    need(pin(raw) == spec["compact_input"] and len(raw) <= 8 << 20, "fixed B admitted input")
    package = zipfile.ZipFile(io.BytesIO(raw))
    infos = package.infolist()
    need(len(infos) <= 512 and len(set(package.namelist())) == len(infos)
         and sum(i.file_size for i in infos) <= 24 << 20, "finite B input members")
    manifest_raw = package.read("B_INPUT_MANIFEST.json")
    need(pin(manifest_raw) == spec["member_manifest"], "frozen dependent B manifest")
    manifest = json.loads(manifest_raw)
    need(set(package.namelist()) == set(manifest["members"]) | {"B_INPUT_MANIFEST.json"}, "complete B input set")
    for i, (name, identity) in enumerate(manifest["members"].items()):
        budget("B_input_byte_binding", i)
        need(pin(package.read(name)) == identity, "frozen A original/B world member "+name)
    actual = json.loads(package.read("ACTUAL_A_RESULT.json"))
    science = json.loads(package.read("ACTUAL_A_SCIENTIFIC_RESULT.json"))
    intent = json.loads(package.read("ACTUAL_A_INTENT.json"))
    index_raw = package.read("ACTUAL_A_INDEX.json")
    need(actual["completed"] is True and actual["key"] == spec["A_key"] and actual["phase"] == "A"
         and actual["index"] == pin(index_raw) and actual["runtime_after_verified"]
         and actual["process"] == intent["process"] and intent["phase"] == "A"
         and intent["official_resource_receipt"]["code_sha256"] == spec["A_cloud_source"]["sha256"]
         and science["candidate_created"] and science["candidate_count"] == 1,
         "completed collected original A process/source, one stored point")
    seed = json.loads(one_gzip(package.read("QUALITY_BINDING_SEED.json.gz"), 2 << 20))
    candidate_raw = package.read("SOLE_SIDECAR.safetensors")
    candidate_pin = {"name": "SOLE_SIDECAR.safetensors", **pin(candidate_raw), "complete": True}
    transfer = json.loads(package.read("CANDIDATE_TO_B_BINDING.json"))
    need(seed["schema"] == "fkeep-sole-candidate-quality-seed-v85"
         and seed["candidate"] == transfer["candidate"] == candidate_pin
         and transfer["quality_seed"] == {"name": "QUALITY_BINDING_SEED.json.gz",
              **pin(package.read("QUALITY_BINDING_SEED.json.gz")), "complete": True}
         and science["B_seed"] == transfer["quality_seed"] and transfer["candidate_points"] == 1,
         "raw candidate and all exact A handoff bytes")
    saved = science["scientific_result"]
    need(saved["actual_storage_passed"] and saved["same_16_bound_passed"]
         and seed["actual_storage_passed"] and seed["same_16_bound_passed"]
         and seed["exact_saved_system_passed"] is saved["exact_saved_system_passed"],
         "A valid storage/domain point and preserved constraint verdict")
    role = "fixed_candidate_exposed_set_evaluation" if saved["exact_saved_system_passed"] else "diagnostic_only"
    need(seed["quality_role"] == transfer["quality_role"] == spec["quality_role"] == role,
         "predeclared diagnostic role cannot be upgraded")
    model = package.read("SHARED_R3_MODEL.json.gz")
    bundle = ParentBundle(model, tuple(sorted(parent_sources.items())))
    binding = SidecarBinding(PARENT, bundle.source_sha256, PROGRAM)
    need(seed["sidecar_binding"] == binding.metadata() and seed["R3_model_sha256"] == PARENT,
         "same complete original R3, original source and exact reference program")
    actual_program = semantic_policy.verify_loaded_program(PROGRAM)
    sidecar = load_sidecar(candidate_raw, Pin(len(candidate_raw), hashlib.sha256(candidate_raw).hexdigest()), binding)
    editable = (0, 1, 2, 3, 4, 5, 6, 9)
    coefficient = sidecar.coefficients()
    square = sum((coefficient[j]*coefficient[j] for j in editable), F(0))
    original = json.loads(package.read("V84_RESULT.json"))["three_verdicts"]
    distance = F(original["R3_P196_squared_distance_exact"])
    need(original["all_147_Q_in_original_directed_box"] and original["exact_F32_representable_Q_count"] == 0
         and all(abs(coefficient[j]) <= 1 for j in editable) and distance+square <= 16
         and str(square) == saved["sidecar_squared_norm_exact"]
         and str(distance) == saved["original_head_squared_distance_exact"],
         "actual stored eight-slot norm and unchanged R3 domain; no quantization")
    count["B_stored_norm_products"] = 8
    cases = json.loads(package.read("CASES_FROZEN.json"))["cases"]
    need(cases == seed["cases"] and len(cases) == 177 and sum(c["states"] for c in cases) == 76984,
         "same full exposed177 axis, no Fresh6")
    rows, dots = [], []
    for ordinal, item in enumerate(seed["row_pages"]):
        budget("B_saved_row_seed", ordinal)
        chunk = package.read(item["raw"]["name"])
        need({"name": item["raw"]["name"], **pin(chunk), "complete": True} == item["raw"]
             and item["first"] == len(rows) and 0 < item["last"]-item["first"] <= 256,
             "all and only A validated source/dot pages")
        values = json.loads(one_gzip(chunk, 2 << 20))
        need(len(values) == item["last"]-item["first"], "complete exact handoff page")
        for value in values:
            need(value["index"] == len(rows) and type(value["strict"]) is bool
                 and value["family"] in ("old_original", "new_root"), "same original comparison row")
            members = tuple(tuple(x) for x in value["members"])
            need(members and all(0 <= o < 177 and 0 <= s < cases[o]["states"] for o, s in members),
                 "bound source world and state indices")
            rows.append(SimpleNamespace(index=value["index"], family=value["family"],
                identity=tuple(value["identity"]), target=value["target"], opponent=value["opponent"],
                members=members, strict=value["strict"]))
            dot = F(value["fixed_Q_dot_exact"])
            need(max(abs(dot.numerator).bit_length(), dot.denominator.bit_length()) <= 4096, "bounded retained exact Aq")
            dots.append(dot)
    need(len(rows) == 18251 and sum(len(r.members) for r in rows) == 24122, "complete saved comparison handoff")
    worlds = package.read("WORLDS177.zip")
    bound = {"bound": SimpleNamespace(cases=tuple(cases)), "rows": tuple(rows), "world_archive": worlds,
             "public_word_tables": {int(k): v for k, v in seed["public_word_tables"].items()}}
    candidate = {"candidate": tuple(sidecar.words), "actual_storage_passed": True,
                 "same_16_bound_passed": True, "fixed_Q_row_dots": tuple(dots)}
    reference = {"Counts": Counts, "prepare_public": semantic_taps.prepare_public,
                 "apply_residual": semantic_policy.apply_residual}
    evidence.json("B_ACTUAL_INPUT_BINDING.json", {"actual_A": pin(package.read("ACTUAL_A_RESULT.json")),
        "candidate": candidate_pin, "actual_program": actual_program, "quality_role": role,
        "whole_R3_parent": PARENT, "same_16_research_norm_squared_exact": str(distance+square),
        "new_LP_or_rounding_or_candidate_points": 0, "Fresh6_read": False})
    quality = quality177.run(bound, candidate, lambda: semantic_policy.build_parent_reference(bundle),
        sidecar, reference, frozen_value_core, evidence.raw, evidence.json, evidence.record, budget, count)
    final = {"schema": "fkeep-B-single-candidate-quality-result-v85", "completed": True,
        "quality_role": role, "A_exact_saved_system_passed": saved["exact_saved_system_passed"],
        "quality": quality, "counts": count, "native_owner_or_production_approved": False,
        "full_mathematical_margin_equivalence_claimed": False,
        "cost": {"cpu_seconds": time.process_time()-cpu0, "wall_seconds": time.monotonic()-wall0}}
    evidence.json("B_SCIENTIFIC_RESULT.json", final)
    return final
