"""Read byte-pinned solver inputs through the existing bounded evidence reader."""

import importlib.util
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
READER = "qa/repository-consolidation/20261115/restore_raw_evidence.py"
INPUTS = {
    "qa/memory-development-20261025/protocol.json": {
        "source_commit": "16d1daa65192b152b232d3536f0a87d1fea7b11f",
        "source_blob": "724ad9bc56e96fa3c53f1aca0972e49a2f072fba",
        "original_path": "qa/memory-development-20261025/protocol.json",
        "original_bytes": 7508,
        "original_sha256": "2e565543b49abc8b17202d1daee1b9e215e86129e5b2411ed7ef7f41153c829e",
        "stored_path": "archive/branch-convergence-20261113/retained-16d1/compressed/qa/memory-development-20261025/protocol.json.gz",
        "stored_bytes": 2820,
        "stored_sha256": "f56b869e3216eb02a4f1c1b394f66e834a869007314acb0f0122cb66acdcc1c2",
        "stored_blob": "44084aa766a63c4ac447603735dfadba1469786e",
    },
    "scripts/memory_cell_evaluation/codec_contract_v2.json": {
        "source_commit": "16d1daa65192b152b232d3536f0a87d1fea7b11f",
        "source_blob": "2dcf8238b9cf202f22fab4619c4e25bd16e604ad",
        "original_path": "scripts/memory_cell_evaluation/codec_contract_v2.json",
        "original_bytes": 6082,
        "original_sha256": "12077c2c7559b4ba9b8000b0bf437e420a33f283fc66eea4deacbf1023dba30a",
        "stored_path": "archive/branch-convergence-20261113/retained-16d1/compressed/scripts/memory_cell_evaluation/codec_contract_v2.json.gz",
        "stored_bytes": 2115,
        "stored_sha256": "d586f6f63a193e6b5e78b357114e2c6a4fa21ba47a703957f2f0f05ed694d084",
        "stored_blob": "fa71e0ec060e59c4c84e21bac6f4248988c96d45",
    },
    "scripts/memory_cell_evaluation/ruff_contract.json": {
        "source_commit": "16d1daa65192b152b232d3536f0a87d1fea7b11f",
        "source_blob": "0aa2c515a9b92d6b4112ce77e2a78cbe9614c7a2",
        "original_path": "scripts/memory_cell_evaluation/ruff_contract.json",
        "original_bytes": 12212,
        "original_sha256": "df2507680813e86d08b94877e6985476927b2bb76d5ec4bdb083ad5b3e86a8dc",
        "stored_path": "archive/branch-convergence-20261113/retained-16d1/compressed/scripts/memory_cell_evaluation/ruff_contract.json.gz",
        "stored_bytes": 3487,
        "stored_sha256": "5d862d597dece3bd9b5fce3bb15ee18326e8738885efd4275edf8266a8000b31",
        "stored_blob": "f2586f2cbee5cf70d670109a055b850382a5ec11",
    },
}


def original_bytes(relative, *, repo=None):
    root = REPO if repo is None else Path(repo)
    entry = INPUTS[relative]
    spec = importlib.util.spec_from_file_location(
        "_solver_frozen_evidence_reader", root / READER
    )
    if spec is None or spec.loader is None:
        raise ImportError("frozen input reader unavailable")
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    return reader.read_verified(
        root,
        relative,
        entry["original_bytes"],
        entry["original_sha256"],
        index=INPUTS,
    )


def frozen_source_paths(repo):
    root = Path(repo)
    return [root / READER, *(root / row["stored_path"] for row in INPUTS.values())]
