"""Load the immutable, independently verified preparation inputs."""
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "GENERATION_PROTOCOL.json").read_bytes())
RAW = gzip.decompress((HERE.parent / "evidence-epoch2/GENERATION_CANDIDATE_INPUTS.json.gz").read_bytes())
if {"bytes": len(RAW), "sha256": hashlib.sha256(RAW).hexdigest()} != CONFIG["prepared_inputs"]:
    raise ValueError("frozen preparation input bytes")
PINS = json.loads(RAW)
if PINS["prepared_source"] != "3895484ca2847dffb847930262195177def8f476":
    raise ValueError("fixed preparation source")
if PINS["prepared_artifact_id"] != 15489694767 or len(PINS["packages"]) != 53:
    raise ValueError("fixed preparation identity")
if PINS["status"] != "READBACK_INPUTS_FOR_REVIEW_NOT_EXECUTION_AUTHORITY":
    raise ValueError("preparation scope")
