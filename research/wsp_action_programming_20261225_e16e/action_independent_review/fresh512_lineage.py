"""Read-only source, family and sampling-evidence checks. Never imports Actor."""
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct
import zipfile

from fresh512_exact import require


def pin(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def check_pin(content, expected):
    actual = pin(content)
    require(actual["sha256"] == expected["sha256"], "CONTENT_HASH_MISMATCH")
    require("bytes" not in expected or actual["bytes"] == expected["bytes"], "CONTENT_LENGTH_MISMATCH")
    return actual


def relative(root, name):
    value = PurePosixPath(name)
    require(not value.is_absolute() and ".." not in value.parts, "UNSAFE_MANIFEST_MEMBER")
    path = root.joinpath(*value.parts)
    require(path.resolve().is_relative_to(root.resolve()), "MANIFEST_MEMBER_ESCAPES_ROOT")
    return path


class Inputs:
    def __init__(self):
        self.digest = hashlib.sha256()
        self.read_count = self.bytes_read = 0
        self.manifests = {}

    def read(self, path, expected=None, role="input", manifest=False):
        require(path.stat().st_size <= 4 << 20, "INPUT_FILE_SIZE_LIMIT")
        content = path.read_bytes()
        identity = check_pin(content, expected) if expected is not None else pin(content)
        self.digest.update(json.dumps([role, identity], sort_keys=True, separators=(",", ":")).encode() + b"\n")
        self.read_count += 1
        self.bytes_read += len(content)
        if manifest:
            self.manifests[role] = identity
        return content

    def json(self, path, expected=None, role="manifest", manifest=True):
        content = self.read(path, expected, role, manifest)
        return json.loads(gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content)

    def entry(self, root, entry, role, as_json=True):
        path = relative(root, entry["file"])
        return self.json(path, entry, role, False) if as_json else self.read(path, entry, role)


def source_and_family(options, reader, plan, result):
    run = options.run
    intent = reader.json(run / "INTENT.json", plan["immutable_pre_outcome"]["INTENT.json"], "intent")
    protocol = reader.json(options.source_root / "fresh_evaluation" / "PROTOCOL.json", plan["fresh_protocol"], "fresh_protocol")
    require(intent["protocol"] == protocol and intent["protocol_identity"] == plan["fresh_protocol"], "PROTOCOL_BINDING_MISMATCH")
    require(intent["entropy_acquired"] is False and protocol["frozen_before_new_entropy"] is True, "INTENT_ORDER_DECLARATION_MISMATCH")
    require(intent["source_identities"] == plan["source_identities"], "SOURCE_SNAPSHOT_MISMATCH")
    for filename, expected in plan["source_identities"].items():
        reader.read(relative(options.source_root, filename), expected, "fresh_or_ray_source")
    for filename, expected in plan["additional_ray_protocol_sources"].items():
        reader.read(relative(options.source_root, filename), expected, "additional_ray_protocol_source")
    descriptor_raw = reader.read(options.inputs, intent["input_descriptor"], "input_descriptor")
    require(intent["input_descriptor"] == plan["input_descriptor"], "INPUT_DESCRIPTOR_SNAPSHOT_MISMATCH")
    descriptor = json.loads(descriptor_raw)
    roles = {"reference", "fit", "direct_search", "adam_search", "history", "model", "materials", "qualification_helper", "qualification_archive"}
    require(roles <= set(descriptor), "INPUT_DESCRIPTOR_FIELDS_MISSING")
    locations = {name: (options.inputs.parent / descriptor[name]).resolve() for name in roles}
    for override in options.override:
        role, separator, location = override.partition("=")
        require(separator and role in roles, "UNKNOWN_RELOCATION_ROLE")
        locations[role] = Path(location).resolve()
    family_raw = reader.read(run / "FAMILY_BEFORE_ENTROPY.json", result["family"], "family", True)
    check_pin(family_raw, plan["immutable_pre_outcome"]["FAMILY_BEFORE_ENTROPY.json"])
    family = json.loads(family_raw)
    require(family["entropy_acquired"] is False and family["candidate_reselection_permitted"] is False, "FAMILY_FREEZE_DECLARATION_MISMATCH")
    require(family["base_model"] == protocol["base_model"] and family["history"] == protocol["historical_signatures"], "FAMILY_BASE_HISTORY_MISMATCH")
    require(set(family["parameters"]) == set(plan["parameters"]) and len(family["parameters"]) == 12, "PARAMETER_FAMILY_MISMATCH")
    archive_raw = reader.read(locations["fit"], plan["development"]["fit_archive"], "development_fit_archive")
    with zipfile.ZipFile(locations["fit"]) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), "DUPLICATE_FIT_ARCHIVE_MEMBER")
        fitted = json.loads(archive.read("RESULT.json"))
        require(fitted["completed"] is True, "DEVELOPMENT_FIT_NOT_COMPLETE")
        raw_parameters = {base: archive.read(base + ".f64le") for base in protocol["parameter_family"]["raw_endpoints"]}
    search_manifests = {}
    for role in ("direct_search", "adam_search"):
        require(family["sources"][role] == plan["development"][role], "FAMILY_SEARCH_ANCESTRY_MISMATCH")
        search_manifests[role] = reader.json(locations[role] / "FROZEN_PARAMETERS.private.json", plan["development"][role], role)
        require(search_manifests[role]["fit_archive"] == plan["development"]["fit_archive"], "SEARCH_FIT_ARCHIVE_MISMATCH")
    radius = Fraction(protocol["radius"])
    for label, expected in plan["parameters"].items():
        family_entry = family["parameters"][label]
        require(family_entry["file"] == "parameters/" + label + ".f64le", "PARAMETER_MEMBER_NAME_MISMATCH")
        installed = reader.entry(run, family_entry, "fresh_parameter", False)
        check_pin(installed, expected)
        if expected["development_role"] == "fit":
            development_bytes = raw_parameters[expected["development_label"]]
            require(fitted["arms"][expected["development_label"]]["sha256"] == expected["sha256"], "FIT_PARAMETER_SHA_MISMATCH")
        else:
            role, development_label = expected["development_role"], expected["development_label"]
            entry = search_manifests[role]["candidates"][development_label]["parameters"]
            development_bytes = reader.read(locations[role] / (development_label + ".f64le"), entry, "development_ray_parameter")
        check_pin(development_bytes, expected)
        require(installed == development_bytes and len(installed) == 1272, "DEVELOPMENT_PARAMETER_BYTES_DIFFER")
        numbers = struct.unpack("<159d", installed)
        require(all(math.isfinite(value) for value in numbers), "NONFINITE_PARAMETER")
        require(sum((Fraction(value) ** 2 for value in numbers), Fraction()) <= radius ** 2, "EXACT_PARAMETER_RADIUS_FAILURE")
    reader.read(locations["model"], protocol["base_model"], "small_base_model_bytes_only")
    materials = locations["materials"]
    reader.read(materials / "fresh_interfaces_4304.py", protocol["source_interface"], "fresh_source_interface")
    closure_root = materials / "source_closure"
    closure = reader.json(closure_root / "SOURCE_IDENTITY.json", protocol["original_source_identity"], "fresh_original_source_identity")
    for filename, expected in closure["files"].items():
        reader.read(relative(closure_root, filename), expected, "fresh_original_source_member")
    reader.read(locations["qualification_helper"], protocol["qualification_helper"], "qualification_helper_source")
    with zipfile.ZipFile(locations["qualification_archive"]) as archive:
        fixture_bytes = archive.read("qualification.json.gz")
    check_pin(fixture_bytes, protocol["qualification_fixture"])
    fixture = json.loads(gzip.decompress(fixture_bytes))
    qualification_raw = reader.read(run / "ORIGINAL_ACTOR_QUALIFICATION.json", result["original_Actor_qualification"], "recorded_actor_qualification", True)
    check_pin(qualification_raw, plan["immutable_pre_outcome"]["ORIGINAL_ACTOR_QUALIFICATION.json"])
    qualification = json.loads(qualification_raw)
    require(qualification["completed"] is True and qualification["array_pins"] == fixture["array_pins"], "QUALIFICATION_ARRAY_IDENTITY_MISMATCH")
    require(qualification["states"] == qualification["full_Actor_predict_calls"] == sum(case["states"] for case in fixture["cases"]) == 76984, "QUALIFICATION_STATE_COUNT_MISMATCH")
    require(qualification["new_worlds"] == qualification["confirmation_worlds"] == 0, "QUALIFICATION_NOT_PREEXISTING_ONLY")
    reference = locations["reference"]
    reference_descriptor = {}
    if reference.is_file():
        reference_descriptor = reader.json(reference, role="reference_relocation_descriptor")
        origin = reference.parent
        reference = origin / reference_descriptor["reference"]
        reference_descriptor = {key: origin / value for key, value in reference_descriptor.items() if key != "reference"}
    scientific = reader.json(reference / "PROTOCOL.json", plan["development"]["scientific_protocol"], "risk_scientific_protocol")
    reader.read(reference / "EVALUATION_PROTOCOL.json", plan["development"]["prior_evaluation_protocol"], "risk_prior_evaluation_protocol")
    for filename, expected in scientific["source_files"].items():
        reader.read(reference / filename, expected, "risk_scientific_source")
    for filename, expected in scientific["shared_files"].items():
        reader.read(reference.parent / filename, expected, "risk_shared_source")
    value_core = options.value_core or reference_descriptor.get("original_value_core", Path(scientific["original_value_core"]["file"]))
    reader.read(value_core, scientific["original_value_core"], "risk_original_value_core")
    require(Fraction(scientific["risk"]["eta"]) == Fraction(protocol["risk_threshold"]), "ETA_ANCESTRY_MISMATCH")
    require(Fraction(scientific["fit"]["radius"]) == radius, "RADIUS_ANCESTRY_MISMATCH")
    for field, value in (("alpha", Fraction(19, 20)), ("gamma", Fraction(1, 4)), ("cost_per_decision", Fraction(1, 100)), ("lambda_hinge", Fraction(5))):
        require(Fraction(scientific["risk"][field]) == value, "RISK_COEFFICIENT_MISMATCH")
    ancestry = {"fresh_original_source_identity": protocol["original_source_identity"], "fresh_source_interface": protocol["source_interface"],
                "fresh_source_archive_declared_not_rehashed": closure.get("archive_sha256"),
                "fresh_vendor_value_core": closure["files"].get("selected/event/inputs/vendor/fixed_value_core.py"),
                "risk_original_value_core": {key: scientific["original_value_core"][key] for key in ("bytes", "sha256")},
                "scientific_protocol": plan["development"]["scientific_protocol"], "development_fit_archive": pin(archive_raw),
                "same_parameter_bytes_verified": True, "different_source_roles_not_collapsed": True,
                "qualification_is_saved_finite_177_evidence_not_reexecuted": True}
    return protocol, family, locations, ancestry


def sampling_evidence(options, reader, plan, protocol, locations, result):
    run = options.run
    history = reader.read(run / "HISTORY_FROZEN.sha256.bin", protocol["historical_signatures"], "frozen_history")
    require(reader.read(locations["history"], protocol["historical_signatures"], "input_history") == history, "HISTORY_BYTES_DIFFER")
    historical = frozenset(history[offset:offset + 32] for offset in range(0, len(history), 32))
    require(len(history) == 6480 * 32 and len(historical) == 6480, "HISTORY_EXTENT_MISMATCH")
    entropy_intent = reader.json(run / "ENTROPY_INTENT.json", plan["immutable_pre_outcome"]["ENTROPY_INTENT.json"], "entropy_intent")
    require(entropy_intent == {"bytes": 131072, "exactly_one_call": True, "new_worlds": 0, "redraw_forbidden": True}, "ENTROPY_INTENT_MISMATCH")
    entropy = reader.json(run / "ENTROPY_RECEIPT.json", plan["immutable_pre_outcome"]["ENTROPY_RECEIPT.json"], "entropy_receipt")
    require(entropy["entropy_calls"] == result["counts"]["entropy_calls"] == 1, "ENTROPY_CALL_COUNT_MISMATCH")
    require(entropy["tape"]["file"] == "ENTROPY_TAPE.private.bin" and entropy["tape"]["bytes"] == 131072, "ENTROPY_TAPE_EXTENT_MISMATCH")
    reader.entry(run, entropy["tape"], "saved_entropy_bytes_no_RNG_replay", False)
    rows = reader.json(run / "ALL_PUBLICS_BEFORE_GRAPHS.json", plan["immutable_pre_outcome"]["ALL_PUBLICS_BEFORE_GRAPHS.json"], "public_world_freeze")
    require(len(rows) == protocol["worlds"] == 512 and protocol["per_domain"] == 256, "PUBLIC_WORLD_COUNT_MISMATCH")
    require(protocol["domains"] == ["iid", "ood"], "DOMAIN_SET_MISMATCH")
    accepted_rows = []
    proposal_count = rejection_count = 0
    expected_proposal_names = set()
    domain_counts = {}
    for domain in protocol["domains"]:
        domain_rows = [row for row in rows if row["split"] == domain]
        require(len(domain_rows) == 256, "DOMAIN_WORLD_COUNT_MISMATCH")
        last_slot = domain_rows[-1]["slot"]
        require(type(last_slot) is int and 0 <= last_slot < 4096, "PROPOSAL_SLOT_BOUND")
        domain_accepted = []
        for slot in range(last_slot + 1):
            filename = domain + "_%04d.json" % slot
            expected_proposal_names.add(filename)
            proposal = reader.json(run / "proposals" / filename, role="recorded_proposal", manifest=False)
            require(proposal["split"] == domain and proposal["slot"] == slot, "PROPOSAL_SEQUENCE_MISMATCH")
            public = proposal["public"]
            signature = json.dumps({key: value for key, value in public.items() if key not in ("id", "packets", "packet_sha256")}, sort_keys=True, separators=(",", ":"))
            require(signature == proposal["signature"], "PUBLIC_SIGNATURE_MISMATCH")
            require(public["id"] == protocol["namespace"] + "/" + domain + "/" + str(slot), "PUBLIC_NAMESPACE_SLOT_MISMATCH")
            historical_match = hashlib.sha256(signature.encode()).digest() in historical
            require(type(proposal["historical_match"]) is bool and proposal["historical_match"] == historical_match, "HISTORICAL_REJECTION_MISMATCH")
            proposal_count += 1
            rejection_count += historical_match
            if not historical_match:
                require(len(domain_accepted) < 256, "ACCEPTED_PEER_DROPPED_OR_EXTRA_PROPOSAL")
                row = {"name": "fresh_%04d" % (len(accepted_rows) + len(domain_accepted)), "split": domain, "slot": slot, "signature": signature, "public": public}
                domain_accepted.append(row)
        require(domain_accepted == domain_rows and len(domain_accepted) == 256, "ACCEPTANCE_OR_PEER_RETENTION_MISMATCH")
        accepted_rows.extend(domain_accepted)
        domain_counts[domain] = {"accepted_worlds": 256, "proposals": last_slot + 1,
                                 "retained_peer_duplicates": 256 - len({row["signature"] for row in domain_accepted})}
    require(accepted_rows == rows, "PUBLIC_WORLD_ORDER_MISMATCH")
    require({path.name for path in (run / "proposals").iterdir()} == expected_proposal_names, "PROPOSAL_FILE_SET_MISMATCH")
    duplicates = 512 - len({row["signature"] for row in rows})
    counts = result["counts"]
    for key, expected in (("proposal_calls", proposal_count), ("historical_rejections", rejection_count), ("accepted_worlds", 512), ("retained_peer_duplicates", duplicates), ("rng_choice_calls", 6 * proposal_count)):
        require(counts.get(key, 0) == expected, "SAMPLING_RECORDED_COUNT_MISMATCH")
    support = reader.json(run / "GENERATOR_SUPPORT_BOUND.json", plan["immutable_pre_outcome"]["GENERATOR_SUPPORT_BOUND.json"], "generator_support_bound")
    require(set(support["domains"]) == {"iid", "ood"} and support["maximum_ticks"] == 6 and support["maximum_reads"] == 3, "GENERATOR_SUPPORT_STRUCTURE_MISMATCH")
    for entry in support["domains"].values():
        require(Fraction(entry["fee_bound_before_rounding"]) + Fraction(entry["rounding_allowance"]) < 2, "RECORDED_FEE_BOUND_FAILURE")
        require(entry["payoff_range"] == [-3, 1] and entry["calls_range"] == [1, 7], "RECORDED_RANGE_MISMATCH")
    return rows, {"worlds": 512, "history_size": 6480, "historical_rejections": rejection_count, "proposal_count": proposal_count,
                  "retained_peer_duplicates": duplicates, "domains": domain_counts, "all_accepted_history_excluded": True,
                  "peer_signatures_never_added_to_rejection_set_in_reviewer": True,
                  "entropy_tape": {key: entropy["tape"][key] for key in ("bytes", "sha256")},
                  "RNG_replay_performed": False, "entropy_randomness_or_call_chronology_proved_by_hashes": False}
