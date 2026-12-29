"""Sixteen exact private feature files; no media decode or encoder invocation.

The separate saved-data audit closed all 295 archive members. This run rereads
only the sixteen frozen feature payloads and never claims to repeat that audit.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import struct

from .config import MODEL_ORDER, SOURCE_ORDER, PERMUTATION
from .io_bound import canonical, read_pinned, sha

ARCHIVE_SHA = "173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"
MANIFEST_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"


@dataclass(frozen=True)
class Context:
    index: int
    split: str
    participant: str
    video: str
    origin: str
    values: tuple
    public_roots: tuple


@dataclass(frozen=True)
class Bank:
    contexts: tuple
    admission: dict

    def requests(self, split):
        return tuple((context, mode) for context in self.contexts
                     if context.split == split for mode in range(4))

    def batches(self, split):
        rows = self.requests(split)
        if len(rows) != 32:
            raise ValueError("split_request_count")
        return tuple(rows[i:i + 8] for i in range(0, 32, 8))


def admit(feature_root, freeze, budget, progress):
    progress.update(complete=False, phase="identity", files=[], contexts=[],
                    feature_bytes=0, model_entries=0, decoder_entries=0)
    if freeze["archive"]["sha256"] != ARCHIVE_SHA or freeze["manifest"]["sha256"] != MANIFEST_SHA:
        raise ValueError("wrong_data_version")
    if (tuple(freeze["source_order"]) != SOURCE_ORDER or tuple(freeze["model_order"]) != MODEL_ORDER
            or tuple(freeze["source_to_model_indices"]) != PERMUTATION):
        raise ValueError("frozen_modality_order")
    members = {row["name"]: row for row in freeze["files"]}
    if len(members) != len(freeze["files"]) or len(members) != 295:
        raise ValueError("provenance_identity_domain")
    files = freeze["runtime_feature_files"]
    if len(files) != 16 or len(freeze["contexts"]) != 16:
        raise ValueError("feature_context_count")
    vectors = {(row["context"], row["modality"]): row for row in freeze["root_identities"]}
    if len(vectors) != 64:
        raise ValueError("public_root_identity_domain")
    roots, contexts, norm_errors = {}, [], []
    for index, (row, context) in enumerate(zip(files, freeze["contexts"])):
        budget.checkpoint()
        progress["phase"] = "feature:" + str(index)
        if row["context"] != index or context["index"] != index or row["path"] != f"context_{index:02d}.f32le":
            raise ValueError("ordered_feature_identity")
        archive_row = members[row["source_archive_member"]]
        if row["bytes"] != 12288 or row["sha256"] != archive_row["sha256"] or archive_row["bytes"] != 12288:
            raise ValueError("feature_archive_join")
        if context["embedding"]["sha256"] != row["sha256"]:
            raise ValueError("context_feature_join")
        embedding = read_pinned(Path(feature_root) / row["path"], row, budget)
        progress["feature_bytes"] += len(embedding)
        progress["files"].append({"path": row["path"], "bytes": len(embedding), "sha256": sha(embedding)})
        source_values, source_keys = [], []
        for slot, mode in enumerate(SOURCE_ORDER):
            segment = embedding[3072 * slot:3072 * (slot + 1)]
            expected = vectors[(index, mode)]
            if sha(segment) != expected["unit_bytes_sha256"]:
                raise ValueError("unit_feature_pin")
            values = struct.unpack("<768f", segment)
            if not all(math.isfinite(x) and abs(x) <= 1 for x in values):
                raise ValueError("finite_unit_feature_domain")
            error = abs(math.fsum(x * x for x in values) - 1.0)
            if error > 1e-5:
                raise ValueError("unit_norm_bound")
            norm_errors.append(error)
            key = sha(mode.encode() + b"\0" + segment)
            if key != expected["public_root_sha256"]:
                raise ValueError("public_root_pin")
            roots.setdefault(key, []).append({"context": index, "split": context["split"], "modality": mode})
            source_values.append(tuple(values))
            source_keys.append(key)
        contexts.append(Context(index, context["split"], context["participant_id"],
            context["video_id"], context["original_sha256"],
            tuple(source_values[j] for j in PERMUTATION), tuple(source_keys[j] for j in PERMUTATION)))
        progress["contexts"].append({"index": index, "split": context["split"], "public_roots": list(contexts[-1].public_roots)})
    for split in ("train", "eval"):
        selected = [x for x in contexts if x.split == split]
        if len(selected) != 8 or len({key for x in selected for key in x.public_roots}) != 32:
            raise ValueError("split_or_public_root_count")
    for field in ("participant", "video", "origin"):
        if {getattr(x, field) for x in contexts if x.split == "train"} & {getattr(x, field) for x in contexts if x.split == "eval"}:
            raise ValueError("cross_split_group_overlap:" + field)
    repeats = [{"sha256": key, "members": values} for key, values in roots.items() if len(values) > 1]
    if canonical(repeats) != canonical(freeze["expected_duplicate_roots"]) or len(roots) != 63:
        raise ValueError("public_root_duplicate_identity")
    progress.update(phase="complete", complete=True)
    return Bank(tuple(contexts), {"schema": "ndu.natural-fixed-c7fa.admission.v1",
        "complete": True, "archive_sha256": ARCHIVE_SHA, "manifest_sha256": MANIFEST_SHA,
        "runtime_files": progress["files"], "feature_bytes": progress["feature_bytes"],
        "archive_295_audit_reference": freeze["saved_data_audit"], "archive_audit_repeated": False,
        "requests": 64, "public_roots": 63, "duplicates": repeats,
        "permutation": list(PERMUTATION), "maximum_norm_squared_error": max(norm_errors),
        "normalization_applied": False, "historical_eval_is_fresh": False,
        "model_entries": 0, "decoder_entries": 0})
