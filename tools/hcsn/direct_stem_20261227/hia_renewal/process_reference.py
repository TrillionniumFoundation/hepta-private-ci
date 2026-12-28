"""Read the complete pinned batch reference; never evaluate a Cell or exponential."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

from . import state_router as router
from .hybrid_reference_recovery import project
from .native_renewal import Q, require
from .qualify_edit_admission import plain
from .semantic_storage import encoded, identity, _payload
from .state_router_reference import (FixedPointBox, checked_state, endpoint_parameters,
                                     finite_envelope, tracking_interval)
from .state_router_session import _identity

REFERENCE_SOURCE = "d4239110ae9cbb0659f112e21c1156caa4b7cb5c"
ARCHIVE_SHA = "e064d3b7498271350920fef1d8dadc8add9831a1b54431b42d58bf389dfbfb1a"
ARCHIVE_BYTES = 6898702
CASE = "registered-continuation-v1/runs/01_integer_reference_atomic_batch/"
EVENT_SHA = "4a6f285c31c9732cdb214737c8487e9becc4339f35380bf271c8fdfa2c4b383a"
LOGICAL_SHA = "79d4d164e5ee36ef2630b9503ac0337cdb2722f27498a12e1ed13bfa5d6e5a00"
INDEX_SHA = "b3d839e6d507961dbff13a54b7915cb66d25c70f575eef8b5d79317fb55af730"


def frozen_bytes(path, size, sha, limit):
    path = Path(path)
    require(type(size) is int and 0 <= size <= limit, "reference frozen size bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size,
                "reference file size or identity")
        raw = handle.read(size+1)
        after = os.fstat(handle.fileno())
        require(identity(before) == identity(after) == identity(path.stat(follow_symlinks=False)),
                "reference file changed during read")
    require(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha, "reference frozen bytes differ")
    return raw


def archive_files(path):
    raw = frozen_bytes(path, ARCHIVE_BYTES, ARCHIVE_SHA, 8*1024*1024)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == 125 and len({entry.filename for entry in entries}) == 125
                and sum(entry.file_size for entry in entries) <= 64*1024*1024
                and all(not entry.is_dir() and 0 <= entry.file_size <= 32*1024*1024
                        and not Path(entry.filename).is_absolute()
                        and ".." not in Path(entry.filename).parts for entry in entries),
                "reference archive member bounds")
        files = {entry.filename: archive.read(entry) for entry in entries}
    manifest = control(files, "MANIFEST.json")
    require(manifest["source_commit"] == REFERENCE_SOURCE and manifest["continuation_passed"] is True
            and manifest["original_suite_passed"] is False and
            manifest["postrun_new_Cell_evaluations"] == manifest["postrun_new_native_calls"] == 0
            and set(files) == set(manifest["files"]) | {"MANIFEST.json"}, "reference archive inventory")
    for name, item in manifest["files"].items():
        require(len(files[name]) == item["bytes"] and
                hashlib.sha256(files[name]).hexdigest() == item["sha256"], "reference member bytes")
    return files


def control(files, name):
    raw = files[name]
    require(len(raw) <= 1024*1024, "reference control bound")
    return json.loads(raw)


def fraction(value, *, maximum_characters=8192):
    require(type(value) is str and 0 < len(value) <= maximum_characters,
            "reference exact fraction spelling bound")
    result = F(value)
    require(value == f"{result.numerator}/{result.denominator}", "reference canonical exact fraction")
    return result


def parameters(value):
    require(type(value) is dict and set(value) == {"coefficients","rows"}
            and type(value["coefficients"]) is list and len(value["coefficients"]) == 4
            and type(value["rows"]) is list and len(value["rows"]) == 4, "reference parameter shape")
    coefficients = []
    for words in value["coefficients"]:
        require(type(words) is list and len(words) == 5
                and all(type(word) is int for word in words), "reference coefficient words")
        coefficients.append(tuple(words))
    rows = []
    for row in value["rows"]:
        require(type(row) is dict and set(row) == {"support","features","biases","temperature"}
                and type(row["support"]) is list and type(row["features"]) is list
                and type(row["biases"]) is list, "reference complete router row")
        rows.append(router.Row(tuple(row["support"]),
            tuple(tuple(fraction(x,maximum_characters=128) for x in vector) for vector in row["features"]),
            tuple(fraction(x,maximum_characters=128) for x in row["biases"]),
            fraction(row["temperature"],maximum_characters=128)))
    result = router.Version(tuple(coefficients), tuple(rows))
    router.gain_bound(result)
    require(encoded(plain(result)) == encoded(value), "reference full parameter round trip")
    return result


def read_semantics(files):
    raw = files[CASE+"SEMANTIC.json"]
    require(len(raw) == 1170 and hashlib.sha256(raw).hexdigest() == INDEX_SHA, "reference semantic index binding")
    index = control(files, CASE+"SEMANTIC.json")
    require(index["schema"] == "hepta.hcsn.state-router.semantic-shards.v1"
            and index["entries"] == 388 and len(index["shards"]) == 5
            and index["canonical_logical_bytes"] == 631847
            and index["canonical_logical_sha256"] == LOGICAL_SHA, "reference logical trace binding")
    entries, size = [], 0
    for ordinal, item in enumerate(index["shards"]):
        require(item["path"] == f"SEMANTIC.{ordinal:04d}.json"
                and item["first_entry"] == len(entries) and 0 < item["bytes"] <= 128*1024,
                "reference shard order and bounds")
        raw = files[CASE+item["path"]]
        require(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"],
                "reference shard bytes")
        part = json.loads(raw)
        require(encoded(part) == raw and part["ordinal"] == ordinal
                and part["first_entry"] == len(entries) and len(part["entries"]) == item["entries"],
                "reference shard complete sequence")
        entries.extend(part["entries"])
        size += len(raw)
    payload = dict(schema=index["logical_schema"], entries=entries,
        excluded_metadata=index["excluded_metadata"], raw_metadata_retained=index["raw_metadata_retained"])
    _payload(payload)
    logical = encoded(payload)
    require(size == index["shard_bytes"] == 632139 and len(entries) == 388
            and len(logical) == 631847 and hashlib.sha256(logical).hexdigest() == LOGICAL_SHA,
            "complete reference logical trace")
    return payload


def event_records(raw, expected):
    require(expected["durable_records"] == 2778 and expected["durable_bytes"] == len(raw) == 5233401
            and expected["durable_prefix_sha256"] == EVENT_SHA and expected["complete"] is True
            and expected["closed"] is True and expected["failed"] is False, "reference event binding")
    chain, previous, records, size = hashlib.sha256(), "0"*64, [], 0
    stream = io.BytesIO(raw)
    while True:
        line = stream.readline(128*1024+1)
        if not line:
            break
        require(len(line) <= 128*1024 and len(records)+1 <= 2778
                and size+len(line) <= 5233401, "reference cumulative event bounds")
        record = json.loads(line)
        require(encoded(record) == line and type(record["sequence"]) is int
                and record["sequence"] == len(records) and record["previous_sha256"] == previous,
                "reference complete canonical event chain")
        records.append(record)
        chain.update(line)
        previous, size = hashlib.sha256(line).hexdigest(), size+len(line)
    require(len(records) == 2778 and size == 5233401 and chain.hexdigest() == EVENT_SHA
            and previous == expected["last_sha256"] and records[-1]["kind"] == "terminal"
            and records[-1]["data"]["outcome"] == "scientific_checks_completed", "reference full event readback")
    return records


def box(value):
    require(type(value) is dict and set(value) == {"endpoint","parameters_identity","center_words",
        "residual_intervals","residual_upper","radius","steps"}, "reference complete fixed-point box")
    result = FixedPointBox(value["endpoint"], value["parameters_identity"], tuple(value["center_words"]),
        tuple(tuple(fraction(x) for x in pair) for pair in value["residual_intervals"]),
        fraction(value["residual_upper"]), fraction(value["radius"]), value["steps"])
    require(type(result.steps) is int and result.steps == 128, "reference fixed Picard provenance")
    tracking_interval(result.center_words, result, (F(1),), 0)
    return result


class ReusedPoints:
    def __init__(self, records, contract):
        self.boxes = {}
        self.endpoints = endpoint_parameters(contract.base)
        for name, expected_parameters in self.endpoints:
            selected = [r for r in records if r["data"].get("endpoint", r["data"].get("name")) == name]
            by_kind = {}
            for record in selected:
                by_kind.setdefault(record["kind"], []).append(record)
            headers = by_kind.get("fixed_point_endpoint", [])
            enclosures = by_kind.get("fixed_point_enclosure", [])
            require(len(headers) == len(enclosures) == 1, "reference two complete endpoint witnesses")
            header = headers[0]["data"]
            parsed = parameters(header["parameters"])
            require(parsed == expected_parameters and header["identity"] == _identity(parsed),
                    "reference exact endpoint parameters")
            retained = box(enclosures[0]["data"])
            require(retained.parameters_identity == _identity(parsed), "reference box parameter identity")
            requests = by_kind.get("fixed_point_picard_request", [])
            returns = by_kind.get("fixed_point_picard_returned", [])
            require(len(requests) == len(returns) == 128, "reference fixed iteration count")
            center, previous_sequence = (Q//2,)*8, headers[0]["sequence"]
            for iteration, (request, returned) in enumerate(zip(requests, returns)):
                ask, reply = request["data"], returned["data"]
                require(ask["iteration"] == reply["iteration"] == iteration
                        and tuple(ask["state"]) == center
                        and previous_sequence < request["sequence"] < returned["sequence"],
                        "reference complete old Picard state chain")
                value = reply["result"]
                require(type(value["words"]) is list and len(value["words"]) == 4
                        and all(type(pair) is list and len(pair) == 2 for pair in value["words"])
                        and type(value["local_integer_evaluations"]) is int
                        and value["local_integer_evaluations"] == 4 and len(value["probabilities"]) == 4
                        and F(0) <= fraction(value["error_upper"]) <= router.EPSILON,
                        "reference returned Picard local work and domain")
                center = checked_state(tuple(word for pair in value["words"] for word in pair))
                previous_sequence = returned["sequence"]
            require(center == retained.center_words, "reference retained center after exactly 128 iterations")
            requests = by_kind.get("fixed_point_residual_request", [])
            returns = by_kind.get("fixed_point_residual_returned", [])
            require(len(requests) == len(returns) == 4, "reference independent residual block count")
            intervals = []
            for cell, (request, returned) in enumerate(zip(requests, returns)):
                ask, reply = request["data"], returned["data"]
                require(ask["cell"] == reply["cell"] == cell and tuple(ask["center"]) == center
                        and previous_sequence < request["sequence"] < returned["sequence"],
                        "reference residual center and cell provenance")
                image = reply["image"]
                require(type(image["intervals"]) is list and len(image["intervals"]) == 2,
                        "reference residual output dimensions")
                intervals.extend(tuple(fraction(x) for x in pair) for pair in image["intervals"])
                previous_sequence = returned["sequence"]
            require(tuple(intervals) == retained.residual_intervals
                    and previous_sequence < enclosures[0]["sequence"],
                    "reference box is the complete recorded independent residual")
            self.boxes[parsed] = retained
        require(len(self.boxes) == 2, "reference distinct endpoint functions")

    def get(self, value):
        require(value in self.boxes and len(self.boxes) == 2, "reference unregistered endpoint")
        result = self.boxes[value]
        require(result.parameters_identity == _identity(value), "reference full endpoint identity")
        return result

    def snapshot(self):
        return dict(reused_endpoints=len(self.boxes), source_commit=REFERENCE_SOURCE,
            old_recorded_picard_full_map_returns=256, old_recorded_picard_local_evaluations=1024,
            old_recorded_independent_residual_blocks=8, new_fixed_point_local_evaluations=0,
            new_reference_Cell_evaluations=0, new_exponential_evaluations=0, new_native_calls=0)


class BoundReference:
    def __init__(self, path, current_root, contract):
        files = archive_files(path)
        manifest = control(files, "source/FROZEN_SOURCE.json")
        qualifier = control(files, CASE+"QUALIFICATION.json")
        require(manifest["source_commit"] == qualifier["source_commit"] == REFERENCE_SOURCE
                and len(manifest["files"]) == 44 and qualifier["passed"] is True
                and qualifier["mode"] == "integer_reference" and qualifier["scheduler"] == "atomic_batch"
                and qualifier["separate_failure_probe"] is False and qualifier["transitions"] == 128
                and qualifier["main_native_scalar_calls"] == qualifier["separate_probe_native_scalar_calls"] == 0
                and qualifier["main_reference_backend_pairs"] == 256
                and qualifier["fixed_point_host_local_evaluations"] == 1024,
                "reference original source and successful finite scope")
        root = Path(current_root).resolve()
        for name, item in manifest["files"].items():
            relative = Path(name)
            require(not relative.is_absolute() and ".." not in relative.parts
                    and (root/relative).resolve().is_relative_to(root), "reference source path")
            require(files["source/"+name] == frozen_bytes(root/relative, item["bytes"], item["sha256"],
                                                        1024*1024), "reference source changed")
        self.trace = read_semantics(files)
        records = event_records(files[CASE+"EVENTS.jsonl"], qualifier["events"])
        require(encoded(project(records)) == encoded(self.trace), "reference full event/semantic equality")
        initial = [item["data"] for item in self.trace["entries"] if item["kind"] == "initial"]
        require(len(initial) == 1 and encoded(initial[0]["contract"]) == encoded(plain(contract)),
                "reference mathematical contract unchanged")
        counts = Counter(record["kind"] for record in records)
        for kind, expected in (("version",65),("aggregate_probe",1),("fixed_point_endpoint",2),
                ("fixed_point_enclosure",2),("fixed_point_picard_request",256),
                ("fixed_point_picard_returned",256),("fixed_point_residual_request",8),
                ("fixed_point_residual_returned",8),("transition_returned",128),
                ("worker_request",256),("worker_returned",256),("independent_integer_returned",256)):
            require(counts[kind] == expected, "reference complete original work records")
        self.points = ReusedPoints(records, contract)
        self.envelope = finite_envelope(contract)
        self.qualifier, self.source_inventory = qualifier, manifest["files"]
        terminal = qualifier["terminal"]
        require(terminal["terminal_target_pass"] is True and terminal["interval_readback_consistent"] is True
                and fraction(terminal["theoretical_envelope"]) == self.envelope[-1] <= F(1,16),
                "reference terminal finite bound")
        self.record_counts = dict(counts)
        self.logical_sha256 = hashlib.sha256(encoded(self.trace)).hexdigest()
        self.archive_path = str(Path(path).resolve())

    def summary(self):
        return dict(archive_sha256=ARCHIVE_SHA, archive_bytes=ARCHIVE_BYTES, archive_members=125,
            source_commit=REFERENCE_SOURCE, unchanged_source_files=len(self.source_inventory),
            complete_event_records=2778, event_sha256=EVENT_SHA, complete_semantic_entries=388,
            logical_sha256=self.logical_sha256, original_five_case_passed=False,
            passing_batch_reference_reused=True, fixed_points=self.points.snapshot(),
            new_reference_or_fixed_point_Cell_calls=0, new_exponential_evaluations=0,
            original_costs_relabelled_as_new=False)
