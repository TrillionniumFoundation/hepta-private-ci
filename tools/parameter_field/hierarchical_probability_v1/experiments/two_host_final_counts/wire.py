"""Strict bounded wire representation for the frozen two-host count experiment."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import re

MAX_JSON = 1 << 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def loads(raw):
    require(type(raw) is bytes and len(raw) <= MAX_JSON, "bounded byte input")
    def reject(value):
        raise ValueError("noninteger JSON numeric token: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                      parse_float=reject, parse_constant=reject)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    raw = value if type(value) is bytes else canonical(value)
    with Path(path).open("xb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": sha(raw)}


def fraction(text):
    require(type(text) is str and len(text) <= 640 and
            re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", text),
            "canonical bounded rational string")
    value = Fraction(text)
    require(str(value) == text and max(abs(value.numerator).bit_length(),
                                     value.denominator.bit_length()) <= 2048,
            "noncanonical or oversized rational")
    return value


def check_frozen(directory):
    directory = Path(directory)
    manifest_bytes = (directory / "BUNDLE_MANIFEST.json").read_bytes()
    manifest = loads(manifest_bytes)
    require(manifest["schema"] == "hepta.two-host-digits.bundle.v1", "bundle schema")
    for relative, record in manifest["files"].items():
        require(type(relative) is str and not Path(relative).is_absolute() and
                ".." not in Path(relative).parts, "unsafe bundle path")
        raw = (directory / relative).read_bytes()
        require(len(raw) == record["bytes"] and sha(raw) == record["sha256"],
                "frozen file changed: " + relative)
    protocol_bytes = (directory / "PROTOCOL.json").read_bytes()
    protocol = loads(protocol_bytes)
    require(sha(protocol_bytes) == manifest["protocol_sha256"], "protocol binding")
    return protocol, sha(manifest_bytes)


def admission(directory, budget):
    from frozen_hpv1.saving import decode
    from frozen_hpv1.statistics import Dataset
    directory = Path(directory)
    protocol, bundle_digest = check_frozen(directory)
    model = decode((directory / "final.json").read_bytes(),
                   (directory / "final.f64").read_bytes(), budget)
    require(model.identity == protocol["parent_identity"], "parent identity")
    raw = (directory / "train_data.json").read_bytes()
    data = loads(raw)
    require(data["schema"] == "hepta.two-host-digits.train-data.v1", "data schema")
    rows, ids = data["rows"], data["original_train_ids"]
    require(len(rows) == len(ids) == protocol["rows"] and
            len(set(ids)) == len(ids) and all(type(i) is int for i in ids), "train IDs")
    admitted = []
    for row in rows:
        require(type(row) is list and len(row) == 3, "data row shape")
        gates, label, weight = row
        require(type(gates) is list and len(gates) == protocol["components"] and
                all(type(v) is int and v >= 0 for v in gates) and
                sum(gates) == 1 << protocol["gate_bits"], "integer dyadic gates")
        require(type(label) is int and 0 <= label < protocol["tokens"], "label")
        require(type(weight) is str and fraction(weight) == 1, "original unit weight")
        admitted.append((tuple(Fraction(v, 1 << protocol["gate_bits"]) for v in gates),
                         label, fraction(weight)))
    dataset = Dataset.build(model, admitted, budget)
    return protocol, bundle_digest, model, dataset, ids


def encode_counts(summary):
    def counts(rows):
        return [[token, [str(v) for v in row]] for token, row in rows]
    return {"parent": summary.parent, "dataset": summary.dataset,
            "indices": list(summary.indices), "precision": summary.precision,
            "lower": counts(summary.lower), "upper": counts(summary.upper),
            "producer": counts(summary.producer.counts), "weight": str(summary.weight)}


def decode_counts(value, protocol):
    from frozen_hpv1.statistics import Summary
    from frozen_hpv1.interval_statistics import IntervalSummary
    require(type(value) is dict and set(value) ==
            {"parent", "dataset", "indices", "precision", "lower", "upper",
             "producer", "weight"}, "summary fields")
    require(value["parent"] == protocol["parent_identity"] and
            type(value["dataset"]) is str and re.fullmatch("[0-9a-f]{64}", value["dataset"]),
            "summary identities")
    indices = value["indices"]
    require(type(indices) is list and len(indices) <= protocol["rows"] and
            all(type(i) is int and 0 <= i < protocol["rows"] for i in indices) and
            indices == sorted(set(indices)), "summary indices")
    require(type(value["precision"]) is int and value["precision"] == protocol["count_bits"],
            "summary count precision")
    def counts(rows):
        require(type(rows) is list and len(rows) <= protocol["tokens"], "count rows")
        result = []
        for entry in rows:
            require(type(entry) is list and len(entry) == 2 and type(entry[0]) is int and
                    0 <= entry[0] < protocol["tokens"] and type(entry[1]) is list and
                    len(entry[1]) == protocol["components"], "count row shape")
            result.append((entry[0], tuple(fraction(v) for v in entry[1])))
        require([x[0] for x in result] == sorted(set(x[0] for x in result)), "count token order")
        return tuple(result)
    parent, dataset, indices = value["parent"], value["dataset"], tuple(indices)
    weight = fraction(value["weight"])
    producer = Summary(parent, dataset, indices, counts(value["producer"]), weight)
    return IntervalSummary(parent, dataset, indices, value["precision"],
                           counts(value["lower"]), counts(value["upper"]), producer, weight)
