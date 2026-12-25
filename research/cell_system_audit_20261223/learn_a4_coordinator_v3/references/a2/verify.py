"""Read-only checks of A2 original artifacts; never imports or calls a model."""
import hashlib
import json
import pathlib
import struct

Q = 1 << 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, limit=128 * 1024 * 1024):
    path = pathlib.Path(path)
    require(path.is_file() and not path.is_symlink(), "regular evidence file")
    require(path.stat().st_size <= limit, "bounded evidence read")
    return path.read_bytes()


def load(path):
    return json.loads(read(path))


def pinned(pin, root=None):
    path = pathlib.Path(pin["path"])
    if root is not None:
        require(path.parent == pathlib.Path(root), "original per-call result location")
    data = read(path)
    require(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "exact pinned bytes")
    return data


class Cursor:
    def __init__(self, data):
        self.data = data
        self.at = 0

    def take(self, n):
        require(0 <= n <= len(self.data) - self.at, "complete literal record")
        value = self.data[self.at:self.at + n]
        self.at += n
        return value

    def u(self):
        return int.from_bytes(self.take(8), "big")

    def d(self):
        return self.take(32).hex()

    def identifier(self):
        n = self.u()
        require(0 < n <= 1024, "bounded original ID")
        return self.take(n).decode("utf-8")

    def vector(self, maximum):
        n = self.u()
        require(n <= maximum, "bounded original vector")
        return [int.from_bytes(self.take(8), "big", signed=True) for _ in range(n)]

    def end(self):
        require(self.at == len(self.data), "no omitted record suffix")


def window_deadline(root, invocation, begin, call, index):
    """Original per-window sample -> tighter child bounds, never a renewed parent."""
    value = begin["binding"]["window_deadline"]
    require(call["window_deadline"] == value, "one immutable child window through completion")
    parent = invocation["clock"]
    sample = value["prepared_at"]
    required = {"prepared_at", "original_neural_budget_micros", "parent_deadline_micros",
                "parent_expires_unix_ms", "span_millis", "deadline_micros", "deadline_unix_ms"}
    require(set(value) == required and value["original_neural_budget_micros"] == 10_000_000
            and value["parent_deadline_micros"] == parent["deadline_monotonic_ns"] // 1000
            and value["parent_expires_unix_ms"] == parent["original_expires_unix_ms"]
            and begin["binding"]["original_clock"] == parent, "unchanged original parent and production budget")
    now = sample["monotonic_ns"] // 1000
    span = min(10_000, (value["parent_deadline_micros"] - now) // 1000,
               value["parent_expires_unix_ms"] - sample["unix_ms"])
    require(type(span) is int and span > 0 and value["span_millis"] == span
            and value["deadline_micros"] == now + span * 1000
            and value["deadline_unix_ms"] == sample["unix_ms"] + span,
            "same conservative child span in both original clock domains")
    terminal = call["actual_terminal_clock"]
    require(parent["caller_monotonic_ns"] <= sample["monotonic_ns"]
            <= begin["clock"]["monotonic_ns"] <= terminal["monotonic_ns"]
            and terminal["monotonic_ns"] // 1000 < value["deadline_micros"]
            and sample["unix_ms"] <= begin["clock"]["unix_ms"]
                <= terminal["unix_ms"] < value["deadline_unix_ms"],
            "whole original completed window fits the child and parent limits")
    issuer = load(pathlib.Path(root) / f"ISSUER_{index:03}.json")
    request, response = issuer["request"], issuer["response"]
    grant = response["result"]["grant"]["grant"]
    require(issuer["fixture"] is True and response["result"]["outcome"] == "granted"
            and request["proposal"]["deadline_unix_ms"] == value["deadline_unix_ms"]
            and response["plan_digest"] == request["plan_digest"]
            and bytes(request["plan_digest"]).hex() == begin["binding"]["plan_digest"]
            and grant["binding"] == request["binding"]
            and grant["expires_at_unix_ms"] == value["deadline_unix_ms"]
            and issuer["actual_clock"]["unix_ms"] < value["deadline_unix_ms"]
            and issuer["actual_clock"]["monotonic_ns"] // 1000 < value["deadline_micros"],
            "actual original issuer/plan/grant retained the same child deadline")
    return value["deadline_micros"]


def journal(root, calls, windows, deadlines, plans, expected_scope, expected_objective):
    """Literal CJ03 frame decoder, bound to original codec source pins."""
    data = read(pathlib.Path(root) / "cell-owner/journal", 64 * 1024 * 1024)
    require(data[:8] == b"HPTACJ03" and len(data) >= 40, "original CJ03 header")
    at, previous, anchors, payloads = 40, bytes.fromhex(sha(data[:40])), [], []
    while at < len(data):
        require(at + 4 <= len(data), "complete frame length")
        size = int.from_bytes(data[at:at + 4], "big")
        require(0 < size <= 131072 and at + 36 + size <= len(data), "complete bounded frame")
        payload = data[at + 4:at + 4 + size]
        sequence = len(payloads) + 1
        next_hash = hashlib.sha256(b"hepta.cell.journal.frame.v1" + previous
                                  + sequence.to_bytes(8, "big") + size.to_bytes(8, "big")
                                  + payload).digest()
        require(next_hash == data[at + 4 + size:at + 36 + size], "original frame hash")
        anchors.append(next_hash)
        payloads.append(payload)
        previous, at = next_hash, at + size + 36
    require(len(payloads) == 3 * len(calls) and len(deadlines) == len(calls),
            "three actual frames and one original child deadline for each completed step")
    for i, (call, window) in enumerate(zip(calls, windows, strict=True)):
        deadline = deadlines[i]
        admission = Cursor(payloads[3 * i])
        require(admission.take(1) == b"\x03" and admission.u() == 0, "new deferred admission")
        require(admission.u() == i and admission.u() == 1, "original partition revision and epoch")
        scope, definition, frontier, before = [admission.d() for _ in range(4)]
        operation = admission.identifier()
        semantic = admission.d()
        require(admission.u() == deadline and admission.u() < deadline, "original admission deadline")
        request, config, model = [admission.identifier() for _ in range(3)]
        require(admission.u() == 1, "runtime generation is one")
        model_fields = [admission.d() for _ in range(4)]
        require(admission.vector(512) == window["values_q24"], "actual admitted window bytes")
        require(admission.u() == 5 and admission.take(1) == b"\x00", "five outputs, queue initially unknown")
        admission.end()
        queue = Cursor(payloads[3 * i + 1])
        require(queue.take(1) == b"\x04" and queue.u() == 0, "one original dispatch sample")
        require(queue.identifier() == operation, "queue operation")
        request_digest, queue_age = queue.d(), queue.u()
        queue.end()
        commit = Cursor(payloads[3 * i + 2])
        require(commit.take(1) == b"\x00" and commit.u() == 0, "decision commit")
        require(commit.u() == i and commit.u() == 1, "commit original revision and epoch")
        original_deadline, decided, committed = commit.u(), commit.u(), commit.u()
        require(original_deadline == deadline and decided <= committed < deadline, "on-time original commit")
        context = [commit.d() for _ in range(5)]
        require(context[0] == scope and context[1] == expected_objective
                and commit.u() == i + 1, "original scope, publication objective and sparse sequence")
        require(commit.u() < deadline, "original sparse clock")
        drive, prediction = commit.vector(256), commit.vector(256)
        require(commit.identifier() == operation, "same admitted operation")
        fields = [commit.d() for _ in range(7)]
        selected, confidence, ood = commit.identifier(), commit.u(), commit.u()
        require(commit.take(1) == b"\x00", "not a late decision")
        n = commit.u()
        require(n == 2, "fixed two-candidate Cell policy")
        policy = [{"candidate": commit.identifier(), "allowed": bool(commit.take(1)[0]),
                   "probability_ppm": commit.u()} for _ in range(n)]
        costs = [commit.u() for _ in range(7)]
        commit.end()
        cp = call["checkpoint"]
        require(cp["journal_header"] == sha(data[:40]) and scope == expected_scope, "original header and scope")
        require(cp["operation_id"] == operation and cp["semantic_request_digest"] == semantic,
                "original receipt and canonical operation")
        names = ["operation_digest", "semantic_request_digest", "bundle_digest", "source_frontier",
                 "checkpoint_before", "checkpoint_after", "model_output_digest"]
        require([cp[k] for k in names] == fields and fields[3] == frontier and fields[4] == before,
                "complete committed receipt digests")
        require(cp["definition_digest"] == definition and cp["writer_epoch"] == 1
                and cp["partition_revision"] == i + 1, "current witnessed partition")
        require(cp["drive_q24"] == drive == cp["activation_q24"]
                and cp["prediction_q24"] == prediction == [0] * 5
                and drive == [call["score_q24"], 0, 0, 0, 0], "actual committed axis zero")
        require(cp["selected_candidate"] == selected and cp["confidence_ppm"] == confidence
                and cp["ood_ppm"] == ood and cp["policy"] == policy
                and cp["deadline_exceeded"] is False, "original Cell policy receipt")
        keys = ["model_latency_micros", "queue_age_micros", "resident_bytes",
                "transient_allocation_bytes", "checkpoint_bytes",
                "consumed_input_bytes", "truncated_input_bytes"]
        require([cp["cost"][k] for k in keys] == costs and costs[1] == queue_age,
                "actual cost and dispatch sample, no duplicate CPU estimate")
        require(request == call["context_request_id"] and config and model
                and request_digest != "0" * 64 and all(x != "0" * 64 for x in model_fields),
                "original request and model fields")
    witness(root, expected_scope, expected_objective, 1, anchors)
    metrics(root, plans, expected_scope)
    return {"cell_frames": len(payloads), "witness_frames": len(anchors),
            "cell_bytes": len(data), "all_original_child_deadlines": deadlines}


def witness(root, expected_scope, expected_objective, expected_generation, anchors):
    data = read(pathlib.Path(root) / "cell-owner/witness", 1024 * 1024)
    require(data[:8] == b"HPTNWA01" and len(data) == 112 * (len(anchors) + 1), "witness size")
    require(hashlib.sha256(data[:80]).digest() == data[80:112], "witness header checksum")
    require(data[8:40].hex() == expected_scope
            and data[40:72].hex() == expected_objective
            and int.from_bytes(data[72:80], "big") == expected_generation,
            "witness header original scope/objective/runtime-generation binding")
    previous = b"\x00" * 32
    for i, anchor in enumerate(anchors):
        record = data[112 * (i + 1):112 * (i + 2)]
        require(int.from_bytes(record[:8], "big") == i and record[8:40] == previous
                and int.from_bytes(record[40:48], "big") == i + 1 and record[48:80] == anchor
                and hashlib.sha256(record[:80]).digest() == record[80:], "independent witness chain")
        previous = anchor


def metrics(root, plans, expected_scope):
    expected = len(plans)
    data = read(pathlib.Path(root) / "cell-owner/metrics", 1024 * 1024)
    require(data[:8] == b"HNMTV001" and len(data) == 48 + 193 * 2 * expected, "two actual metric records")
    require(int.from_bytes(data[40:48], "big") == 1 and data[8:40].hex() == expected_scope, "metrics generation and original scope")
    previous, records = b"\x00" * 32, {}
    for i in range(2 * expected):
        frame = data[48 + 193 * i:48 + 193 * (i + 1)]
        body = frame[4:161]
        require(int.from_bytes(frame[:4], "big") == 157
                and hashlib.sha256(b"hepta.neuron.metrics.frame.v1\x00" + body).digest() == frame[161:]
                and int.from_bytes(body[:8], "big") == i + 1 and body[8:40] == previous,
                "metrics original chain")
        plan, execution = body[40:72], body[72:104]
        require(int.from_bytes(body[104:108], "big") == 1, "one model per plan")
        intent = hashlib.sha256(b"hepta.neuron.metrics.dispatch-intent.v1\x00" + plan).digest()
        if plan not in records:
            require(execution == intent, "first physical-dispatch intent")
            records[plan] = False
        else:
            require(records[plan] is False and execution != intent, "sole complete execution")
            records[plan] = True
        previous = frame[161:]
    require(len(records) == expected and all(records.values())
            and {key.hex() for key in records} == set(plans), "no unresolved/extra model execution or plan relabel")


def current_pair(root, invocation, identity, selection, calls, scope):
    """Two actual owner-returned views, never two copies of the final anchor."""
    root = pathlib.Path(root)
    binding = {
        "invocation_id": invocation["invocation_id"], "unit_id": invocation["unit_id"],
        "scope_id": invocation["scope_id"], "run_id": invocation["run_id"],
        "profile_sha256": invocation["profile"]["sha256"], "cell_scope_digest": scope,
        "runtime_generation": 1, "learning_generation": invocation["learning_generation"],
        "head": identity, "original_owner_root": selection["owner_root"],
    }
    ordered_fields = ("binding", "head_digest", "file_digest", "records", "encoded_bytes",
                      "witness_digest", "trust_digest")
    samples = []
    for label in ("BEFORE", "AFTER"):
        start = load(root / f"OWNER_CURRENT_{label}_BEGIN.json")
        result = load(root / f"OWNER_CURRENT_{label}_RESULT.json")
        raw = pinned(result["actual_view_bytes"], root)
        require(result["actual_view_bytes"]["path"] == str(root / f"OWNER_CURRENT_{label}.bytes"),
                "two separately written original view artifacts")
        view = json.loads(raw)
        require(set(view) == set(ordered_fields) and view == result["actual_view"],
                "all actual opaque view receipt fields")
        canonical = json.dumps({key: view[key] for key in ordered_fields},
                               separators=(",", ":"), ensure_ascii=True).encode()
        require(raw == canonical, "exact documented field-order serialization, not a registry wire format")
        require(start["binding"] == result["binding"] == binding
                and start["current_view_attempts"] == 1
                and result["status"] == "CONFIRMED_OWNER_VIEW_AND_PAYLOAD"
                and result["current_registry_view_calls"] == result["current_revalidation_calls"]
                == result["complete_head_payload_reads"] == 1
                and result["complete_head_payload_bytes"] == identity["json_bytes"]
                and result["view_internal_io_bytes_exact"] is None
                and result["reader_calls"] == result["native_calls"] == 0,
                "actual same-chunk owner sample, scope/generations/full head and explicit costs")
        require(result["original_published_anchor"] == selection["current"]
                and view["binding"] == selection["current"]["binding"]
                and view["head_digest"] == selection["current"]["head_digest"]
                and view["records"] == 3
                and all(type(view[k]) is str and len(view[k]) == 64 and view[k] != "0" * 64
                        for k in ("binding", "head_digest", "file_digest", "witness_digest", "trust_digest")),
                "actual current three-component frontier")
        snapshot = read(pathlib.Path(selection["owner_root"]) / "registries"
                        / f'{view["head_digest"]}-{view["file_digest"]}.snapshot', 8 * 1024 * 1024)
        require(len(snapshot) == view["encoded_bytes"] and sha(snapshot) == view["file_digest"],
                "actual original registry snapshot bytes")
        lines = snapshot.splitlines()
        require(lines[:3] == [b"HEPTAR01", view["binding"].encode(), b"3"] and len(lines) == 6,
                "original bounded three-record snapshot header")
        before, after = start["clock"], result["returned_clock"]
        require(invocation["clock"]["caller_monotonic_ns"] <= before["monotonic_ns"]
                <= after["monotonic_ns"] < invocation["clock"]["deadline_monotonic_ns"]
                and before["unix_ms"] <= after["unix_ms"] < invocation["clock"]["original_expires_unix_ms"],
                "actual current samples obey original monotonic/wall deadline")
        samples.append((start, result, raw))
    first = load(root / "CALL_000_BEGIN.json")
    require(samples[0][1]["returned_clock"]["monotonic_ns"] <= first["clock"]["monotonic_ns"]
            and calls[-1]["actual_terminal_clock"]["monotonic_ns"]
                <= samples[1][0]["clock"]["monotonic_ns"]
            and samples[0][2] == samples[1][2],
            "actual before/after surround the complete chunk at the same original current frontier")
    return {"original_current_view_samples": 2, "original_current_payload_reads": 2,
            "current_before_sha256": sha(samples[0][2]), "current_after_sha256": sha(samples[1][2]),
            "current_sample_basis": "two original owner API results, no copied-final-anchor inference"}


def successful(root, invocation, expected_bytes, expected_score):
    root = pathlib.Path(root)
    result = load(root / "RESULT.json")
    require(result["status"] == "SUCCEEDED" and result["native_calls"] == 0, "actual scientific terminal")
    n = len(invocation["windows"])
    require(result["reader_exact_count"] == n and result["reader_confirmed_from_complete_receipts"] == n
            and result["reader_unknown_upper_bound"] == 0 and result["unattempted"] == 0,
            "actual per-invocation count")
    require(read(root / "SELECTED_HEAD.bytes", 65536) == expected_bytes, "complete original JSON bytes")
    identity = load(root / "HEAD_IDENTITIES.json")
    doc = json.loads(expected_bytes)
    numbers = sum((doc[k] for k in ["query_q24", "key_q24", "value_q24", "local_q24"]), []) + [doc["bias_q24"]]
    require(identity["json_sha256"] == sha(expected_bytes) and identity["json_bytes"] == len(expected_bytes)
            and identity["numeric_49_i64_le_sha256"] == sha(struct.pack("<49q", *numbers))
            and identity["qk24_sha256"] == sha(struct.pack("<24q", *numbers[:24])),
            "full JSON, original semantic, numeric49 and frozen-QK24 projections stay distinct")
    if invocation["head"]["kind"] == "owner":
        original = load(root / "ORIGINAL_OWNER_READBACK.json")
        require(original["head_json_sha256"] == sha(expected_bytes)
                and original["bytes"] == len(expected_bytes)
                and original["before"] == original["after"]
                and original["source_selection"] == invocation["head"]["selection"]
                and original["reader_calls"] == 0 and original["native_calls"] == 0,
                "actual original CURRENT readback before next-scope use")
        selected = json.loads(pinned(invocation["head"]["selection"]))
        manifest = selected["manifests"][2]
        persisted = read(pathlib.Path(selected["owner_root"]) / "payloads"
                         / f'{manifest["artifact_id"]}-{manifest["bytes_digest"]}.bin', 65536)
        require(persisted == expected_bytes, "actual previous accepted payload bytes, not reserialized")
    calls, plans, scopes, deadlines = [], [], [], []
    for i, row in enumerate(result["completed_rows"]):
        require(row["index"] == i, "actual original order")
        call = json.loads(pinned(row["original_record"], root))
        require(call["status"] == "COMPLETE" and call["score_q24"] == expected_score
                and call["head"] == identity, "frozen literal pre-execution numerical expectation")
        begin = load(root / f"CALL_{i:03}_BEGIN.json")
        require(begin["index"] == i, "prepaid original begin")
        require(begin["binding"]["actual_coordinates"] == [
            {"x": 0, "y": 0, "time_micros": index * 160000} for index in range(16)],
            "actual immutable sequence carries original frozen HAR time coordinates")
        if invocation["mode"] == "owned_chunk":
            deadlines.append(window_deadline(root, invocation, begin, call, i))
            plans.append(begin["binding"]["plan_digest"])
            scopes.append(begin["binding"]["scope_digest"])
            require(call["checkpoint"]["scope"]["run"] == invocation["run_id"]
                    and call["checkpoint"]["scope"]["cell"] == identity["logical_cell_id"], "actual original run and fixed cell")
            choice = "action.read" if expected_score >= Q // 2 else "abstain"
            require(call["actual_selected_candidate"] == choice
                    and call["scorer_confidence_q32"] == expected_score << 8
                    and call["binary_prediction_from_actual_selected_candidate"] == int(choice == "action.read")
                    and call["ordinary_reservation_released"] is False, "actual label-free consumer")
        else:
            require(call["attention_pairs"] == 136, "actual causal pair count")
        calls.append(call)
    require(len(calls) == n, "all original call results")
    facts = {"reader_calls": n, "native_calls": 0, "full_head_json_sha256": sha(expected_bytes)}
    if invocation["mode"] == "owned_chunk":
        require(len(set(scopes)) == 1 and len(set(plans)) == n, "one persisted scope and distinct original plans")
        selection = load(root / "OWNER_HEAD_SELECTION.json")
        head_manifest = selection["manifests"][2]
        objective = head_manifest["objective_class_digest"]
        require(len(objective) == 64 and objective != "0" * 64
                and len(selection["manifests"]) == 3
                and all(m["objective_class_digest"] == objective for m in selection["manifests"]),
                "same original publication objective across three actual owner components")
        facts.update(journal(root, calls, invocation["windows"], deadlines,
                             plans, scopes[0], objective))
        actual = read(pathlib.Path(selection["owner_root"]) / "payloads"
                      / f'{head_manifest["artifact_id"]}-{head_manifest["bytes_digest"]}.bin', 65536)
        require(actual == expected_bytes and head_manifest["bytes_digest"] == sha(actual),
                "actual persisted original owner payload")
        facts.update(current_pair(root, invocation, identity, selection, calls, scopes[0]))
        require(result["detail"]["original_current_view_samples"] == 2
                and result["detail"]["original_current_payload_reads"] == 2,
                "original chunk reports its two actual read-only samples")
        facts["owner_selection"] = selection
    return facts


def rejected(root, returncode, diagnostics, expected_reason):
    root = pathlib.Path(root)
    require(returncode != 0, "the declared invalid input was rejected")
    require(not list(root.glob("CALL_*_BEGIN.json")), "rejection preceded all Reader/stage attempts")
    if (root / "RESULT.json").exists():
        result = load(root / "RESULT.json")
        require(result["status"] == "FAILED" and result["reader_exact_count"] == 0
                and result["native_calls"] == 0, "retained rejection facts")
        diagnostics += json.dumps(result["detail"], sort_keys=True)
    require(expected_reason and expected_reason.lower() in diagnostics.lower(),
            "the intended original guard, not an unrelated failure")
    return {"reader_calls": 0, "native_calls": 0, "model_stage_begins": 0,
            "original_guard_reason": expected_reason}
