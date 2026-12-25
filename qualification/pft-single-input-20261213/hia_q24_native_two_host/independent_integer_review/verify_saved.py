"""Independently reconstruct saved two-host HIA observations; stdlib only.
Never imports the experiment, loads native.so, launches a process, or reruns controls.
"""
from pathlib import Path, PurePosixPath
import argparse
import collections
import hashlib
import io
import json
import struct
import sys
import tarfile
import traceback

SOURCE_COMMIT = "cf5a581817104b1ed2c8d86b0f8f9816d7a196a4"
FIXTURE_COMMIT = "b8cc0561807c4c3e4e98cadd1871edd2a89d6843"
FREEZE_SHA = "a3cd756418fdf2485d2cddfb8dfe976ec2c281ecc4d67e1a9fc310013b3d2072"
FREEZE_GIT = "ec742263c8b90f468d184a8a47cdc46c17f36fed"
NATIVE_SHA = "7757261f0ddaaf2b78c11ec26b3a44c9250436d8878c216e2bc9342f65ae9f2d"
REQUEST = "pft-hia-native-twohost-b8cc-7757261f-20261214-r1"
PRIOR_REQUEST = "pft-q24-crosshost-20261214-b8cc-r1"
NAMES = ("gate", "start", "next0", "next1", "start_alt")
Q = 2 ** 24
VALUE_BOUND = 2 ** 27
PARTIAL_BOUND = 2 ** 62
PHASE_HOST = {"left": "rog", "right": "ai395", "aggregate": "rog"}
FIXTURE_SHA = {
    "gate": "b9b009eea5bed8c444a2ef064ac2455d16b7e3f051319d96be0d2f36f58c2eda",
    "start": "b5d5287d22e4bdf02fe6edaa90209f66caef3d171cdb0960cd619c4c13594c2d",
    "next0": "e2acffb1cbed06efb3981cabfa795eb651f509d8b7dd586fefe28d4802c199ea",
    "next1": "bc83f5485c5209ef490c1ba1edb6e38f382d5cc430d5088f56cb87397ec0272a",
    "start_alt": "2882dab10eb91a3167e3bffd04da7e3dd5490a5f7de2164824297c165c84861c",
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def parse(raw):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("duplicate JSON key: " + k)
            out[k] = v
        return out
    def bad(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)

def signed_decimal(value):
    if type(value) is not str:
        raise ValueError("integer receipt is not an exact decimal string")
    n = int(value)
    if str(n) != value:
        raise ValueError("noncanonical decimal integer")
    return n

def vector_bytes(values):
    if not all(type(x) is int and -(2 ** 63) <= x < 2 ** 63 for x in values):
        raise ValueError("not an i64 vector")
    return len(values).to_bytes(8, "big") + b"".join(x.to_bytes(8, "big", signed=True) for x in values)

def buffer_bytes(values, left, right):
    return bytes([left]) * 16 + b"".join(x.to_bytes(8, "little", signed=True) for x in values) + bytes([right]) * 16

def truncate_division(n, denominator):
    # Python // on a negative numerator floors; use nonnegative division explicitly.
    magnitude = abs(n) // denominator
    return -magnitude if n < 0 else magnitude

def context_for(name, fixture, case, request=REQUEST):
    i = NAMES.index(name)
    width, actions = fixture["cols"], fixture["actions"]
    rows = actions + 2
    matrix, bias = fixture["weights"][:rows * width], fixture["weights"][rows * width:]
    cell = ("cell:" + str(i)).encode()
    encoder = hashlib.sha256(("isolated-head-" + str(i)).encode()).digest()
    encoded = (b"hepta.neuron.cell-head.v1" + len(cell).to_bytes(8, "big") + cell
               + (1).to_bytes(8, "big") + encoder + width.to_bytes(8, "big")
               + actions.to_bytes(8, "big") + (0).to_bytes(8, "big", signed=True)
               + vector_bytes(matrix) + vector_bytes(bias))
    features = fixture["cases"][case]["features"]
    body = {
        "fixture": name, "case_index": case, "fixture_sha256": FIXTURE_SHA[name],
        "source_commit": FIXTURE_COMMIT, "work_request_id": request,
        "native_request_id": "execution:" + str(i) + "-" + str(case),
        "cell_id": cell.decode(), "generation": 1, "encoder_digest": encoder.hex(),
        "head_digest": sha(encoded), "parameter_payload_sha256": fixture["sha"],
        "input_digest": sha(b"hepta.neuron.shared-encoder.input.q24.v1" + vector_bytes(features)),
        "feature_digest": sha(b"hepta.neuron.shared-encoder.feature.q24.v1" + vector_bytes(features)),
        "bias_sha256": sha(vector_bytes(bias)), "input_width": width,
        "row_count": rows, "action_width": actions,
    }
    body["request_binding_sha256"] = sha(canonical(body))
    return body

def slice_for(matrix, features, begin, end):
    return {
        "columns": [begin, end],
        "column_ids_sha256": sha(canonical(list(range(begin, end)))),
        "weight_slice_sha256": sha(vector_bytes([x for row in matrix for x in row])),
        "feature_slice_sha256": sha(vector_bytes(features)),
        "worker_bias_contribution": "none",
    }

class Verify:
    def __init__(self, root):
        self.root = root.resolve()
        self.files = {}
        self.checks = 0
        self.products = 0
        self.partials = 0
        self.max_product = 0
        self.max_prefix = 0
        self.max_total_numerator = 0
        self.rows = []

    def need(self, ok, message):
        self.checks += 1
        if not ok:
            raise ValueError(message)

    def raw(self, name):
        p = self.root / name
        rel = p.resolve().relative_to(self.root).as_posix()
        self.need(p.is_file() and not p.is_symlink(), "regular saved file: " + rel)
        b = p.read_bytes()
        identity = {"bytes": len(b), "sha256": sha(b)}
        if rel in self.files:
            self.need(self.files[rel] == identity, "saved file changed while reading: " + rel)
        self.files[rel] = identity
        return b

    def j(self, name):
        return parse(self.raw(name))

    def file_matches(self, name, expected):
        b = self.raw(name)
        self.need(len(b) == expected["bytes"] and sha(b) == expected["sha256"], "file bytes: " + name)
        if "git_sha1" in expected:
            self.need(git_blob(b) == expected["git_sha1"], "Git blob bytes: " + name)
        return b

    def sealed(self, name):
        document = self.j(name)
        self.need(set(document) == {"body", "sha256"}, "sealed shape: " + name)
        self.need(sha(canonical(document["body"])) == document["sha256"], "body digest: " + name)
        return document

    def identity(self, observed, planned):
        for key in ("system", "machine_arch", "byteorder", "machine_id_sha256",
                    "hostname_sha256", "python_executable_sha256"):
            self.need(observed[key] == planned[key], "host identity: " + key)
        self.need(observed["system"] == "Linux" and observed["machine_arch"] == "x86_64"
                  and observed["byteorder"] == "little", "saved ABI target")
        if "python_version" in observed:
            self.need(observed["python_version"] == planned["python_version"], "Python version")

    def archive(self, filename, expected, prefix, expected_names):
        raw = self.file_matches(filename, expected)
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            members = archive.getmembers()
            names = [m.name for m in members]
            self.need(len(names) == len(set(names)) and set(names) == set(expected_names), "archive exact roster: " + filename)
            for m in members:
                rel = PurePosixPath(m.name)
                self.need(m.isfile() and not rel.is_absolute() and ".." not in rel.parts, "archive regular relative file")
                self.need(archive.extractfile(m).read() == self.raw(prefix + m.name), "archive original bytes: " + m.name)
        return len(names)

    def arithmetic(self, features, weights):
        self.need(len(features) == len(weights) == 256, "partial width")
        total = 0
        for k, (x, w) in enumerate(zip(features, weights), 1):
            self.need(type(x) is int and type(w) is int and abs(x) <= VALUE_BOUND and abs(w) <= VALUE_BOUND, "Q24 input domain")
            product = x * w
            total += product
            self.need(abs(product) <= 2 ** 54 and abs(total) <= k * 2 ** 54 < 2 ** 63, "product and prefix range")
            self.max_product = max(self.max_product, abs(product))
            self.max_prefix = max(self.max_prefix, abs(total))
            self.products += 1
        self.need(abs(total) <= PARTIAL_BOUND, "complete partial range")
        self.partials += 1
        return total

    def source_and_archives(self):
        frozen_raw = self.raw("frozen_v2/freeze.json")
        self.need(sha(frozen_raw) == FREEZE_SHA and git_blob(frozen_raw) == FREEZE_GIT, "committed freeze anchor")
        freeze = parse(frozen_raw)
        self.need(freeze["schema"] == "pft-hia-native-twohost-freeze-v1" and freeze["work_request_id"] == REQUEST, "freeze scope")
        self.need(len(freeze["files"]) == 36 and freeze["scientific_execution_started"] is False, "pre-execution36 freeze")
        for name, identity in freeze["files"].items():
            self.file_matches("frozen_v2/" + name, identity)
        native = self.raw("frozen_v2/native.so")
        self.need(len(native) == 17952 and sha(native) == NATIVE_SHA, "ELF exact bytes")
        self.need(native[:7] == b"\x7fELF\x02\x01\x01"
                  and int.from_bytes(native[16:18], "little") == 3
                  and int.from_bytes(native[18:20], "little") == 62, "ELF64 little x86_64 ET_DYN header")
        plan = self.j("frozen_v2/plan.json")
        self.need(plan["source_commit"] == FIXTURE_COMMIT and plan["work_request_id"] == REQUEST
                  and plan["native_sha256"] == NATIVE_SHA, "plan identity")
        self.need(plan["expected_total_native_calls"] == 900 and plan["expected_scalar_products"] == 153600, "planned count")
        descriptor = self.j("twohost_a3cd756418fd_descriptor.json")
        self.need(descriptor["freeze_sha256"] == FREEZE_SHA, "package freeze")
        archive_members = self.archive("twohost_a3cd756418fd_full_source.tar.gz",
            descriptor["full_source_package"], "frozen_v2/", set(freeze["files"]) | {"freeze.json"})
        deploy_freeze = self.j("DEPLOYMENT_FREEZE.json")
        for name, entry in deploy_freeze["files"].items():
            self.file_matches(name, entry)
        for phase in PHASE_HOST:
            package = descriptor["package_descriptors"][phase]
            for key in ("sha256", "bytes", "git_sha1"):
                self.need(package[key] == deploy_freeze["phase_packages"][phase][key], "deployment package pin")
            archive_members += self.archive("twohost_a3cd756418fd_" + phase + ".tar.gz",
                package, "frozen_v2/", set(freeze["phase_files"][phase]) | {"freeze.json"})
        evidence_archive_descriptors = self.j("evidence/transport/archive_descriptors.json")
        original_count = 0
        self.manifests = {}
        for host in ("rog", "ai395"):
            prefix = "evidence/originals/" + host + "/"
            manifest_bytes = self.raw(prefix + "EVIDENCE_MANIFEST.json")
            manifest = parse(manifest_bytes)
            desc = evidence_archive_descriptors[host]
            self.need(sha(manifest_bytes) == desc["manifest_sha256"] and len(manifest_bytes) == desc["manifest_bytes"], "original manifest transport hash")
            self.need(manifest["complete"] is True and manifest["collection_errors"] == []
                      and manifest["scientific_jobs_restarted"] == 0
                      and manifest["scientific_freeze_sha256"] == FREEZE_SHA, "collection complete without restart")
            self.need(manifest["configured_host"] == host and desc["configured_host"] == host, "manifest host")
            for name, entry in manifest["files"].items():
                self.file_matches(prefix + name, entry)
            original_count += len(manifest["files"])
            self.archive("evidence/transport/" + host + ".original_evidence.tar.gz",
                {"sha256": desc["archive_sha256"], "bytes": desc["archive_bytes"]},
                prefix, set(manifest["files"]) | {"EVIDENCE_MANIFEST.json"})
            self.manifests[host] = manifest
        self.need(original_count == 40, "40 original files plus two manifests")
        self.freeze, self.plan, self.package_descriptor = freeze, plan, descriptor
        return {"frozen_files": 36, "source_package_members_checked": archive_members,
                "original_files": original_count, "original_manifests": 2}

    def phase_evidence(self, phase, document, receipt_path):
        host = PHASE_HOST[phase]
        prefix = "evidence/originals/" + host + "/" + phase + "/"
        body = document["body"]
        self.need(self.raw(prefix + "freeze.json") == self.raw("frozen_v2/freeze.json"), "deployed freeze")
        self.need(self.raw(prefix + "native.so") == self.raw("frozen_v2/native.so"), "deployed ELF")
        deployment = self.j(prefix + "DEPLOYMENT.json")
        self.need(deployment["phase"] == phase and deployment["configured_host"] == host
                  and deployment["completed"] is True and deployment["native_calls"] == 0, "deployment scope")
        self.identity(deployment["identity"], self.plan["hosts"][host])
        package = self.package_descriptor["package_descriptors"][phase]
        self.need(deployment["package_sha256"] == package["sha256"] and deployment["package_bytes"] == package["bytes"], "actual deployed package bytes")
        expected_files = set(self.freeze["phase_files"][phase]) | {"freeze.json"}
        self.need(set(deployment["files"]) == expected_files, "deployed exact phase roster")
        for name, entry in deployment["files"].items():
            reference = self.raw("frozen_v2/" + name)
            self.need(entry["bytes"] == len(reference) and entry["sha256"] == sha(reference), "deployed scientific source")
        post = self.manifests[host]["post_run_frozen_file_checks"][phase]
        self.need(post["freeze_matches"] is True and post["freeze_sha256"] == FREEZE_SHA, "post-run freeze")
        self.need(set(post["files"]) == set(self.freeze["phase_files"][phase]), "post-run source roster")
        for name, item in post["files"].items():
            fixed = self.freeze["files"][name]
            self.need(item["matches"] is True and item["bytes"] == fixed["bytes"]
                      and item["sha256"] == fixed["sha256"], "post-run source unchanged")
        collected = prefix + "run/collected/"
        case = collected + phase + "/"
        stdout = self.raw(case + "stdout.bin")
        stderr = self.raw(case + "stderr.bin")
        self.need(stderr == b"" and stdout.endswith(b"\n"), "complete native stream")
        lines = [parse(line) for line in stdout.splitlines()]
        self.need(len(lines) == 301 and lines[:-1] == body["observations"], "all300 native observations equal receipt")
        summary = lines[-1]
        self.need(summary["kind"] == ("aggregate_summary" if phase == "aggregate" else "worker_summary")
                  and summary["phase"] == phase and summary["passed"] is True, "stream summary")
        receipt_bytes = self.raw(receipt_path)
        self.need(summary["receipt"] == {"bytes": len(receipt_bytes), "sha256": sha(receipt_bytes)}, "stream receipt file hash")
        self.need(summary["freeze_sha256"] == FREEZE_SHA and summary["native_sha256"] == NATIVE_SHA
                  and summary["expected_native_calls"] == summary["observed_native_calls"] == 300, "stream provenance")
        result = self.j(case + "result.json")
        intent = self.j(case + "intent.json")
        started = self.j(case + "started.json")
        self.need(result["argv"] == intent["argv"] and result["case_id"] == intent["case_id"] == phase, "child identity")
        self.need(result["passed"] is True and result["returncode"] == 0 and result["terminal_observed"] is True
                  and result["partial_output"] is False and result["timed_out"] is False
                  and result["control_error"] is None and result["termination"] is None
                  and result["automatic_retry"] is False, "child terminal success")
        self.need(result["validation"]["receipt_sha256"] == sha(receipt_bytes)
                  and result["validation"]["receipt_bytes"] == len(receipt_bytes)
                  and result["validation"]["native_execution_claim_complete"] is True
                  and result["validation"]["observed_native_call_records"] == 300, "collector validation identity")
        for stream, raw in (("stdout", stdout), ("stderr", stderr)):
            self.need(result[stream]["bytes"] == len(raw) and result[stream]["sha256"] == sha(raw), "collector stream hash")
        campaign = self.j(collected + "campaign.json")
        self.need(campaign["case_count"] == 1 and campaign["cases"] == [result]
                  and campaign["all_expected_outcomes"] is True and campaign["automatic_retry"] is False, "single child campaign")
        journal_raw = self.raw(collected + "journal.jsonl")
        self.need(campaign["journal"]["sha256"] == sha(journal_raw)
                  and campaign["journal"]["bytes"] == len(journal_raw), "journal hash")
        journal = [parse(row) for row in journal_raw.splitlines()]
        self.need(journal == [
            {"case_id": phase, "event": "intent"},
            {"case_id": phase, "event": "started", "pid": started["pid"]},
            {"case_id": phase, "event": "result", "passed": True, "result_sha256": sha(self.raw(case + "result.json"))}
        ], "journal exact event order")
        self.need(type(started["pid"]) is int and started["pid"] > 0, "positive child PID")
        driver = self.j(prefix + "run/driver_summary.json")
        self.need(driver == post["driver_summary"] and driver["all_passed"] is True
                  and driver["total_native_calls"] == driver["observed_native_call_records"] == 300
                  and driver["native_execution_claim_complete"] is True and driver["parse_errors"] == []
                  and driver["cannot_exclude_unlogged_native_call"] is False
                  and driver["automatic_retry"] is False, "driver complete saved accounting")
        for stream in ("stdout", "stderr"):
            self.need(driver[stream] == result[stream], "driver stream receipt")
        operator = "evidence/operator/science_" + phase
        launch = self.j(operator + ".launch.json")
        status = self.j(operator + ".status.json")
        metadata = self.j(operator + ".read_metadata.json")
        job = launch["response"]["job"]
        self.need(launch["host"] == launch["arguments"]["host"] == job["host"] == host
                  and job["id"] == status["job_id"] == metadata["job_id"], "configured operator host and durable job")
        expected_key = self.plan["operator_idempotency_key_template"].format(freeze_first12=FREEZE_SHA[:12], phase=phase)
        self.need(job["idempotency_key"] == launch["arguments"]["idempotency_key"] == expected_key
                  and launch["response"]["reused"] is False and job["launch_state"] == "launched", "single original launch binding")
        self.need(status["state"] == "succeeded" and status["exit_code"] == 0
                  and status["output_complete"] is True and status["output_durable"] is True
                  and status["terminal_publication_confirmed"] is True
                  and status["timed_out"] is False and status["cancelled"] is False, "authoritative saved job terminal")
        base = self.plan["deployment_directory_template"].format(freeze_first12=FREEZE_SHA[:12], phase=phase)
        argv = result["argv"]
        self.need(argv[:3] == ["/usr/bin/python3", "-B", base + ("/aggregate.py" if phase == "aggregate" else "/worker.py")], "frozen child entrypoint")
        self.need(argv[argv.index("--root")+1] == base and argv[argv.index("--freeze-sha256")+1] == FREEZE_SHA, "child source root/freeze")
        for stream in ("stdout", "stderr"):
            raw = self.raw(operator + "." + stream + ".bin")
            info = metadata[stream]
            self.need(info["sha256"] == sha(raw) and info["returned_bytes"] == info["size"] == len(raw)
                      and info["offset"] == 0 and info["next_offset"] == len(raw) and info["eof"] is True, "operator complete raw stream")
            self.need(status["log_bytes"][stream]["seen"] == status["log_bytes"][stream]["stored"] == len(raw)
                      and status["log_truncated"][stream] is False, "operator untruncated stream")
            if stream == "stdout":
                self.need(parse(raw) == driver, "operator stdout equals original driver receipt")
            else:
                self.need(raw == b"", "operator stderr")
        return {"phase": phase, "host": host, "job_id": job["id"], "child_pid": started["pid"],
                "native_observations": 300, "stdout_sha256": sha(stdout),
                "collector_elapsed_seconds": result["elapsed_seconds"], "receipt_sha256": sha(receipt_bytes)}

    def worker_header(self, side, receipt):
        host = PHASE_HOST[side]
        body = receipt["body"]
        columns = [0, 256] if side == "left" else [256, 512]
        self.need(body["artifact_kind"] == "hia-native-q24-partial-receipt-v1"
                  and body["source_commit"] == FIXTURE_COMMIT and body["work_request_id"] == REQUEST
                  and body["configured_host"] == host and body["side"] == side
                  and body["columns"] == columns and body["generation"] == 1, "worker scope")
        self.need(body["freeze_sha256"] == FREEZE_SHA and body["native_sha256"] == NATIVE_SHA, "worker native identity")
        self.identity(body["identity"], self.plan["hosts"][host])
        for key, name in (("worker_source_sha256", "worker.py"), ("native_bridge_source_sha256", "native_bridge.py"),
                          ("bindings_source_sha256", "bindings.py"), ("plan_sha256", "plan.json"),
                          ("input_sha256", "input_" + side + ".json")):
            self.need(body[key] == self.freeze["files"][name]["sha256"], "worker source/data pin")
        self.need(len(body["cases"]) == 20 and len(body["observations"]) == 300
                  and body["expected_native_calls"] == body["observed_native_calls"] == 300
                  and body["scalar_products_executed"] == 76800, "worker counts")
        for name in ("oracle_in_worker_input", "worker_reads_oracle", "bias_values_in_worker_input",
                     "python_mac_executed", "new_model_forward", "production_owner_invoked", "independent_operator_claim"):
            self.need(body[name] is False, "worker scope flag: " + name)
        self.need(body["bias_applications"] == body["truncations"] == 0, "no per-shard bias/truncation")
        self.need(body["ctypes_call_ns_total"] == sum(o["ctypes_call_ns"] for o in body["observations"]), "worker FFI total")

    def observation(self, obs, case_id, row, x, w, value):
        self.need(obs["kind"] == "native_partial" and obs["case_id"] == case_id
                  and type(obs["row"]) is int and obs["row"] == row, "partial observation order")
        self.need(obs["n"] == 256 and obs["input_bytes"] == [2048, 2048]
                  and obs["output_bytes"] == 8, "borrowed ABI extents")
        raw_return = signed_decimal(obs["raw_return"])
        self.need(raw_return == 0 and obs["abi_status"] == (raw_return >> 32) == 0
                  and obs["core_status"] == (raw_return & (2 ** 32 - 1)) == 0, "two-layer ABI/Core status")
        self.need(signed_decimal(obs["actual"]) == value, "independent exact partial")
        self.need(obs["x_before_sha256"] == obs["x_after_sha256"] == sha(buffer_bytes(x, 0x51, 0x52))
                  and obs["w_before_sha256"] == obs["w_after_sha256"] == sha(buffer_bytes(w, 0x61, 0x62)),
                  "both full borrowed inputs and canary bytes")
        expected_before = bytes([0x71]) * 16 + bytes([0xA5]) * 8 + bytes([0x72]) * 16
        expected_after = buffer_bytes([value], 0x71, 0x72)
        self.need(bytes.fromhex(obs["output_before_hex"]) == expected_before
                  and bytes.fromhex(obs["output_after_hex"]) == expected_after, "all40 output bytes")
        self.need(all(obs[k] is True for k in ("input_bytes_unchanged", "output_canaries_unchanged",
                                              "output_contract", "actual_in_domain")), "recorded buffer flags")
        self.need(type(obs["ctypes_call_ns"]) is int and obs["ctypes_call_ns"] >= 0, "partial call duration")

    def reconstruct_all(self):
        paths = {
            "left": "evidence/originals/rog/left/run/receipt_left.json",
            "right": "evidence/originals/ai395/right/run/receipt_right.json",
            "aggregate": "evidence/originals/rog/aggregate/run/aggregate.json",
        }
        documents = {k: self.sealed(v) for k, v in paths.items()}
        self.documents, self.receipt_paths = documents, paths
        phase_results = []
        for phase in ("left", "right", "aggregate"):
            phase_results.append(self.phase_evidence(phase, documents[phase], paths[phase]))
        self.need(len({p["job_id"] for p in phase_results}) == 3, "three distinct original durable jobs")
        workers = {s: documents[s]["body"] for s in ("left", "right")}
        inputs = {s: self.j("frozen_v2/input_" + s + ".json") for s in workers}
        for side in workers:
            self.worker_header(side, documents[side])
            data = inputs[side]
            self.need(set(data) == {"schema", "columns", "configured_host", "heads", "side", "work_request_id"},
                      "worker input excludes numerical oracle and biases")
            self.need(data["schema"] == "pft-native-partial-input-v1" and data["side"] == side
                      and data["configured_host"] == PHASE_HOST[side] and data["columns"] == workers[side]["columns"]
                      and data["work_request_id"] == REQUEST, "side input provenance")
            self.need([h["name"] for h in data["heads"]] == list(NAMES), "five heads in source order")
        machine_ids = [workers[s]["identity"]["machine_id_sha256"] for s in workers]
        hostname_ids = [workers[s]["identity"]["hostname_sha256"] for s in workers]
        self.need(len(set(machine_ids)) == len(set(hostname_ids)) == 2, "distinct bound host identity hashes")
        aggregate = documents["aggregate"]["body"]
        self.need(aggregate["artifact_kind"] == "hia-native-q24-twohost-aggregation-v1"
                  and aggregate["source_commit"] == FIXTURE_COMMIT and aggregate["work_request_id"] == REQUEST
                  and aggregate["freeze_sha256"] == FREEZE_SHA and aggregate["native_sha256"] == NATIVE_SHA
                  and aggregate["configured_host"] == "rog", "aggregate identity")
        self.identity(aggregate["identity"], self.plan["hosts"]["rog"])
        self.need(aggregate["worker_machine_id_sha256"] == machine_ids, "aggregate host witness")
        for side in workers:
            self.need(aggregate["receipt_body_sha256"][side] == documents[side]["sha256"]
                      and aggregate["received_receipt_file_sha256"][side] == sha(self.raw(paths[side])), "aggregate consumed original receipt")
        self.need(len(aggregate["observations"]) == aggregate["observed_native_finalize_calls"]
                  == aggregate["expected_native_finalize_calls"] == 300, "300 finalizers")
        self.need(aggregate["bias_applications_per_score"] == aggregate["truncations_per_score"] == 1, "one bias and truncation")
        for key in ("new_model_forward", "production_owner_invoked", "independent_operators",
                    "byzantine_proof", "worker_partial_recomputed_by_coordinator", "python_mac_executed"):
            self.need(aggregate[key] is False, "aggregate scope flag: " + key)
        coordinator = self.j("frozen_v2/coordinator.json")
        self.need(coordinator["source_commit"] == FIXTURE_COMMIT and coordinator["work_request_id"] == REQUEST
                  and len(coordinator["cases"]) == 20, "coordinator fixed source")
        archived = self.j("frozen_v2/prior/archived_cases.json")
        archived_map = {(r["fixture"], r["case_index"], r["row"]): r for r in archived}
        self.need(len(archived) == len(archived_map) == 300, "prior raw archive roster")
        prior = {s: self.sealed("frozen_v2/prior/receipt_" + s + ".json") for s in workers}
        position = 0
        flat_row = 0
        action_count = 0
        total_ffi = 0
        for head_index, name in enumerate(NAMES):
            fixture_bytes = self.raw("frozen_v2/fixtures/" + name + ".json")
            self.need(sha(fixture_bytes) == FIXTURE_SHA[name], "full b8 fixture bytes")
            fixture = parse(fixture_bytes)
            width = fixture["cols"]
            nrows = fixture["actions"] + 2
            self.need(width == 512 and fixture["scale"] == 1 and len(fixture["cases"]) == 4
                      and len(fixture["weights"]) == nrows * 513, "full fixture dimensions")
            matrix = [fixture["weights"][r * width:(r + 1) * width] for r in range(nrows)]
            bias = fixture["weights"][nrows * width:]
            self.need(len(bias) == nrows and all(type(v) is int and abs(v) <= VALUE_BOUND for v in bias), "tail bias layout/domain")
            for side, begin in (("left", 0), ("right", 256)):
                head = inputs[side]["heads"][head_index]
                self.need(set(head) == {"name", "weights", "cases"}
                          and head["weights"] == [row[begin:begin + 256] for row in matrix]
                          and len(head["cases"]) == 4, "full-fixture to per-side weight equality")
            for case_index, case in enumerate(fixture["cases"]):
                case_id = name + ":" + str(case_index)
                self.need(len(case["features"]) == 512 and len(case["expected"]) == fixture["actions"], "full input/target length")
                ctx = context_for(name, fixture, case_index)
                expected = coordinator["cases"][position]
                self.need(expected["context"] == ctx and expected["bias"] == bias, "coordinator context and true tail bias")
                partial_values = {}
                for side, begin in (("left", 0), ("right", 256)):
                    end = begin + 256
                    x = case["features"][begin:end]
                    wrows = [row[begin:end] for row in matrix]
                    item = inputs[side]["heads"][head_index]["cases"][case_index]
                    self.need(set(item) == {"case_index", "context", "features", "slice"}
                              and item["case_index"] == case_index and item["features"] == x
                              and item["context"] == ctx, "full fixture to side input and context equality")
                    slice_binding = slice_for(wrows, x, begin, end)
                    self.need(item["slice"] == expected["slices"][side] == slice_binding, "independent column/vector slice digests")
                    received = workers[side]["cases"][position]
                    self.need(received["context"] == ctx and received["slice"] == slice_binding, "worker CellHead/request/feature/bias bindings")
                    buffers = {"x": sha(buffer_bytes(x, 0x51, 0x52)),
                               "w": [sha(buffer_bytes(w, 0x61, 0x62)) for w in wrows]}
                    self.need(expected["buffer_sha256"][side] == buffers, "coordinator input allocation digests")
                    values = [self.arithmetic(x, w) for w in wrows]
                    self.need(received["raw_sums"] == expected["expected_raw"][side] == [str(v) for v in values], "all partial values independent of saved oracle")
                    old_case = prior[side]["body"]["cases"][position]
                    self.need(old_case["raw_sums"] == received["raw_sums"] and old_case["slice"] == slice_binding
                              and old_case["context"] == context_for(name, fixture, case_index, PRIOR_REQUEST), "original Python partial and context comparison")
                    for row, value in enumerate(values):
                        obs = workers[side]["observations"][flat_row + row]
                        self.observation(obs, case_id, row, x, wrows[row], value)
                        total_ffi += obs["ctypes_call_ns"]
                    partial_values[side] = values
                for row in range(nrows):
                    left, right = partial_values["left"][row], partial_values["right"][row]
                    numerator = left + right + bias[row] * Q
                    value = truncate_division(numerator, Q)
                    self.max_total_numerator = max(self.max_total_numerator, abs(numerator))
                    self.need(abs(value) <= 2 ** 39 + VALUE_BOUND, "wide finalizer range")
                    obs = aggregate["observations"][flat_row + row]
                    self.need(obs["kind"] == "native_finalize" and obs["case_id"] == case_id
                              and obs["row"] == row and obs["arguments"] == list(map(str, (left, right, bias[row]))), "actual finalizer inputs")
                    self.need(signed_decimal(obs["actual"]) == signed_decimal(obs["expected"]) == value
                              and expected["expected_scores"][row] == str(value)
                              and obs["passed"] is True, "single truncation exact finalizer")
                    is_action = row < fixture["actions"]
                    target = case["expected"][row] if is_action else 0
                    self.need(value == target and obs["is_action"] is is_action, "original action oracle / auxiliary zero")
                    self.need(type(obs["ctypes_call_ns"]) is int and obs["ctypes_call_ns"] >= 0, "finalizer timer")
                    total_ffi += obs["ctypes_call_ns"]
                    old = archived_map[(name, case_index, row)]
                    self.need([int(v) for v in old["raw_partials"]] == [left, right]
                              and old["bias"] == bias[row] and int(old["score"]) == value, "published single-host archive also agrees")
                    self.rows.append({"case_id": case_id, "row": row, "left": str(left), "right": str(right),
                                      "bias": str(bias[row]), "numerator": str(numerator), "final": str(value)})
                    action_count += int(is_action)
                position += 1
                flat_row += nrows
        self.need(position == 20 and flat_row == 300 and self.partials == 600 and self.products == 153600, "exact recomputed denominator")
        self.need(action_count == aggregate["action_scores_compared"] == 260
                  and aggregate["auxiliary_scores_compared"] == 40 and aggregate["saved_raw_partials_compared"] == 600, "action/auxiliary counts")
        self.need(aggregate["ctypes_finalize_ns_total"] == sum(r["ctypes_call_ns"] for r in aggregate["observations"]), "finalizer FFI sum")
        self.need(total_ffi == sum(workers[s]["ctypes_call_ns_total"] for s in workers) + aggregate["ctypes_finalize_ns_total"], "all900 FFI durations")
        self.need(aggregate["all_passed"] is True, "reported success consistent")
        return {"phases": phase_results, "products_recomputed": self.products, "partials_recomputed": self.partials,
                "finalizers_recomputed": 300, "observations_checked": 900, "action_scores": 260, "auxiliary_scores": 40,
                "maximum_abs_product": str(self.max_product), "maximum_abs_partial_prefix": str(self.max_prefix),
                "maximum_abs_wide_numerator": str(self.max_total_numerator), "ctypes_recorded_ns_total": total_ffi,
                "arithmetic_rows_sha256": sha(canonical(self.rows)), "distinct_machine_ids": machine_ids,
                "scope": "unbounded integer cache reconstruction, not new native execution"}

    def preserved_controls_and_failures(self):
        saved = self.documents["aggregate"]["body"]["negative_controls"]
        expected = [
            ("wrong_version_resealed", "SOURCE_VERSION"),
            ("wrong_request_resealed", "WORK_REQUEST"),
            ("wrong_freeze_resealed", "RECEIPT_FREEZE"),
            ("wrong_elf_resealed", "RECEIPT_NATIVE_IMAGE"),
            ("wrong_columns_resealed", "HOST_PARTITION"),
            ("wrong_worker_source_resealed", "RECEIPT_SOURCE:worker.py"),
            ("wrong_head_resealed", "CASE_BINDING"),
            ("wrong_feature_resealed", "CASE_BINDING"),
            ("worker_bias_resealed", "SLICE_BINDING"),
            ("duplicate_partition", "PARTITION_COVERAGE"),
            ("missing_partition", "PARTITION_COUNT"),
            ("hidden_raw_bias_resealed", "SAVED_RAW_ORACLE"),
            ("wrong_coordinator_bias", "COORDINATOR_BIAS_DIGEST"),
        ]
        self.need(len(saved) == 13, "saved logical control denominator")
        for record, (name, reason) in zip(saved, expected):
            self.need(record == {
                "case": name, "reason": reason, "rejected": True, "native_calls": 0,
                "uses_saved_fixture_oracle": name == "hidden_raw_bias_resealed",
                "scope": "logical mutated-receipt replay; not an adversarial remote node",
            }, "preserved refusal record: " + name)
        history = self.j("frozen_v2/PREPARATION_HISTORY.json")
        self.need(history["library_loader_attempted"] is True and history["Q24_entrypoint_calls"] == 0
                  and history["scientific_worker_jobs_started"] == 0, "preparation import failure scope")
        self.need(b"PyInit_native" in self.raw("frozen_v2/history/preparation_v1/stderr.bin"), "original preparation error retained")
        preflight = self.j("frozen_v2/preflight_records.json")
        failed_writes = []
        successful_probes = []
        for host in ("rog", "ai395"):
            for kind in ("default_storage", "runtime"):
                old = preflight[host][kind]
                observation = parse(old["stdout"])
                self.need(observation["host"] == host and observation["candidate_loaded"] is False
                          and observation["native_calls"] == 0, "historical storage-only preflight")
                self.need(old["status"]["job_id"] == old["job_id"] == old["launch"]["id"], "preflight original identity")
                if kind == "default_storage":
                    self.need(len(observation["storage_probes"]) == 2, "two original storage failures")
                    for p in observation["storage_probes"]:
                        self.need(p["error"]["errno"] == 122, "preserved EDQUOT")
                        failed_writes.append({"host": host, "base": p["base"], "errno": p["error"]["errno"], "job_id": old["job_id"]})
                else:
                    p = observation["storage_probes"][0]
                    self.need(len(observation["storage_probes"]) == 1 and p["written_bytes"] == 4096
                              and p["readback_equal"] is True and p["noexec"] is False, "later own-runtime storage preflight")
                    self.need(old["job_id"] == self.plan["hosts"][host]["storage_preflight_job_id"], "planned successful locator preflight")
                    successful_probes.append({"host": host, "job_id": old["job_id"]})
        return {"logical_refusal_records_checked": saved, "logical_controls_rerun": 0,
                "preparation_loader_failure_preserved": True, "preparation_Q24_calls": 0,
                "EDQUOT_write_failures_preserved": failed_writes,
                "later_storage_probes": successful_probes}

    def transport(self):
        right = self.raw(self.receipt_paths["right"])
        incoming = self.raw("evidence/originals/rog/aggregate/incoming_receipt_right.json")
        self.need(incoming == right, "transferred right receipt exact original bytes")
        raw_log = self.raw("evidence/transport/RPC_LOG.json")
        log = parse(raw_log)["records"]
        summary = self.j("evidence/transport/SUMMARY.json")
        self.need([r["index"] for r in log] == list(range(47)), "full public RPC projection roster")
        by_operation = collections.defaultdict(lambda: {"calls": 0, "elapsed_ms_sum": 0})
        failed = []
        read_bytes = written_bytes = 0
        right_offset = 0
        right_version = None
        right_chunks = []
        right_write = []
        archive_offsets = {"rog": 0, "ai395": 0}
        archive_versions = {}
        for row in log:
            self.need(row["elapsed_ms"] == row["ended_unix_ms"] - row["started_unix_ms"] >= 0, "controller duration identity")
            stats = by_operation[row["operation"]]
            stats["calls"] += 1
            stats["elapsed_ms_sum"] += row["elapsed_ms"]
            response = row["response"]
            if "error_code" in response:
                failed.append({"index": row["index"], "host": row["host"], "operation": row["operation"], "response": response})
                continue
            if row["operation"] == "binary_read":
                args = row["arguments"]
                size = response["returned_bytes"]
                offset = response["offset"]
                self.need(args["offset"] == offset and response["next_offset"] == offset + size, "binary read interval")
                path = args["path"]
                if "expected_version" in args:
                    self.need(args["expected_version"] == response["version"], "version-pinned read")
                else:
                    self.need(offset == 0 and path.endswith("/original_evidence.tar.gz"), "first archive chunk establishes version")
                if path.endswith("/receipt_right.json"):
                    raw = right
                    self.need(row["host"] == "ai395" and offset == right_offset, "right chunks monotone no replacement")
                    if right_version is None:
                        right_version = response["version"]
                    self.need(response["version"] == right_version, "one immutable right version")
                    right_offset += size
                    right_chunks.append({"index": row["index"], "offset": offset, "bytes": size,
                                         "sha256": response["chunk_sha256"], "version": response["version"]})
                else:
                    host = row["host"]
                    self.need(path.endswith("/original_evidence.tar.gz") and host in archive_offsets, "known original archive read")
                    raw = self.raw("evidence/transport/" + host + ".original_evidence.tar.gz")
                    self.need(offset == archive_offsets[host], "archive chunk continuation")
                    if offset == 0:
                        archive_versions[host] = response["version"]
                    self.need(response["version"] == archive_versions[host], "one immutable original archive version")
                    archive_offsets[host] += size
                    self.need(self.raw("evidence/transport/" + host + ".part" + str(offset)) == raw[offset:offset + size], "retained archive chunk bytes")
                self.need(response["size"] == len(raw) and sha(raw[offset:offset + size]) == response["chunk_sha256"], "read chunk independently hashed")
                self.need(response["eof"] is (offset + size == len(raw)), "read EOF")
                read_bytes += size
            elif row["operation"] == "binary_write":
                written_bytes += response["written"]
                self.need(response["written"] == response["size"], "complete reported upload")
                if row["path"].endswith("/incoming_receipt_right.json"):
                    right_write.append(row)
                    self.need(row["host"] == "rog" and row["source_host"] == "ai395"
                              and row["expected_version"] == "absent" and row["source_version"] == right_version, "actual right-to-left transfer binding")
                    self.need(row["logical_payload_bytes"] == response["written"] == len(right)
                              and row["source_sha256"] == response["sha256"] == sha(right), "actual transfer payload SHA")
            elif row["operation"] == "shell_start" and row.get("phase") in PHASE_HOST:
                if row.get("scope", "").startswith("single frozen scientific") or "native aggregate" in row.get("scope", ""):
                    self.need(row["response"]["reused"] is False, "no science relaunch")
        self.need(right_offset == len(right) and len(right_chunks) == 6 and len(right_write) == 1, "complete six-chunk original receipt transfer")
        for host, count in archive_offsets.items():
            self.need(count == len(self.raw("evidence/transport/" + host + ".original_evidence.tar.gz")), "complete archive transport")
        self.need(dict(by_operation) == summary["by_operation"], "all RPC timing/count totals")
        self.need(read_bytes == summary["confirmed_binary_file_payload_bytes_read"]
                  and written_bytes == summary["confirmed_binary_file_payload_bytes_written"]
                  and read_bytes + written_bytes == summary["confirmed_binary_file_payload_bytes_total"], "confirmed logical payload accounting")
        self.need(summary["actual_ai395_receipt_bytes_transferred_to_rog"] == len(right)
                  and summary["actual_ai395_receipt_sha256"] == sha(right), "summary actual right receipt")
        self.need([x["index"] for x in failed] == [23, 28, 41], "three retained failed read-only observations")
        self.need([x["index"] for x in summary["failed_read_only_observations"]] == [23, 28, 41], "failure summary denominator")
        self.need(summary["scientific_job_count"] == 3 and summary["scientific_relaunches"] == 0
                  and summary["confirmed_scientific_calls"] == summary["expected_scientific_calls"] == 900
                  and summary["unknown_scientific_jobs"] == [], "transport science count separate from errors")
        self.need(summary["source_release_commit"] == SOURCE_COMMIT, "published source anchor")
        aggregate_launch = self.j("evidence/operator/science_aggregate.launch.json")
        self.need(right_chunks[-1]["index"] < right_write[0]["index"]
                  and right_write[0]["ended_unix_ms"] <= aggregate_launch["started_unix_ms"], "controller transfer precedes aggregate launch")
        agg_intent = self.j("evidence/originals/rog/aggregate/run/collected/aggregate/intent.json")["argv"]
        for side in ("left", "right"):
            self.need(agg_intent[agg_intent.index("--expected-" + side + "-sha256") + 1]
                      == sha(self.raw(self.receipt_paths[side])), "aggregate CLI consumed original file digest")
        # All eight saved outer jobs: hashes and statuses, without invoking the runtime.
        outer_jobs = []
        for path in sorted((self.root / "evidence/operator").glob("*.launch.json")):
            stem = path.name[:-len(".launch.json")]
            prefix = "evidence/operator/" + stem
            launch = self.j(prefix + ".launch.json")
            status = self.j(prefix + ".status.json")
            metadata = self.j(prefix + ".read_metadata.json")
            job = launch["response"]["job"]
            self.need(job["id"] == status["job_id"] == metadata["job_id"]
                      and job["host"] == launch["host"], "outer durable host/job binding")
            self.need(status["state"] == "succeeded" and status["exit_code"] == 0
                      and status["output_complete"] is True and status["output_durable"] is True, "outer terminal receipt")
            for stream in ("stdout", "stderr"):
                b = self.raw(prefix + "." + stream + ".bin")
                m = metadata[stream]
                self.need(m["sha256"] == sha(b) and m["returned_bytes"] == m["size"] == len(b)
                          and m["eof"] is True, "outer full stream SHA")
            outer_jobs.append({"name": stem, "host": job["host"], "job_id": job["id"]})
        self.need(len(outer_jobs) == len({j["job_id"] for j in outer_jobs}) == 8, "eight original deployment/science/collection jobs")
        return {"incoming_right_bytes": len(right), "incoming_right_sha256": sha(right),
                "right_read_chunks": right_chunks, "right_write_index": right_write[0]["index"],
                "right_read_version": right_version, "RPC_projection_sha256": sha(raw_log),
                "confirmed_binary_payload_bytes_read": read_bytes, "confirmed_binary_payload_bytes_written": written_bytes,
                "failed_read_only_observations_preserved": failed, "outer_original_jobs": outer_jobs,
                "private_full_trace_bytes_recomputed": False,
                "physical_wire_bytes_or_network_bandwidth_inferred": False}

    def finish(self):
        for name, before in list(self.files.items()):
            raw = (self.root / name).read_bytes()
            self.need({"bytes": len(raw), "sha256": sha(raw)} == before, "all inputs unchanged after verification")
        self.need(not any(n in sys.modules for n in ("ctypes", "numpy", "torch", "native_bridge", "bindings", "worker", "aggregate")),
                  "no experimental/native/numerical library imported")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    verify = Verify(args.root)
    result = {
        "schema": "pft-hia-twohost-independent-unbounded-integer-review-v1",
        "reviewer": "inverse_fbsde_theory",
        "source_commit": SOURCE_COMMIT, "freeze_sha256": FREEZE_SHA, "freeze_git_blob": FREEZE_GIT,
        "new_native_executions": 0, "new_model_forwards": 0, "new_distributed_jobs": 0,
        "new_logical_control_replays": 0, "all_checks_passed": False,
        "verifier_sha256": sha(Path(__file__).read_bytes()),
        "method": "stdlib reads plus unbounded integer arithmetic; no producer modules imported",
    }
    failure = None
    try:
        result["source_and_originals"] = verify.source_and_archives()
        result["reconstruction"] = verify.reconstruct_all()
        result["preserved_history"] = verify.preserved_controls_and_failures()
        result["transport"] = verify.transport()
        verify.finish()
        result["all_checks_passed"] = True
    except BaseException as exc:
        failure = exc
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    result["assertion_count"] = verify.checks
    result["files_read"] = verify.files
    result["file_count"] = len(verify.files)
    result["limitations"] = [
        "Finite saved observations and trusted host/process receipts, not a whole-domain machine-code proof or Byzantine execution proof.",
        "Distinct configured host and machine identity hashes are operational evidence; no independent-operator or hardware attestation claim.",
        "The verifier checks saved canaries and allocation digests, not live memory provenance or asynchronous ownership.",
        "The13 original logical refusals are preserved and inspected, not rerun; hidden-raw-bias detection used a known fixture oracle.",
        "Parameter-payload SHA labels are bound through the frozen full fixtures and recomputed CellHead encoding; no independent upstream parameter-file serialization claim.",
        "Private connector trace commitments cannot be recomputed from the redacted public projection; successful public payload chunks and transferred bytes are checked.",
        "Recorded ctypes times include FFI; no training speedup, network bandwidth, new model inference, or full decentralized training conclusion.",
    ]
    raw = (json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with (args.output_dir / "verification.json").open("xb") as output:
        output.write(raw)
    if failure is None:
        rows = (json.dumps(verify.rows, indent=2, ensure_ascii=False) + "\n").encode()
        with (args.output_dir / "arithmetic_rows.json").open("xb") as output:
            output.write(rows)
    print(json.dumps({k: result[k] for k in ("all_checks_passed", "assertion_count", "file_count",
                                             "new_native_executions", "new_model_forwards")}))
    if failure is not None:
        print(json.dumps(result["error"]), file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
