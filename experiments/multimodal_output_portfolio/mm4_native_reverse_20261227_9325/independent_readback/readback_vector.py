"""Read-only validation of a finished MM4 vector archive.

No native worker, physical forward, encoder, codec, target, or live class
restore. Revalidates every archive member and content-addressed blob, then
checks typed scientific boundary records and all native request/return pairs.
"""
from pathlib import Path
from collections import OrderedDict
import argparse
import hashlib
import json
import os
import resource
import sys
import time
import zipfile
import zlib


def pin_stream(path):
    digest, total = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1 << 20), b""):
            total += len(data)
            digest.update(data)
    return {"bytes": total, "sha256": digest.hexdigest()}


def main(args):
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (900, 960))
    source = Path(args.parent_source)
    original_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(original_manifest).hexdigest() == "128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
    for name, expected in json.loads(original_manifest)["files"].items():
        assert pin_stream(source / name) == expected
    for name in ("vendor", "core", "research", "runner"):
        sys.path.insert(0, str(source / name))
    import numpy as np
    from mm4_typed import GraphView
    archive = Path(args.archive)
    report = json.loads(Path(args.archive_report).read_bytes())
    observed = pin_stream(archive)
    assert observed == {"bytes": args.archive_bytes, "sha256": args.archive_sha256}
    assert observed == {key: report["archive"][key] for key in ("bytes", "sha256")}
    cache, cached_bytes = OrderedDict(), 0
    numeric_requests, numeric_returns, terminals = {}, {}, []
    scalars, pullbacks, typed_selected, commands = [], [], [], {}
    directions = None
    with zipfile.ZipFile(archive) as z:
        members = z.infolist()
        names = [i.filename for i in members]
        assert len(names) == len(set(names)) == len(report["members"])
        assert set(names) == {i["name"] for i in report["members"]}
        for item in report["members"]:
            raw = z.read(item["name"])
            assert len(raw) == item["bytes"]
            assert hashlib.sha256(raw).hexdigest() == item["sha256"]
        index = json.loads(z.read("evidence/INDEX.json"))
        result = json.loads(z.read("RESULT.json"))
        status = json.loads(z.read("STATUS.json"))
        derivative_record = json.loads(z.read("CENTRE_DERIVATIVES.json"))
        protocol = json.loads(z.read("PROTOCOL.json"))

        def blob(pin):
            nonlocal cached_bytes
            digest = pin["sha256"]
            if digest in cache:
                cache.move_to_end(digest)
                return cache[digest]
            compressed = z.read("evidence/blobs/" + digest + ".zlib")
            assert {"bytes": len(compressed), "sha256": hashlib.sha256(compressed).hexdigest()} == pin["compressed"]
            raw = zlib.decompress(compressed)
            assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == digest
            cache[digest] = raw
            cached_bytes += len(raw)
            while cached_bytes > 64 << 20 and len(cache) > 1:
                _, removed = cache.popitem(last=False)
                cached_bytes -= len(removed)
            return raw

        def part(pin):
            value = json.loads(blob(pin))
            return {"schema": value["schema"], "logical_id": value["logical_id"],
                "part": value["part"], "nodes_jsonl": blob(value["nodes_jsonl"]),
                "arrays": tuple(np.frombuffer(blob(a["raw"]), dtype=a["dtype"]).reshape(a["shape"])
                                for a in value["arrays"]),
                "byte_values": tuple(blob(a) for a in value["byte_values"])}

        def field(view, cell, name):
            node = view.node(cell["ref"])
            assert node["kind"] == "dict"
            matches = [v for k, v in node["items"] if k == name]
            assert len(matches) == 1
            return matches[0]

        for expected in index["blobs"].values():
            blob(expected)
        selected_labels = {"complete_original_input_load", "frozen_probe_and_all_directions",
            "fixed_original_fee_policy", "complete_live_scalar_forward",
            "complete_live_pullback_return", "native_original", "finite_difference_check"}
        for expected in index["entries"]:
            raw = z.read("evidence/entries/" + expected["name"])
            assert len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"]
            entry = json.loads(raw)
            assert entry["label"] == expected["label"]
            if entry["label"] not in selected_labels:
                continue
            graph = entry["graph"]
            graph["parts"] = tuple(graph["parts"])
            view = GraphView(graph, part)
            try:
                validation = view.validate()
                typed_selected.append({"sequence": entry["sequence"], "label": entry["label"],
                    "nodes": validation["nodes"], "arrays": validation["arrays"]})
                if entry["label"] == "frozen_probe_and_all_directions":
                    directions = view.materialize()
                elif entry["label"] == "complete_live_scalar_forward":
                    scalars.append(view.materialize())
                elif entry["label"] == "complete_live_pullback_return":
                    root = graph["root"]
                    parameters = view.materialize(field(view, root, "parameters"))
                    rows_cell = field(view, root, "rows")
                    rows = view.node(rows_cell["ref"])
                    embedding = tuple(view.materialize(field(view, row, "embedding")) for row in rows["items"])
                    pullbacks.append((parameters, embedding))
                elif entry["label"] == "native_original":
                    value = view.materialize()
                    if value.get("operation") == "native_worker_terminal":
                        terminals.append(value)
                    if value.get("operation") != "native_numeric":
                        continue
                    seq, command = value["sequence"], value["command"]
                    raw = bytes.fromhex(value["raw_hex"])
                    assert raw.endswith(b"\n") and b"\r" not in raw
                    if value["phase"] == "request":
                        assert seq not in numeric_requests
                        assert hashlib.sha256(raw[:-1]).hexdigest() == value["request_sha256"]
                        assert raw[:-1].decode().split("\t")[:2] == [command, str(seq)]
                        numeric_requests[seq] = value
                        commands[command] = commands.get(command, 0) + 1
                    else:
                        assert seq not in numeric_returns and seq in numeric_requests
                        assert hashlib.sha256(raw).hexdigest() == value["return_sha256"]
                        request = numeric_requests[seq]
                        row = raw[:-1].decode().split("\t")
                        assert command == request["command"]
                        assert row[:4] == ["OK", str(seq), command, request["request_sha256"]]
                        assert row[-1] == "DENY_ALL"
                        numeric_returns[seq] = value
            finally:
                view.close()
        assert result["passed"] is True and status["passed"] is True and status["error"] is None
        assert len(result["checks"]) == 8 and all(x["passed"] and x["nonzero_analytic"] for x in result["checks"])
        assert len(scalars) == 17 and len(pullbacks) == 1
        assert commands == {"HELLO": 1, "LINEARIZE": 136, "VJP": 8, "QUIT": 1}
        assert set(numeric_requests) == set(numeric_returns) == set(range(1, 147))
        assert len(terminals) == 1
        terminal = terminals[0]
        assert terminal["exit_code"] == 0 and terminal["failed"] is False
        assert terminal["commands"] == 146 and terminal["contexts"] == 136
        assert terminal["stdout_tail_hex"] == "" and terminal["stderr_hex"] == ""
        p, embedding = pullbacks[0]
        dot = lambda a, b: float(np.sum(a * b))
        g, q, c, e = (directions[k] for k in ("generator", "physical", "critic", "embedding"))
        derivatives = {
            "generator": dot(p["text_weight"], g["T_weight"]) + dot(p["text_bias"], g["T_bias"])
                + sum(dot(p[k][m], g[k][m]) for k in ("numeric_weights", "numeric_biases") for m in range(3)),
            "physical": dot(p["body"], q["body"]) + dot(p["drive_raw"], q["drive"]),
            "critic": dot(p["critic_weight"], c["weight"]) + dot(p["critic_bias"], c["bias"]),
            "embedding": sum(dot(embedding[i], e[i]) for i in range(2))}
        assert derivatives == derivative_record["derivatives"]
        point_values = {}
        for scalar, ledger in zip(scalars, result["point_ledgers"], strict=True):
            assert scalar["value"] == ledger["objective"]
            assert tuple(row["row_identity"] for row in scalar["local_returns"]) == tuple(ledger["row_identities"])
            assert scalar["terminal_definition_identity"] == result["terminal_identity"] == protocol["terminal_identity"]
            assert all(row["terminal_definition_identity"] == result["terminal_identity"]
                       for row in scalar["local_returns"])
            assert json.loads(z.read(ledger["point"] + ".json")) == ledger
            assert ledger["point"] not in point_values
            point_values[ledger["point"]] = scalar["value"]
        for check in result["checks"]:
            kind, h = check["kind"], check["h"]
            step_index = protocol["fd_steps"].index(h)
            fd = (point_values[kind + "_h%d_plus" % step_index] -
                  point_values[kind + "_h%d_minus" % step_index]) / (2 * h)
            assert fd == check["finite_difference"] and derivatives[kind] == check["analytic"]
            assert abs(fd - derivatives[kind]) == check["absolute_error"]
            assert abs(fd - derivatives[kind]) <= check["tolerance"]
    assert pin_stream(archive) == observed
    answer = {"schema": "ndu.mm4.vector-independent-readback.v1", "passed": True,
        "archive": observed, "archive_members": len(members),
        "all_members_length_sha_crc_verified": True,
        "content_addressed_blobs_verified": len(index["blobs"]),
        "logical_records_byte_verified": len(index["entries"]),
        "selected_full_typed_graphs": len(typed_selected),
        "native_requests": len(numeric_requests), "native_returns": len(numeric_returns),
        "native_commands": commands, "native_terminal_verified": True,
        "retained_pullback_direction_inner_products_recomputed": derivatives,
        "typed_scalar_to_ledger_and_point_file_bindings_verified": 17,
        "saved_typed_scalar_FD_recomputed": 8,
        "maximum_FD_absolute_error": max(c["absolute_error"] for c in result["checks"]),
        "elapsed_seconds": time.monotonic() - start,
        "new_scientific_forward_reverse_calls": 0, "new_targets_or_codecs": 0,
        "live_classes_restored": 0, "automatic_retry": False}
    data = (json.dumps(answer, sort_keys=True, indent=2) + "\n").encode()
    with Path(args.output).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    assert Path(args.output).read_bytes() == data
    print(json.dumps(answer, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent-source", required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--archive-report", required=True)
    parser.add_argument("--archive-bytes", required=True, type=int)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
