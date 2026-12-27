"""Exact Root-accepted fractions observation consumer; no runtime discovery/import.
Called only after every local source byte is admitted. Parent owns all read I/O.
The old182 map is copied intact; only explicitly approved observed extras are added.
"""
import hashlib
import json

SOURCE_PIN = {"bytes":14453,"sha256":"d4a2792ee4331345e298d09f0761c575c8633904871a862ac2f74a70467af2ac"}
BASE_PIN = {"bytes":47926,"sha256":"10ad19597036d648b8cfca414bda258329c6842c55dfd26fb2f6ef91d1e3d47c"}
FILES = {"FRACTIONS_OBSERVATION.json": 2 << 20,
         "FRACTIONS_H_STATUS.json": 32768, "FRACTIONS_H_READ.json": 8 << 20}
FIELDS = {"schema", "accepted_by_Root", "publication", "H", "inputs", "approved_files"}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def unique(pairs):
    out = {}
    for k, value in pairs:
        need(k not in out, "duplicate fractions evidence key")
        out[k] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite fractions evidence")))


def hexword(value, width):
    return type(value) is str and len(value) == width and set(value) <= set("0123456789abcdef") and value != "0" * width


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def validate_slot(slot):
    need(type(slot) is dict and set(slot) == FIELDS
         and slot["schema"] == "hepta.english384.approved-fractions-extension.v1"
         and slot["accepted_by_Root"] is True and hexword(slot["publication"], 40),
         "explicit_Root_extension_acceptance")
    h = slot["H"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code",
         "complete", "durable", "terminal", "stdout_eof", "stderr_eof"}
         and type(h["job_id"]) is str and 1 <= len(h["job_id"]) <= 128
         and hexword(h["request_digest"], 64) and type(h["exit_code"]) is int
         and h["exit_code"] == 0 and all(h[k] is True for k in
             ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")),
         "original_extension_H0_complete")
    need(type(slot["inputs"]) is dict and set(slot["inputs"]) == set(FILES),
         "exact_three_original_extension_files")
    for name, cap in FILES.items():
        b = slot["inputs"][name]
        need(type(b) is dict and set(b) == {"bytes", "sha256"}
