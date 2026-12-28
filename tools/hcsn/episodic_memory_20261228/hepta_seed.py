"""CPU-assigned, source-pinned Hepta role facts with an explicit numeric codec.

This is an exact typed-key vocabulary, not a semantic text encoder or authority.
The seven-family mapping below is this experiment's design, not a Rust enum.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from . import memory


SOURCE_COMMIT = "a09f6a410113eea200c5d4651d1c61d8dc7e0fea"
SOURCE_PATH = "codex-rs/hepta-types/src/cell_role.rs"
SOURCE_SHA256 = "2f9378c1211a14c4f52aee8944374d27f7231ef77e4f7de35500dcc5ba594ae6"
SOURCE_GIT_BLOB = "b199071fc551314263d1904c537c83bae3e5084b"
SOURCE_REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
SOURCE_ID = "github:" + SOURCE_REPOSITORY + ":" + SOURCE_PATH
CODEC = "hepta.cell-role-and-designed-family.value32.v1"
DECODE_MAX_ABS_ERROR = 0.20
ROLES = (
    "Representation",
    "MemoryRead",
    "Predictor",
    "Value",
    "Decision",
    "Evaluator",
    "Planner",
    "Router",
    "ActionProposal",
    "Plasticity",
    "Communication",
)
FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
DESIGNED_FAMILY = (
    "PERC",
    "MEM",
    "PRED",
    "CTRL",
    "CTRL",
    "VERIFY",
    "CTRL",
    "CTRL",
    "ACT",
    "LEARN",
    None,
)
# Coordinate i is +1 iff bit i is set; these are fixed protocol keys.
KEY_WORDS = (
    0xAAAAAAAA,
    0xCCCCCCCC,
    0x66666666,
    0xF0F0F0F0,
    0x5A5A5A5A,
    0x3C3C3C3C,
    0x96969696,
    0xFF00FF00,
    0x55AA55AA,
    0x33CC33CC,
    0x99669966,
)


def build(scope, source_bytes):
    """Pure construction: return (MemoryBank, manifest); perform no file I/O.

    K/V row order is CellRoleV1::tag() order, 0..10. All information used by
    decode is stored in V; metadata contains only row identity and provenance.
    The exact pinned Rust source is required, including its original bytes.
    """
    if not isinstance(source_bytes, bytes):
        raise TypeError("source_bytes must be the original cell_role.rs bytes")
    if sha256(source_bytes).hexdigest() != SOURCE_SHA256:
        raise ValueError("cell_role.rs differs from the audited pinned source")
    bank, journal, propositions = memory.empty(), [], []
    frontier = {
        "source_revision": SOURCE_COMMIT,
        "source_digest": SOURCE_SHA256,
    }
    for tag, (role, family, word) in enumerate(zip(ROLES, DESIGNED_FAMILY, KEY_WORDS)):
        key = np.array([1 if word & (1 << i) else -1 for i in range(32)], dtype="<f4")
        value = np.zeros(32, dtype="<f4")
        value[tag] = 1
        if family is None:
            value[18] = 1
        else:
            value[11 + FAMILIES.index(family)] = 1
        memory_id = "hepta-cell-role-" + str(tag)
        bank, receipt = memory.put(
            bank,
            memory_id=memory_id,
            scope_id=scope,
            key32=key,
            value32=value,
            source_id=SOURCE_ID,
            **frontier,
            expected_generation=bank.generation,
            expected_digest=bank.digest,
        )
        journal.append(receipt)
        propositions.append(
            {
                "memory_id": memory_id,
                "key_word_hex": f"{word:08x}",
                "source_fact": {"enum": "CellRoleV1", "role": role, "tag": tag},
                "design_mapping": {
                    "family": family,
                    "communication": role == "Communication",
                    "provenance": "explicit mapping designed in this experiment",
                },
                "positive_value_coordinates": np.flatnonzero(value).tolist(),
            }
        )
    manifest = {
        "schema": "hepta.hcsn.hepta-role-seed.v1",
        "scope_id": scope,
        "source": {
            "repository": SOURCE_REPOSITORY,
            "commit": SOURCE_COMMIT,
            "path": SOURCE_PATH,
            "sha256": SOURCE_SHA256,
            "git_blob": SOURCE_GIT_BLOB,
            "url": "https://github.com/"
            + SOURCE_REPOSITORY
            + "/blob/"
            + SOURCE_COMMIT
            + "/"
            + SOURCE_PATH,
        },
        "source_frontiers": {SOURCE_ID: frontier},
        "bank": bank.identity,
        "parameter_scalars": int(bank.K.size + bank.V.size),
        "K_sha256": sha256(bank.K.tobytes()).hexdigest(),
        "V_sha256": sha256(bank.V.tobytes()).hexdigest(),
        "codec": {
            "schema": CODEC,
            "dtype": "float32",
            "width": 32,
            "role_coordinates": {role: i for i, role in enumerate(ROLES)},
            "designed_family_coordinates": {
                family: 11 + i for i, family in enumerate(FAMILIES)
            },
            "communication_coordinate": 18,
            "reserved_zero_coordinates": list(range(19, 32)),
            "values": "One role bit; one family bit or Communication bit; all else zero.",
            "key_encoding": "32 fixed binary coordinates; bit i of key_word_hex gives +1, otherwise -1.",
            "decoder": "Read role/family/communication independently using argmax and threshold 0.5; reject undeclared combinations; require a unique code within the frozen error limit, including reserved zeros.",
            "decoder_max_abs_error": DECODE_MAX_ABS_ERROR,
        },
        "knowledge_propositions": propositions,
        "edit_journal": journal,
        "construction": {
            "method": "explicit CPU K/V assignment",
            "model_forward_calls": 0,
            "gradient_steps": 0,
            "optimizer_steps": 0,
        },
        "limits": [
            "Exactly eleven source enum/tag facts plus a declared experimental family mapping.",
            "Exact typed keys only; no synonym, paraphrase, language or semantic-query understanding.",
            "Names are supplied by the codec; retrieving a role label does not implement that role's skills.",
            "No authority, action permission, production owner admission or RSI capability is granted.",
            "Source currentness requires external frontier validation; this snapshot does not assert latest HEAD.",
            "Decoder tolerance is numeric code separation, not a knowledge-quality or neural-generalization score.",
        ],
    }
    return bank, manifest


def decode(payload):
    """Decode a numeric value32, independently reading its three semantic fields.

    Accept exact stored values and numerical readouts at most 0.20 away in
    every coordinate, including reserved zeros. This threshold is frozen
    before GPU evaluation; code neighborhoods are disjoint. Never infer
    family from role or consult bank metadata.
    A conflicting role/family combination is rejected, never silently repaired.
    """
    array = np.asarray(payload)
    if array.shape != (32,) or array.dtype.kind not in "fiu":
        raise ValueError("payload must be a real numeric vector of width 32")
    array = array.astype(np.float64)
    if not np.isfinite(array).all():
        raise ValueError("payload must be finite")
    tag = int(np.argmax(array[:11]))
    communication = bool(array[18] > 0.5)
    family_index = None if communication else int(np.argmax(array[11:18]))
    code = np.zeros(32, dtype=np.float64)
    code[tag] = 1
    if communication:
        code[18] = 1
    else:
        code[11 + family_index] = 1
    error = float(np.max(np.abs(array - code)))
    if error > DECODE_MAX_ABS_ERROR:
        raise ValueError("ambiguous, reserved-nonzero or invalid role/family code")
    family = None if family_index is None else FAMILIES[family_index]
    if family != DESIGNED_FAMILY[tag] or communication != (tag == 10):
        raise ValueError("undeclared role/family/communication combination")
    return {
        "role": ROLES[tag],
        "role_tag": tag,
        "family": family,
        "communication": communication,
        "max_code_error": error,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--scope", default="hepta-role-knowledge-v1")
    args = parser.parse_args()
    original = Path(args.source).read_bytes()
    bank, manifest = build(args.scope, original)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    memory.save(bank, output / "bank")
    (output / "cell_role.rs").write_bytes(original)
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps({"output": str(output), "bank": bank.identity}))
