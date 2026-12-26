"""New-fixture differential qualification, full records and every backup diagnostic."""
from dataclasses import asdict
from fractions import Fraction
import json
import struct
from reuse_dependencies import reference
from reuse_solver import compile_reused

ref = reference()
LOGICAL = {"record_attempts": "record_attempts", "records_completed": "records_completed",
           "terminal_records": "terminal_records", "risk_terms_completed": "risk_terms_completed",
           "implicit_attempted": "logical_backup_requests", "implicit_completed": "logical_backup_completed"}


def bit_payload(value):
    if type(value) is float:
        return {"f64_word": struct.pack(">d", value).hex()}
    if type(value) is Fraction:
        return {"rational": (value.numerator, value.denominator)}
    if type(value) in (tuple, list):
        return [bit_payload(v) for v in value]
    if type(value) is dict:
        return {k: bit_payload(v) for k, v in value.items()}
    return value


def payload(owner):
    return {node: [ref.solver.record_payload(r) for r in rows] for node, rows in owner.frontiers.items()}


def diagnostics(path, phase):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    return [(r["diagnostic"], r["utility"]) for r in rows if r["phase"] == phase]


def run(root, definitions, execution):
    owners, summaries = {}, []
    for name, model, cap, roots, records, kernels, hits in definitions:
        here = root / name
        here.mkdir()
        ref.recording.write(here / "MODEL.json", ref.admission.model_payload(model))
        classic = ref.solver.compile_model(model, cap, trace=ref.recording.Trace(here / "classic.jsonl"))
        ref.recording.write(here / "CLASSIC_RECORDS.json", payload(classic))
        optimized = compile_reused(model, cap, execution=execution,
                                   trace=ref.recording.Trace(here / "reuse.jsonl"))
        ref.recording.write(here / "REUSE_RECORDS.json", payload(optimized))
        ref.recording.write(here / "CACHE_ENTRIES.json", [asdict(e) for e in optimized.cache_entries])
        ref.recording.write(here / "INDEX.json", {
            "retained": {k: [r.ordinal for r in v] for k, v in optimized.index.items()},
            "certificates": {k: dict(v) for k, v in optimized.index_certificates.items()}})
        row = {"name": name, "root_records": len(optimized.records),
               "all_records": sum(map(len, optimized.frontiers.values())),
               "classic_ledger": dict(classic.ledger), "reuse_ledger": dict(optimized.ledger)}
        ref.recording.write(here / "BEFORE_ASSERTIONS.json", row)
        if (tuple(classic.frontiers) != tuple(optimized.frontiers)
                or bit_payload(payload(classic)) != bit_payload(payload(optimized))
                or any(classic.ledger[a] != optimized.ledger[b] for a, b in LOGICAL.items())
                or bit_payload(diagnostics(here / "classic.jsonl", "implicit_returned"))
                != bit_payload(diagnostics(here / "reuse.jsonl", "logical_backup_returned"))):
            raise AssertionError("The complete logical records, risk operations or numerical words differ")
        if (row["root_records"] != roots or row["all_records"] != records
                or optimized.ledger["actual_kernel_attempts"] != kernels
                or optimized.ledger["actual_kernel_completed"] != kernels
                or optimized.ledger["cache_hits"] != hits
                or optimized.ledger["cache_entries"] != kernels
                or kernels + hits != optimized.ledger["logical_backup_requests"]):
            raise AssertionError("A fixed cache mechanism fixture changed")
        inner = optimized._complete
        for rows in optimized.frontiers.values():
            for r in rows:
                if inner._records.get(id(r)) is not r or any(
                        c is not None and inner._records.get(id(c)) is not c for c in r.children):
                    raise AssertionError("A complete witness or its actual child lost owner registration")
        summaries.append(row)
        owners[name] = (classic, optimized)
    return owners, summaries
