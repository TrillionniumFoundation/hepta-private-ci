"""Frozen Cauchy workload adapters; expected features come only from Rust."""
import copy
import json
import struct

from runner_io import elapsed, save, sha, usage


def packed(words):
    return struct.pack("<" + "q" * len(words), *words)


def batches(prefix, encoder, plan, ingress):
    rows = prefix["rows"]
    if len(rows) != 64 or prefix["original_rows"] != 160 or any(set(r) != {"index", "pixels"} for r in rows):
        raise ValueError("frozen training prefix shape")
    values = [[v * ingress.GRID for v in row["pixels"]] for row in rows]
    synthetic = [[0] * 64, [ingress.Q] * 64,
                 [0 if i % 2 == 0 else ingress.Q for i in range(64)],
                 [v * ingress.GRID for v in encoder.centers[:64]]]
    result = []
    for specification in plan["batches"]:
        chosen = values[:specification["rows"]] if specification["role"] == "training" else synthetic
        if len(chosen) != specification["rows"]:
            raise ValueError("frozen batch cardinality")
        cases = [{"id": specification["name"] + "-" + str(i), "mode": "normal", "features_q24": row}
                 for i, row in enumerate(chosen)]
        result.append((specification["name"], cases))
    return result


def check_rust(document, request_raw, encoder, cases, phase, ingress):
    if document["schema"] != "hepta.research.cauchy-owner-observation.v1" or document["request_sha256"] != sha(request_raw):
        raise ValueError("Rust probe request identity")
    result = document["result"]
    if (result["status"] != "completed" or result["artifact_sha256"] != encoder.encoder_digest
            or result["encoder_digest"] != encoder.encoder_digest or result["generation"] != 2
            or result["training_input_digest"] != encoder.training_input_digest
            or result["scale_squared_q48"] != encoder.scale * ingress.FACTOR
            or result["center_word_bytes"] != 32768 or len(encoder.centers) != 4096
            or result["warmup"] != phase["warmup"] or result["repetitions"] != phase["repetitions"]):
        raise ValueError("Rust encoder/phase binding")
    rounds = phase["warmup"] + phase["repetitions"]
    records = result["records"]
    if len(records) != len(cases) * rounds:
        raise ValueError("Rust result cardinality")
    expected = None
    for iteration in range(rounds):
        current = records[iteration * len(cases):(iteration + 1) * len(cases)]
        features = []
        for case, row in zip(cases, current, strict=True):
            words = row["features_q24"]
            if (row["id"] != case["id"] or row["mode"] != "normal" or row["status"] != "encoded"
                    or row["iteration"] != iteration or row["warmup"] != (iteration < phase["warmup"])
                    or row["encoder_digest"] != encoder.encoder_digest or row["generation"] != 2
                    or row["input_digest"] != ingress.digest_vector(case["features_q24"]).hex()
                    or len(words) != 64 or row["feature_digest"] != ingress.digest_vector(words, feature=True).hex()):
                raise ValueError("Rust full feature identity")
            features.append(words)
        if expected is None:
            expected = features
        elif features != expected:
            raise ValueError("Rust repeated features changed")
    for key, count in [("total", len(cases) * rounds), ("warmup", len(cases) * phase["warmup"]),
                       ("measured", len(cases) * phase["repetitions"])]:
        cost = result["driver_cost_" + key]
        if (cost["forward_calls"], cost["distance_terms"], cost["integer_divisions"]) != (count, count * 4096, count * 64):
            raise ValueError("Rust physical Driver counter")
    return expected


def buffer_case(centers, pixels, scale, count, features=None):
    arguments = [{"bytes_hex": centers.hex()}, {"bytes_hex": pixels.hex()},
                 {"byte_length": count * 64 * 8, "fill_byte": 165}, scale, count]
    case = {"function": "encode_batch", "arguments": arguments}
    if features is not None:
        arrays = [centers, pixels, packed([word for row in features for word in row])]
        case["expected"] = {"status": "returned", "values": [0], "buffers": [
            {"argument": i, "kind": "mutbuf" if i == 2 else "readbuf",
             "byte_length": len(raw), "sha256": sha(raw)} for i, raw in enumerate(arrays)]}
    return case


def native_call(run_native_batch, artifact, signatures, exports, case, phase, output):
    before = usage()
    try:
        result = run_native_batch(artifact, signatures, [case], warmup=phase["warmup"],
            repetitions=phase["repetitions"], timeout_ms=3000, memory_bytes=268435456,
            foreign_buffer_exports=exports, capture_buffers=True)
    except BaseException as error:
        save(output, {"cost": elapsed(before), "invocation_error": repr(error)})
        raise
    costs = elapsed(before)
    save(output, {"cost": costs, "native": result})
    if not result["termination_confirmed"] or not result["started"]:
        raise ValueError("native invocation ownership incomplete")
    captured = result.get("captured_buffers", [])
    if [row["argument"] for row in captured] != [0, 1, 2]:
        raise ValueError("native snapshot cardinality")
    for index in (0, 1):
        if captured[index]["data"] != bytes.fromhex(case["arguments"][index]["bytes_hex"]):
            raise ValueError("read-only buffer changed")
    if "expected" in case:
        report = result.get("report") or {}
        if (result["status"] != "returned" or result["returncode"] != 0
                or report.get("artifact_sha256") != sha(artifact) or report.get("complete") is not True
                or report.get("measured_calls") != phase["repetitions"]
                or report.get("warmup") != phase["warmup"] or report.get("repetitions") != phase["repetitions"]
                or report.get("planned_cases") != 1 or report.get("completed_cases") != 1
                or len(report.get("observations", [])) != 1):
            raise ValueError("native positive status/cardinality")
        observation = report["observations"][0]
        if observation["mismatch"] or any(observation.get(k) != v for k, v in case["expected"].items()):
            raise ValueError("native repeated byte/value mismatch")
        for row, expected in zip(captured, case["expected"]["buffers"], strict=True):
            if len(row["data"]) != expected["byte_length"] or sha(row["data"]) != expected["sha256"]:
                raise ValueError("actual post-exit captured bytes differ")
    elif result["status"] != "trapped" or result["returncode"] != -6:
        raise ValueError("named native control did not trap")
    return result, costs


def native_controls(encoder, pixels):
    cases = []
    for name in ["pixel_above16", "center_above16", "scale_zero", "scale_above16384",
                 "short_centers", "short_pixels", "short_output", "zero_batch", "batch_above64", "late_invalid_pixel"]:
        count = 0 if name == "zero_batch" else 65 if name == "batch_above64" else 2 if name == "late_invalid_pixel" else 1
        case = buffer_case(encoder.centers, pixels * count, encoder.scale, count)
        args = case["arguments"]
        if name in {"pixel_above16", "center_above16", "late_invalid_pixel"}:
            index = 0 if name == "center_above16" else 1
            value = bytearray.fromhex(args[index]["bytes_hex"])
            value[64 if name == "late_invalid_pixel" else 0] = 17
            args[index]["bytes_hex"] = value.hex()
        elif name == "scale_zero":
            args[3] = 0
        elif name == "scale_above16384":
            args[3] = 16385
        elif name in {"short_centers", "short_pixels"}:
            args[0 if name == "short_centers" else 1]["bytes_hex"] = args[0 if name == "short_centers" else 1]["bytes_hex"][:-2]
        elif name == "short_output":
            args[2]["byte_length"] -= 1
        cases.append((name, case))
    return cases


def ingress_controls(encoder, words, plan, ingress):
    observations = []
    for name in plan["ingress_refusals"]:
        request = ingress.request(encoder, words.copy())
        if name in {"wrong_encoder", "wrong_layout", "wrong_input_digest"}:
            key = {"wrong_encoder": "encoder_digest", "wrong_layout": "layout_sha256", "wrong_input_digest": "input_digest"}[name]
            request[key] = "0" * 64
        elif name == "wrong_generation":
            request["generation"] = 3
        else:
            if name == "short_width":
                request["features_q24"].pop()
            else:
                request["features_q24"][0] = {"nongrid": 1, "negative": -ingress.GRID, "above_q": ingress.Q + ingress.GRID}[name]
            request["input_digest"] = ingress.digest_vector(request["features_q24"]).hex()
        try:
            ingress.admit_input(encoder, request)
        except ValueError as error:
            observations.append({"case": name, "status": "refused", "error": str(error), "request": request})
        else:
            raise ValueError("ingress accepted " + name)
    return observations


def artifact_controls(raw, ingress):
    result = [("noncanonical_bytes", raw + b" ")]
    for name in ["wrong_median", "center_nongrid"]:
        value = copy.deepcopy(json.loads(raw))
        if name == "wrong_median":
            value["scale_squared_q48"] += ingress.FACTOR
        else:
            value["centers"][0]["features_q24"][0] += 1
        result.append((name, json.dumps(value, separators=(",", ":")).encode()))
    return result
