"""Exact loaded-source identities; identity is not calibration or authentication."""
import importlib
from pathlib import Path
from .common import step
from .selection import digest, encode, need, sha

SOURCE_FILES = ("__init__.py", "common.py", "graph_input.py", "inherited_work.py",
    "numerics.py", "owner_observation.py", "policy.py", "producer.py",
    "selection.py", "source_basis.py")
QUALITY_GENERATION = "83080e8c46ffbc6e43d997aad19ce56a6f492743775fabfc716a3e019d054e66"
ORIGINAL_BASIS = "7674e60ac5897df5946c856dc40898416af1364bce6006c10b4523050a62c535"
NUMERIC_PINS = {
    "causal_information_tree_v1": "951fb8d0ed5307a54735732ff4ab2bc49c3993af623fd2dce451a5268c74aeb5",
    "causal_information_tree_v1.tree_contract": "0b74ac4a3422f841d1ee8bab09096d8cce34a3259c38f3cf1f631aa7e10b849b",
    "causal_information_tree_v1.tree_solver": "f0e8a86f1a599b40d201bccf504a2e3884e3c5de87a33743181cac81dc834ed4",
    "finite_census_interval_v2": "4a9eb6400ec935af0ab3557639ac74c961c74276380644c913256605b6086fbe",
    "finite_census_interval_v2.interval_fixed": "d68df2c2bf362c7e3bece5b2a5beb6d828573f36b7ca77fb5c89883d521ece05",
    "finite_census_interval_v2.elementary": "c489e78bc1a1ffe638ce1c78d96e49e8c594f0527ae28811c7871f47872d0c2c",
}


def verify_sources(expected, work, trace):
    """Two bounded read passes in the producer, without invoking any model."""
    from h36_is_quality_replay_v1 import quality_basis as original
    from h36_is_quality_replay_v1.quality_contract import begin, failed
    digest(expected)
    passes = trace.setdefault("source_passes", [])
    need(len(passes) < 2, "SOURCE_PASS_CAP")
    work.take("h36_p256.source_bytes_reservation", 4*1024*1024)
    record = dict(files=[], numeric=[], original_trace={}, returned=False)
    passes.append(record)
    try:
        for name in SOURCE_FILES:
            def local(name=name):
                raw = original._read(Path(__file__).with_name(name))
                row = dict(path=name, bytes=len(raw), sha256=sha(raw))
                record["files"].append(row)
                return row
            step(work, trace, "source_local", local, 4)
        need(sum(x["bytes"] for x in record["files"]) <= 1048576, "SOURCE_TOTAL")
        for name, pin in NUMERIC_PINS.items():
            def numeric(name=name, pin=pin):
                module = importlib.import_module(name)
                raw = original._read(module.__file__)
                need(sha(raw) == pin, "FROZEN_NUMERIC_SOURCE_" + name)
                row = dict(module=name, bytes=len(raw), sha256=pin)
                record["numeric"].append(row)
                return row
            step(work, trace, "source_numeric", numeric, 4)
        old_trace = record["original_trace"]
        begin(work, old_trace, ())
        quality_generation = original.source_generation(work, old_trace)
        basis_generation = original.verify_basis(work, old_trace)
        need(quality_generation == QUALITY_GENERATION and basis_generation == ORIGINAL_BASIS,
             "UNCHANGED_QUALITY_AND_OWNER_IMPLEMENTATION")
        manifest = dict(schema="hepta.h36-is-p256-family-source.v1",
            files=record["files"], numeric=record["numeric"],
            quality_generation=quality_generation, original_basis_generation=basis_generation)
        raw = encode(manifest, 65536)
        record["raw"], record["digest"] = raw, sha(raw)
        need(record["digest"] == expected, "EXACT_CALLER_SOURCE_PIN")
        work.check()
        record["returned"] = True
        return raw
    except BaseException as error:
        record["primary"], record["primary_traceback"] = error, error.__traceback__
        if record["original_trace"]:
            failed(record["original_trace"], error)
        raise
