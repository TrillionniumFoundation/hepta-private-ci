"""Synthetic fixtures for the frozen A4 V2 boundary qualification.

This module does not import a model, run A2, execute an optimizer, or open any
official dataset.  All records constructed below are explicitly artificial
schema-compatible fragments for testing the reviewed Python admission boundary.
They are not numerical evidence, authenticated runtime receipts, or a substitute
for the separately qualified real Reader/HIA path.
"""
from dataclasses import dataclass
import pathlib

from bindings import (Q, SEEDS, PROTOCOL, json_bytes, sha, numeric_sha,
                      pinned, decode, put, put_json, require)
from curator_inputs import CuratorInputs, CHANNELS, DATA_SOURCE, DESIGN
from training_binding import from_curator
from schedule_bridge import training_batches
import invocations


INTAKE_MANIFEST_SHA256 = "9f3fb4ee2fef15b5953cbada483f3f5fea56edd64349ef4b9e40a3bcddf39322"
INTAKE_FILES = {
    "bindings": "ce14baab3dcb30962123ee8001324ea17b4808ac9c7c66ce72f2a9beb62f5210",
    "curator_inputs": "b2cf129fdccba0ac903cbeb870a256bc692c9ac63926b02debbf34b656d6092e",
    "training_binding": "d037dfd18ef94fcbf55d1d12f1a93afc19985ba149adfc9a935798bf076270f3",
    "partial_projection": "9adf85c9b9042d528cf040c1dc44cccc942f48de950c798f166c5f26960914b2",
    "cost_projection": "d4741add4bcd34952ac3bd49a59f4d77dbf34152b2c9d221ffc30ebad128c3a4",
    "invocations": "d3363bca7408f581cbb34c934b01db8ed7d2d3026c8281e41354c07011c3b42b",
    "schedule_bridge": "c9aa47c943fe07bf200d4bc8af0e28d7f238202bf5ae2928f6f7a48faabd7c22",
    "ledger_schema": "a0b963d8def47bcc63c1f30f8797b0fec779787d262092d9e9c1b6552b72f5ed",
    "cost_ledger": "50a11e01b34483f9d042b75f184c4a72fd991d59e786dbc0aa99ddb17c962b9b",
}
CASE_PLAN = (
    ("positive_g1_t1", "admit", "T1 -> original permutation -> train -> known failed terminal"),
    ("positive_g2_g2", "admit", "G2 -> original permutation -> train -> known failed terminal"),
    ("positive_one_outstanding", "partial", "one confirmed plus one unresolved, then forbid replacement"),
    ("foreign_clock_kind", "clock", "only outer clock_kind differs"),
    ("foreign_boot", "clock", "only outer boot_id differs"),
    ("foreign_namespace", "clock", "only outer time_namespace differs"),
    ("foreign_clock_id", "clock", "only outer clock_id differs"),
    ("outer_before_terminal", "clock", "outer covers caller but ends before actual terminal"),
    ("foreign_admitted_invocation", "partial", "same-cap donor INVOCATION in recipient output"),
    ("foreign_terminal_result", "partial", "same-cap donor RESULT in recipient output"),
    ("foreign_second_receipt", "partial", "donor second complete-row pin after one valid recipient row"),
    ("missing_terminal", "partial", "recipient INVOCATION/BEGIN, no terminal; preserve whole reservation"),
    ("generation1_wrong_t2", "training", "T1 role points to actual synthetic T2 file"),
    ("generation2_wrong_t1", "training", "G2 role points to actual synthetic T1 file"),
    ("reordered_whole_role", "training", "swap two Window objects, original whole-file pin unchanged"),
    ("reordered_scheduled_batch", "training", "swap both batch windows and indices, original permutation unchanged"),
    ("wrong_generation_argument", "training", "valid G2 batch submitted as generation1"),
    ("naked_rows_schedule", "training", "bare list cannot replace TrainingRole"),
    ("train_without_binding", "training", "normal train input without original TrainingBatch"),
    ("nontrain_with_binding", "training", "training binding cannot relabel validation phase"),
)
SPEC = {
    "schema": "hepta.learn.har.a4-boundary-qualification-spec.v2",
    "case_count": 20,
    "intake_manifest_sha256": INTAKE_MANIFEST_SHA256,
    "execution": "not authorized merely by importing this module",
    "fixture_kind": "ARTIFICIAL_A2_AND_CURATOR_FRAGMENTS_NOT_REAL_RUNTIME_OUTPUT",
    "real_numerical_calls": {"A2": 0, "Reader": 0, "HIA_f0": 0, "optimizer": 0},
    "official_dataset_reads": 0,
    "E_feature_or_label_files_created_or_read": 0,
    "positive_terminal_scope": (
        "known failed artificial A2 terminals; no fabricated full raw verifier "
        "is passed as verified to cost_projection.phase"),
    "limitations": [
        "Tests caller-supplied original-record binding; does not authenticate the host.",
        "Artificial scores are not recomputed and are never evidence of utility.",
        "Synthetic schedule is a schema fixture, not a new random scientific schedule.",
        "Create-only process-failure records are not a crash-atomic filesystem snapshot.",
        "No claim that the separately developed A2 V8 scientific path is qualified.",
    ],
}


@dataclass(frozen=True)
class Fixture:
    root: pathlib.Path
    curator: CuratorInputs
    profile: dict
    schedule: dict
    head: dict
    head_identity: dict
    roles: dict
    batches: dict


def _id(index):
    return "train:" + str(index).zfill(5)


def _row(index, normalizer_sha, archive_sha):
    target = (index // 2) % 2
    return {
        "schema": "hepta.learn.har.input.v1", "id": _id(index), "subject": 1,
        "split": "train", "original_row_index_zero_based": index,
        "normalizer_sha256": normalizer_sha, "archive_sha256": archive_sha,
        "rows": 16, "width": 12,
        "x_q24": [[(index + r + c) % 17 - 8 for c in range(12)] for r in range(16)],
        "modality": "Multimodal", "attention": "Causal", "mask": [1] * 16,
        "time_micros": [r * 160000 for r in range(16)], "xy": [[0, 0] for _ in range(16)],
        "target": target, "original_label": 2 if target == 1 else 3,
    }


def make_fixture(root):
    root = pathlib.Path(root)
    root.mkdir()
    (root / "train").mkdir()
    (root / "encodings").mkdir()
    put_json(root / "ARTIFICIAL_FIXTURE.json", {
        "kind": SPEC["fixture_kind"], "official_data_reads": 0,
        "real_A2_Reader_HIA_optimizer_calls": 0,
        "scientific_source_pins_in_schema_are_fixture_contract_values_not_runtime_attestation": True,
    })
    archive_sha = sha(b"A4 boundary qualification: no official archive was opened\n")
    t1_indices, t2_indices = tuple(range(0, 512, 2)), tuple(range(512, 1024, 2))
    g2_indices = t1_indices[:128] + t2_indices[:128]
    normalizer = put_json(root / "NORMALIZER.json", {
        "schema": "hepta.learn.har.normalizer.v1", "archive_sha256": archive_sha,
        "fit_role": "T1", "fit_samples_per_channel": 256 * 128,
        "fit_record_ids": [_id(i) for i in t1_indices],
        "feature_order": list(CHANNELS), "features_per_channel": ["signed_mean", "mean_absolute"],
        "block_samples": 8, "rows": 16, "width": 12, "feature_divisor": 48,
        "Q": Q, "feature_abs_limit": 349525,
    })
    outputs = {}
    for role, indices in (("T1", t1_indices), ("T2", t2_indices), ("G2", g2_indices)):
        raw = b"".join(json_bytes(_row(i, normalizer["sha256"], archive_sha)) for i in indices)
        outputs["train/" + role + ".jsonl"] = put(root / "train" / (role + ".jsonl"), raw)
    curator_result = put_json(root / "CURATOR_RESULT.json", {
        "schema": "hepta.learn.har-curator.result.v1",
        "status": "DATA_PREPARED_NO_MODEL_EXECUTION",
        "source_manifest_sha256": DATA_SOURCE, "design_freeze_sha256": DESIGN,
        "model_calls": 0, "native_calls": 0, "training_runs": 0,
        "archive_sha256": archive_sha, "normalizer": normalizer,
        "outputs": outputs, "role_counts": {"T1": 256, "T2": 256, "G2": 256},
        "qualification_fixture_not_official_curator": True,
    })
    encodings = {"normalizer": normalizer}
    for name in ("encoder", "tokenizer", "quantization", "preprocessing", "adapter"):
        encodings[name] = put_json(root / "encodings" / (name + ".json"), {
            "kind": "ARTIFICIAL_ENCODING_IDENTITY", "name": name,
        })
    producer = put(root / "ARTIFICIAL_PRODUCER.txt", b"Artificial fixture; no parameter producer executed.\n")
    profile = put_json(root / "SHARED_PROFILE.json", {
        "schema": "hepta.research.har.shared-profile.v1", "source_kind": "har_science",
        "protocol_sha256": PROTOCOL, "seeds": list(SEEDS), "normalizer_fit_split": "T1",
        "shared_across_all_arms_and_seeds": True, "source_archive_sha256": archive_sha,
        "normalizer_fit_receipt": curator_result, "encodings": encodings,
        "parameter_producer_source": producer, "logical_cell_id": 42,
    })
    initial = {
        "query_q24": [Q // 2 if i % 2 == 0 else -Q // 2 for i in range(12)],
        "key_q24": [-Q // 2 if i % 2 == 0 else Q // 2 for i in range(12)],
        "theta_q24": [Q // 64 if i % 2 == 0 else -Q // 64 for i in range(24)] + [Q // 2],
    }
    schedule = put_json(root / "SCHEDULE.json", {
        "schema": "hepta.learn.har.schedule.v1", "seed": SEEDS[0],
        "numpy_version": "2.3.5", "bit_generator": "PCG64",
        "initialization_is_label_independent": True, "task_data_reads": 0, "model_forwards": 0,
        "initial": initial,
        "generations": [
            {"generation": g, "permutations": [
                [((i if g == 1 else 255 - i) + 16 * epoch) % 256 for i in range(256)]
                for epoch in range(4)]}
            for g in (1, 2)
        ],
    }, 65536)
    document = {
        "schema": "hepta.sequence-reader.head.v1", "cell_id": 42,
        "modality": "multimodal", "attention": "causal",
        **{name + "_digest": encodings[name]["sha256"] for name in encodings},
        "query_q24": initial["query_q24"], "key_q24": initial["key_q24"],
        "value_q24": initial["theta_q24"][:12], "local_q24": initial["theta_q24"][12:24],
        "bias_q24": initial["theta_q24"][24],
    }
    head = put_json(root / "ARTIFICIAL_HEAD.json", document, 65536)
    numeric = document["query_q24"] + document["key_q24"] + document["value_q24"] + document["local_q24"] + [document["bias_q24"]]
    identity = {
        "json_sha256": head["sha256"], "json_bytes": head["bytes"],
        "numeric_49_i64_le_sha256": numeric_sha(numeric),
        "qk24_sha256": numeric_sha(numeric[:24]), "logical_cell_id": 42,
        "sequence_head_digest": sha(b"ARTIFICIAL: not produced by a real SequenceCellHead decoder\n"),
        "source_encoding_digests": [
            encodings[name]["sha256"]
            for name in ("encoder", "tokenizer", "normalizer", "quantization", "preprocessing", "adapter")
        ],
    }
    curator = CuratorInputs(curator_result, profile)
    roles = {generation: from_curator(curator, generation) for generation in (1, 2)}
    grouped = {
        generation: training_batches(roles[generation], schedule, SEEDS[0], generation, 0, "hia_local")
        for generation in (1, 2)
    }
    return Fixture(root, curator, profile, schedule, head, identity, roles, grouped)


def invocation_kwargs(fixture, case_root, references, generation=1, batch_number=0, sample_offset=0):
    case_root = pathlib.Path(case_root)
    unit_root = case_root / "unit"
    unit_root.mkdir()
    batch = fixture.batches[generation][batch_number]
    # Only a proposed, non-created transport location. No socket or process starts.
    transport_root = pathlib.Path("/tmp/hb." + sha(str(case_root).encode())[:12])
    return {
        "arm": "hia_local", "seed": SEEDS[0], "generation": generation, "stage": "train",
        "ordinal": batch.step, "checkpoint_slot": "parent", "windows": list(batch.windows),
        "head": {"kind": "file", "artifact": fixture.head}, "expected_head_sha": fixture.head["sha256"],
        "profile_pin": fixture.profile, "binary_sha": sha(b"ARTIFICIAL: no A2 executable loaded\n"),
        "a2_source_manifest_sha": sha(b"ARTIFICIAL: no A2 source compilation invoked\n"),
        "original_cost_records": [], "references": references,
        "outer_begin_sample": {
            "monotonic_ns": 1_000_000 + sample_offset,
            "unix_ns": 1_700_000_000_000_000_000 + sample_offset,
            "boot_id": "00000000-0000-0000-0000-000000000042",
            "time_namespace": "time:[4026532999]",
        },
        "span_ns": 100_000, "unit_root": unit_root, "transport_root": transport_root,
        "training_batch": batch,
    }


def admit(fixture, case_root, references, generation=1, batch_number=0, sample_offset=0):
    kwargs = invocation_kwargs(fixture, case_root, references, generation, batch_number, sample_offset)
    return kwargs, invocations.assemble(**kwargs)


def _sample(monotonic_ns):
    return {
        "monotonic_ns": monotonic_ns, "unix_ms": 1_700_000_000_000,
        "process_cpu_ns": 0, "resident_bytes": 4096, "process_peak_rss_bytes": 4096,
    }


def synthetic_originals(fixture, input_pin, *, completed=2, pending=False,
                        variant="normal", donor=None, terminal=True):
    """Create artificial A2-shaped records, never the A2 executable or a verifier."""
    invocation = decode(pinned(input_pin, 1048576))
    root = pathlib.Path(invocation["output_directory"])
    root.mkdir()
    caller = invocation["clock"]["caller_monotonic_ns"]
    admitted = invocation if variant != "foreign_invocation" else donor["invocation"]
    put_json(root / "INVOCATION.json", admitted, 1048576)
    begun = {
        "schema": "hepta.research.har.a2-begin.v1", "status": "STARTED_NOT_TERMINAL",
        "clock": _sample(caller + 10), "maximum_reader_attempts": len(invocation["windows"]),
        "original_clock_contract": invocation["clock"], "authority": "DENY_ALL",
    }
    put_json(root / "BEGIN.json", begun, 65536)
    if not terminal:
        return {"invocation": invocation, "root": str(root), "result": None, "result_pin": None}
    require(0 <= completed <= len(invocation["windows"]) and (not pending or completed < len(invocation["windows"])),
            "bounded artificial complete/pending rows")
    put(root / "SELECTED_HEAD.bytes", pinned(fixture.head, 65536), 65536)
    put_json(root / "HEAD_IDENTITIES.json", fixture.head_identity, 65536)
    rows = []
    for index in range(completed + int(pending)):
        window = invocation["windows"][index]
        start = {
            "index": index, "binding": {"window_id": window["window_id"], "head": fixture.head_identity},
            "clock": _sample(caller + 20 + 4 * index),
            "status": "STARTED_READER_COUNT_NOT_YET_KNOWN",
        }
        put_json(root / f"CALL_{index:03}_BEGIN.json", start, 65536)
        if index < completed:
            row = {
                "status": "COMPLETE", "window_id": window["window_id"],
                "head": fixture.head_identity, "score_q24": Q // 2,
                "reader_calls": 1, "native_calls": 0, "attention_pairs": 136,
                "actual_terminal_clock": _sample(caller + 22 + 4 * index),
            }
            record = put_json(root / f"CALL_{index:03}_RESULT.json", row, 65536)
            rows.append({"index": index, "original_record": record})
    if variant == "foreign_second_receipt":
        require(completed >= 2 and donor is not None, "same-cap donor's second original receipt")
        rows[1] = donor["result"]["completed_rows"][1]
    cap, started = len(invocation["windows"]), completed + int(pending)
    result = {
        "schema": "hepta.research.har.a2-result.v1",
        "status": "FAILED", "reader_attempt_cap": cap,
        "durable_stage_or_reader_begins": started,
        "reader_confirmed_from_complete_receipts": completed,
        "reader_unknown_upper_bound": int(pending),
        "reader_exact_count": None if pending else completed,
        "unattempted": cap - started, "outstanding_index": completed if pending else None,
        "successful_original_head_decodes": 1, "original_head_load_or_bind_attempts": 1,
        "payload_bytes_in_complete_reads": fixture.head["bytes"],
        "partial_failed_read_bytes_known": False, "partial_failed_read_bytes": None,
        "timing": {
            "start": begun["clock"], "end": _sample(caller + 1000),
            "invocation_wall_ns": 990, "elapsed_since_caller_ns": 1000,
            "process_cpu_ns": 0, "scope": "ARTIFICIAL; NOT MEASURED RUNTIME COST",
        },
        "bytes_in_unit_before_final_record": 0, "output_accounting_error": None,
        "detail": "ARTIFICIAL known failed terminal for boundary qualification only",
        "completed_rows": rows, "native_calls": 0,
        "default_product_deployment": False, "new_retry_or_replacement_invocations": 0,
    }
    if variant == "foreign_result":
        require(donor is not None, "explicit same-cap donor terminal")
        result = donor["result"]
    result_pin = put_json(root / "RESULT.json", result, 1048576)
    return {"invocation": invocation, "root": str(root), "result": result, "result_pin": result_pin}


def outer_observation(case_root, input_pin, *, mutation=None, status="FAILED"):
    from partial_projection import clock_id
    invocation = decode(pinned(input_pin, 1048576))
    caller = invocation["clock"]["caller_monotonic_ns"]
    process = put_json(pathlib.Path(case_root) / "ARTIFICIAL_PROCESS_OBSERVATION.json", {
        "schema": "qualification.synthetic-process-observation.v1",
        "is_actual_runtime_receipt": False, "actual_A2_calls": 0,
        "actual_Reader_calls": 0, "actual_HIA_f0_calls": 0,
    })
    value = {
        "schema": "hepta.learn.har.a4-outer-observation.v2",
        "input_sha256": input_pin["sha256"], "invocation_id": invocation["invocation_id"],
        "unit": invocation["unit_id"], "clock_id": clock_id(invocation["clock"]),
        "clock_kind": "CLOCK_MONOTONIC", "boot_id": invocation["clock"]["boot_id"],
        "time_namespace": invocation["clock"]["time_namespace"],
        "started_ns": caller - 5,
        "finished_ns": None if status == "UNKNOWN" else caller + 1010,
        "observed_through_ns": caller + 1010, "status": status,
        "cpu_ns": None, "cpu_coverage": "UNKNOWN", "rss_bytes": None, "rss_basis": "UNKNOWN",
        "cgroup_memory_peak_bytes": None, "bytes_written": None,
        "retained_unit_output_bytes": None, "original_runtime_receipts": [process],
    }
    if mutation is not None:
        value.update(mutation)
    return put_json(pathlib.Path(case_root) / "OUTER.json", value, 1048576)
