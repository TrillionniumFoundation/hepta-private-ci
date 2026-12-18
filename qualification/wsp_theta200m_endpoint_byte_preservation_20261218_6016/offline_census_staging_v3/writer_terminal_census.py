"""Read-only evidence census. Never grants final admission or reads archive payload."""
import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import resource
import signal
import stat
import sys
import time
import traceback

TRANSPORT_SHA = "157db887d7d4f1238d5709d9a2b9f7d23fb38196a6380cee0491bb3dfec8e989"
CONTROLLER_SHA = "fa4acef45096f350b473356cef6075323c1c270cd9dcb3db1a5ef3db931dc9d3"
BOOTSTRAP_SHA = "64590224993e4a041351005e805af1a53769d1ffa39b0ecdeb0b603cf1609dbc"
RECEIVER_SHA = "d56931c16d07a016b240fadbd730d4cd3a4e9841353c7bba93915075124d100c"
ARCHIVE_SHA = "bf478a1d88c331c854cdca78c18d5915dc0b9cdbd4208f589c3277559444586a"
COPY_KEY = "wsp601614-theta-endpoint-byte-sidecars-20261218-v1"

# One immutable original copy receipt pair; this is not a generic provider adapter.
COPY_HOST = "ai395"
COPY_SESSION = "dpty-7a1c229a1c02b478b8e4f568f57683e59f11f22e4bbd531bfde725d4308465d6"
COPY_START_RECEIPT_SHA = "7b7da24e171af8872cffe57307940ef1ae82895b60174527ff7ab89f398c45dc"
COPY_END_RECEIPT_SHA = "1d094191cd1c26835cbdf01445b826c4ef11dd18869fd9fbf0920d544d512155"
COPY_START_REQUEST_SHA = "9c0f860d3f284fd919acab80f014bd22cbdbfd0405bb9b9f8acb620e8ae58255"
COPY_ORIGINAL_REQUEST_FILE_SHA = "749f8e8761d676d1c4a394a8d1cc80dd2abe789a80f57b894a6e07b5a79b188b"
COPY_BOOTSTRAP_SHA = "ff82072951c108b673c5123e6eac144337766e202c302e2b4d39e0262b4d56dd"
COPY_WORKER_SHA = "da9d226d5a8c0707a9453130101cb34881e1d0ec3023c1c664c544ee72407692"
COPY_STDOUT_SHA = "dd737246438216c58de1afe6befd7ec3ca3fd4928254eda5467580a241acbf2b"
COPY_MANIFEST_SHA = "dc39615819cb024d712da8835a94936b81166d3e9d13a48ec6ea905189b2b7b7"
COPY_MANIFEST_GZ_SHA = "15ba994b4741bd6486be6e469ac168564266bf2e3f61556c56a024cd362ac288"
COPY_SOURCE_VERSION = "66306:53255084:158747076:1797621860603143626:1797621860603143626"
COPY_OUTPUT_ROOT = "/home/qq/.local/state/hepta-research/wsp601614-theta200m-20261218-v1/archives_reproduction_v1/batched_transport_v1"
TRANSFER_ROOT = "/tmp/wsp601614-theta-archive-recovery-20261218-v2/endpoints_transfer"
SIZE, CHUNK = 158747076, 65536
MAX_FILES, MAX_TOTAL_BYTES, MAX_OUTPUT = 20000, 128 << 20, 8 << 20
TOKEN = re.compile(r"^([0-9a-f]{64})-attempt-([0-9]{4,})\.json$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def unique(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON field")
        out[k] = v
    return out


def parse(raw):
    def reject(value):
        raise ValueError("nonfinite JSON " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def identity(s):
    return {"dev": s.st_dev, "inode": s.st_ino, "bytes": s.st_size,
            "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns, "nlink": s.st_nlink}


def canonical(path):
    p = pathlib.Path(path)
    need(p.is_absolute() and p.resolve() == p, "canonical absolute metadata path")
    return p


class Reader:
    def __init__(self):
        self.files = {}
        self.directories = {}
        self.absent = set()
        self.total = 0

    def read(self, path, cap=2 << 20, expected=None):
        p = canonical(path)
        # This reader deliberately has no arbitrary binary/ZIP/partial reader.
        need(p.suffix == ".json" or p.name == "writer_terminal_census.py",
             "only JSON metadata or this script source may be opened")
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            first = os.fstat(fd)
            need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and
                 0 <= first.st_size <= cap, "bounded single-link metadata")
            need(self.total + first.st_size <= MAX_TOTAL_BYTES, "metadata byte budget")
            raw = bytearray()
            while len(raw) < first.st_size:
                block = os.read(fd, min(1 << 20, first.st_size - len(raw)))
                need(block, "complete metadata read")
                raw.extend(block)
            need(identity(first) == identity(os.fstat(fd)) ==
                 identity(os.stat(p, follow_symlinks=False)), "stable metadata read")
        finally:
            os.close(fd)
        data = bytes(raw)
        digest = sha(data)
        if expected is not None:
            need(isinstance(expected, str) and SHA_RE.fullmatch(expected) and
                 digest == expected, "whole metadata SHA " + str(p))
        record = {"path": str(p), "bytes": len(data), "sha256": digest,
                  "identity": identity(first)}
        if str(p) in self.files:
            need(self.files[str(p)] == record, "same metadata reread")
        self.files[str(p)] = record
        self.total += len(data)
        need(len(self.files) <= MAX_FILES, "metadata file budget")
        return data

    def document(self, path, cap=2 << 20, expected=None):
        return parse(self.read(path, cap, expected))

    def pin(self, spec, cap=2 << 20):
        need(set(spec) >= {"path", "bytes", "sha256"} and
             type(spec["bytes"]) is int and 0 <= spec["bytes"] <= cap,
             "bounded metadata pin")
        raw = self.read(spec["path"], cap, spec["sha256"])
        need(len(raw) == spec["bytes"], "metadata extent pin")
        return parse(raw)

    def directory(self, path):
        p = canonical(path)
        if not p.exists():
            self.absent.add(str(p))
            return {}
        s = p.lstat()
        need(stat.S_ISDIR(s.st_mode), "metadata directory")
        entries = {}
        for item in p.iterdir():
            t = item.lstat()
            need(not stat.S_ISLNK(t.st_mode), "no symlink in metadata directory")
            entries[item.name] = identity(t)
        need(len(entries) <= MAX_FILES, "bounded metadata directory")
        snap = {"path": str(p), "identity": identity(s), "entries": entries}
        if str(p) in self.directories:
            need(self.directories[str(p)] == snap, "directory changed between reads")
        self.directories[str(p)] = snap
        return entries

    def restat(self):
        drift = []
        for record in self.files.values():
            try:
                if identity(os.stat(record["path"], follow_symlinks=False)) != record["identity"]:
                    drift.append(record["path"])
            except OSError:
                drift.append(record["path"])
        for name, old in self.directories.items():
            try:
                p = pathlib.Path(name)
                now = {x.name: identity(x.lstat()) for x in p.iterdir()}
                if identity(p.lstat()) != old["identity"] or now != old["entries"]:
                    drift.append(name)
            except OSError:
                drift.append(name)
        drift.extend(p for p in self.absent if pathlib.Path(p).exists())
        return sorted(set(drift))


class Census:
    def __init__(self, args):
        self.args, self.reader = args, Reader()
        self.problems = []
        self.root = pathlib.Path(TRANSFER_ROOT)
        self.gate = self.root / "controller_input_gate_v1"
        self.receiver = self.root / "batch_transport_v1"
        self.batch_by_id = {}
        self.intent_rows = {}
        self.receiver_records = {}
        self.valid_receiver_tokens = set()
        self.valid_check_tokens = set()
        self.ingress_links = collections.defaultdict(list)

    def problem(self, category, path, detail):
        need(len(self.problems) < MAX_FILES, "bounded problem list")
        self.problems.append({"category": category, "path": str(path), "detail": detail})

    def doc_optional(self, path, cap=2 << 20):
        path = pathlib.Path(path)
        if not path.exists():
            self.reader.absent.add(str(path))
            return None
        return self.reader.document(path, cap)

    def records(self, directory, pattern, cap=2 << 20, ignore=()):
        out = {}
        for name in sorted(self.reader.directory(directory)):
            if any(name.endswith(s) for s in ignore):
                continue
            p = pathlib.Path(directory) / name
            if not pattern.fullmatch(name):
                self.problem("unexpected_metadata_name", p, "not silently ignored")
                continue
            try:
                out[name] = self.reader.document(p, cap)
            except (ValueError, OSError, TypeError) as exc:
                self.problem("unreadable_or_invalid_metadata", p, repr(exc))
        return out

    def load(self):
        r, a = self.reader, self.args
        r.read(__file__, 131072, a.source_sha256)
        self.protocol = r.document(a.protocol, 16384, TRANSPORT_SHA)
        need(self.protocol["local_transfer_root"] == TRANSFER_ROOT and
             self.protocol["source"]["sha256"] == ARCHIVE_SHA and
             self.protocol["source"]["bytes"] == SIZE, "original transfer identity")
        self.admission = r.document(a.admission, 8 << 20, a.admission_sha256)
        f = self.admission
        need(f["schema"] == "hepta.theta-controller-manifest-admission.v1" and
             f["protocol_sha256"] == TRANSPORT_SHA and
             f["gate_source_sha256"] == CONTROLLER_SHA and
             f["receiver_bootstrap_source_sha256"] == BOOTSTRAP_SHA and
             f["receiver_source_sha256"] == RECEIVER_SHA and
             f["controller_lifecycle_revision"] == 2 and
             f["source"] == self.protocol["source"], "reviewed v3 controller admission")
        need(len(f["batches"]) == 749 and len(f["files"]) == 4493,
             "749 batches and4493 admitted metadata rows")
        self.excluded = set(self.protocol["excluded_original_chunk_indices"])
        need(len(self.excluded) == 176 and f["excluded_original_chunk_indices"] ==
             self.protocol["excluded_original_chunk_indices"], "frozen176 prior chunks")
        covered = []
        for index, batch in enumerate(f["batches"]):
            need(batch["index"] == index and
                 batch["batch_id"] == sha("\n".join(batch["request"]["paths"]).encode()) and
                 batch["batch_id"] not in self.batch_by_id, "canonical unique batch")
            need(batch["request"] == {"host": "ai395", "paths": batch["request"]["paths"],
                                     "max_file_bytes": 42000, "max_response_bytes": 262144} and
                 1 <= len(batch["request"]["paths"]) <= 6 and
                 len(batch["page_paths"]) == len(batch["request"]["paths"]),
                 "unchanged request shape")
            self.batch_by_id[batch["batch_id"]] = batch
            covered.extend(batch["chunk_indices"])
        need(sorted(covered) == [i for i in range(2423) if i not in self.excluded] and
             len(set(covered)) == 2247, "batch partition of original chunks")
        self.page_by_offset = {x["source_offset"]: x for x in f["files"]}
        need(len(self.page_by_offset) == 4493, "unique frozen pages")
        prior = self.protocol["existing_accepted_binding"]
        self.old = r.pin({"path": str(pathlib.Path(a.protocol).parent / prior["path"]),
                          "bytes": prior["bytes"], "sha256": prior["sha256"]}, 131072)
        self.old_by_offset = {x["offset"]: x for x in self.old["files"]}
        need(set(self.old_by_offset) == {i * CHUNK for i in self.excluded},
             "exact original accepted index set")
        ident_path = self.root / "endpoints/PARTIAL_IDENTITY.json"
        ident = r.document(ident_path, 16384, self.protocol["local_partial_identity_sha256"])
        need(ident["size"] == SIZE, "same original partial metadata")
        # No partial open, read, hash, lock or inference from current PID is made.
        self.partial_identity_record = r.files[str(ident_path)]

    def validation(self, value, token):
        match = TOKEN.fullmatch(token)
        need(match is not None, "canonical attempt token")
        batch_id, attempt = match.group(1), int(match.group(2))
        need(attempt >= 1 and batch_id in self.batch_by_id, "known batch and positive attempt")
        batch = self.batch_by_id[batch_id]
        need(value["schema"] == "hepta.theta-controller-source-check.v1" and
             value["source_validated"] is True and
             value["protocol_sha256"] == TRANSPORT_SHA and
             value["gate_source_sha256"] == CONTROLLER_SHA and
             value["admission_sha256"] == self.args.admission_sha256 and
             value["batch_id"] == batch_id and value["batch_index"] == batch["index"] and
             value["attempt"] == attempt and value["request"] == batch["request"] and
             value["manifest_sha256"] == self.admission["manifest"]["sha256"],
             "source validation bound to this exact admission")
        need(SHA_RE.fullmatch(value["original_ingress_sha256"]) and
             SHA_RE.fullmatch(value["original_response_json_sha256"]), "source hashes")
        return batch

    def child(self, embedded, actual, path, schema, intent, intent_sha):
        if actual is None:
            need(not embedded.get("present", False), "embedded evidence absent on disk")
            return False
        need(embedded.get("present") is True and embedded.get("valid") is True and
             embedded["path"] == str(path) and embedded["value"] == actual and
             embedded["sha256"] == self.reader.files[str(path)]["sha256"] and
             embedded["bytes"] == self.reader.files[str(path)]["bytes"],
             "original embedded child evidence matches actual metadata")
        need(actual["schema"] == schema and actual["intent_sha256"] == intent_sha and
             actual["bootstrap_source_sha256"] == BOOTSTRAP_SHA and
             actual["receiver_source_sha256"] == RECEIVER_SHA and
             actual["expected_parent_pid"] == intent["expected_parent_pid"] and
             type(actual["pid"]) is int and actual["pid"] > 1,
             "child source and original launch identity")
        return True

    def receiver_attempts(self):
        self.receiver_records = self.records(self.receiver / "attempts", TOKEN)
        for name, record in self.receiver_records.items():
            try:
                m = TOKEN.fullmatch(name)
                batch_id, attempt = m.group(1), int(m.group(2))
                need(batch_id in self.batch_by_id and
                     record["batch_id"] == batch_id and record["attempt"] == attempt and
                     record["request"] == self.batch_by_id[batch_id]["request"] and
                     type(record["accepted"]) is bool, "receiver receipt identity")
                if record["accepted"]:
                    need(record["protocol_sha256"] == TRANSPORT_SHA and
                         record["completed_original_chunk_indices"] ==
                         self.batch_by_id[batch_id]["chunk_indices"] and
                         record["roundtrip_exact"] is True and
                         record["ingress_roundtrip_exact"] is True,
                         "reported successful immutable receiver receipt")
                    self.ingress_links[record["original_ingress_sha256"]].append(
                        {"kind": "receiver_receipt_claim", "attempt": name})
                self.valid_receiver_tokens.add(name)
            except (KeyError, ValueError, TypeError) as exc:
                self.problem("invalid_receiver_receipt", self.receiver / "attempts" / name, repr(exc))

    def deliveries(self):
        intents = self.records(self.gate / "delivery_intents", TOKEN, 65536)
        results = self.records(self.gate / "delivery_results", TOKEN, 65536,
                               ignore=(".argv.json", ".stdout", ".stderr"))
        entries = self.records(self.gate / "child_entries", TOKEN, 65536)
        terminals = self.records(self.gate / "child_terminals", TOKEN, 65536)
        checks = self.records(self.gate / "checks", TOKEN, 65536)
        for name, check in checks.items():
            try:
                self.validation(check, name)
                self.valid_check_tokens.add(name)
            except (KeyError, ValueError, TypeError) as exc:
                self.problem("invalid_source_check", self.gate / "checks" / name, repr(exc))
        for name in sorted(set(intents) | set(results) | set(entries) |
                           set(terminals) | set(checks) | set(self.receiver_records)):
            row = {"attempt": name, "classification": "unknown",
                   "process_exit_observed": False, "receiver_invocation_bounds": [0, 1],
                   "evidence_paths": []}
            self.intent_rows[name] = row
            for folder, records in (("delivery_intents", intents), ("delivery_results", results),
                                    ("child_entries", entries), ("child_terminals", terminals),
                                    ("checks", checks)):
                if name in records:
                    row["evidence_paths"].append(str(self.gate / folder / name))
            try:
                if name not in intents:
                    if name in results or name in entries or name in terminals or name in self.receiver_records:
                        raise ValueError("orphan receiver evidence without original intent")
                    need(name in self.valid_check_tokens, "invalid standalone source check stays unknown")
                    row["classification"] = "source_checked_no_receiver_intent_observed"
                    row["receiver_invocation_bounds"] = None
                    row["meaning"] = "No launch recorded in these files; not an absolute never-launched claim."
                    continue
                intent = intents[name]
                need(intent["schema"] == "hepta.theta-controller-receiver-intent.v2" and
                     intent["controller_source"]["sha256"] == CONTROLLER_SHA and
                     intent["bootstrap_source_sha256"] == BOOTSTRAP_SHA and
                     intent["receiver_source_sha256"] == RECEIVER_SHA,
                     "reviewed v3 launch source")
                batch = self.validation(intent["validation"], name)
                need(name in self.valid_check_tokens and checks[name] == intent["validation"],
                     "durable validated original source check")
                intent_path = self.gate / "delivery_intents" / name
                intent_sha = self.reader.files[str(intent_path)]["sha256"]
                row["intent_sha256"] = intent_sha
                if name not in results:
                    row["classification"] = ("receiver_return_recorded_exit_unobserved"
                                             if name in terminals else "launch_or_exit_unknown")
                    self.problem("unresolved_receiver_intent", intent_path,
                                 "Child terminal alone precedes process exit; PID absence is not used.")
                    continue
                result = results[name]
                need(result["schema"] == "hepta.theta-controller-receiver-delivery.v2" and
                     result["intent_sha256"] == intent_sha and
                     result["validation"] == intent["validation"] and
                     result["bootstrap_source_sha256"] == BOOTSTRAP_SHA and
                     type(result["receiver_launch_attempts"]) is int and result["receiver_launch_attempts"] == 1 and
                     type(result["process_handles_observed"]) is int and result["process_handles_observed"] in (0, 1) and
                     type(result["passed"]) is bool and type(result["lifecycle_resolved"]) is bool,
                     "original parent delivery result identity")
                bounds = result["receiver_invocation_bounds"]
                need(bounds in ([0, 0], [0, 1], [1, 1]), "bounded invocation observation")
                row["receiver_invocation_bounds"] = bounds
                resolved = (result["lifecycle_resolved"] is True and
                            result["process_handles_observed"] == 1 and
                            type(result["returncode"]) is int)
                need((result["lifecycle_resolved"] is True) == resolved, "resolved means observed handle and exit")
                row["process_exit_observed"] = resolved
                row["returncode"] = result["returncode"]
                if not resolved:
                    need(result["passed"] is False, "unknown lifecycle cannot be passed")
                    row["classification"] = "launch_or_exit_unknown"
                    self.problem("unresolved_receiver_intent", intent_path, "Original process termination remains unknown.")
                    continue
                if result["passed"] is not True:
                    row["classification"] = "terminal_failure"
                    row["same_batch_retry_forbidden"] = True
                    self.problem("known_receiver_failure_stop", self.gate / "delivery_results" / name,
                                 "Known failure blocks later attempts even if HALT is absent.")
                    continue
                need(result["status"] == "exited" and result["returncode"] == 0 and
                     result["child_error"] is None and result["postcheck_error"] is None,
                     "successful actual parent observation")
                ep, tp = self.gate / "child_entries" / name, self.gate / "child_terminals" / name
                need(self.child(result["bootstrap_entry"], entries.get(name), ep,
                                "hepta.theta-controller-child-entry.v2", intent, intent_sha) and
                     self.child(result["bootstrap_terminal"], terminals.get(name), tp,
                                "hepta.theta-controller-child-terminal.v2", intent, intent_sha),
                     "both original child records required for success")
                terminal, entry = terminals[name], entries[name]
                need(entry["pid"] == terminal["pid"] and terminal["exit_code"] == 0 and
                     type(terminal["exit_code"]) is int and
                     terminal["receiver_invocation_bounds"] == [1, 1] and
                     terminal["status"] in ("receiver_returned", "receiver_system_exit") and
                     bounds == [1, 1], "completed receiver boundary and same child")
                receipt = self.receiver_records.get(name)
                need(name in self.valid_receiver_tokens and receipt is not None and
                     receipt["accepted"] is True, "actual validated receiver receipt")
                receiver_path = self.receiver / "attempts" / name
                pin = result["receiver_receipt"]
                actual_pin = self.reader.files[str(receiver_path)]
                need(pin == {k: actual_pin[k] for k in ("path", "bytes", "sha256")} and
                     receipt["original_ingress_sha256"] == intent["validation"]["original_ingress_sha256"] and
                     receipt["original_response_json_sha256"] == intent["validation"]["original_response_json_sha256"],
                     "same input and immutable successful receipt")
                row["classification"] = "terminal_success"
                row["batch_index"] = batch["index"]
                self.ingress_links[receipt["original_ingress_sha256"]].append(
                    {"kind": "observed_successful_delivery", "attempt": name})
            except (KeyError, ValueError, TypeError) as exc:
                row["classification"] = "unknown_inconsistent_evidence"
                row["process_exit_observed"] = False
                self.problem("invalid_delivery_chain", name, repr(exc))
        self.check_records = checks
        return list(self.intent_rows.values())

    def accepted(self):
        folder = self.root / "endpoints/accepted"
        records = self.records(folder, re.compile(r"^[0-9]{9}\.json$"), 16384)
        valid = set()
        page_records = {}
        for name, record in records.items():
            try:
                offset = int(name[:-5])
                need(offset % CHUNK == 0 and 0 <= offset < SIZE and
                     record["offset"] == offset and record["bytes"] == min(CHUNK, SIZE - offset) and
                     record["version"] == self.protocol["source"]["version"],
                     "original accepted extent/version")
                if offset // CHUNK in self.excluded:
                    old = self.old_by_offset[offset]
                    actual = self.reader.files[str(folder / name)]
                    need(actual["sha256"] == old["sha256"] and actual["bytes"] == old["bytes"] and
                         record["sha256"] == old["chunk_sha256"], "original176 record unchanged")
                else:
                    need(record["transport"] == "official_read_multiple_files_base85_sidecars_v1" and
                         record["protocol_sha256"] == TRANSPORT_SHA, "new2247 provenance")
                    pages = list(range(offset, offset + record["bytes"], 32768))
                    expected = [str(self.receiver / "pages" / ("%09d.json" % p)) for p in pages]
                    need(record["page_receipts"] == expected, "original source page record paths")
                    for off, path in zip(pages, expected):
                        if path not in page_records:
                            page_records[path] = self.reader.document(path, 16384)
                        page, source = page_records[path], self.page_by_offset[off]
                        need(page["offset"] == off and page["bytes"] == source["source_bytes"] and
                             page["sha256"] == source["source_sha256"] and
                             page["text_sha256"] == source["sha256"] and
                             page["text_bytes"] == source["bytes"] and
                             page["original_chunk_sha256"] == source["original_chunk_sha256"] ==
                             record["sha256"], "page metadata agrees with original producer manifest")
                valid.add(offset // CHUNK)
            except (KeyError, ValueError, TypeError, OSError) as exc:
                self.problem("invalid_accepted_metadata", folder / name, repr(exc))
        self.reader.directory(self.receiver / "pages")
        return {"valid_metadata_records": len(valid), "old_valid": len(valid & self.excluded),
                "new_valid": len(valid - self.excluded),
                "missing_indices": [i for i in range(2423) if i not in valid],
                "all_2423_metadata_records_valid": len(valid) == 2423,
                "payload_bytes_hashed": 0,
                "meaning": "Metadata and provenance only; original final verifier must hash actual bytes."}

    def ingress_and_failures(self):
        retained = []
        for phase, root in (("controller", self.gate), ("receiver", self.receiver)):
            for name, ident in sorted(self.reader.directory(root / "ingress").items()):
                digest = name[:-5] if name.endswith(".json") else ""
                links = self.ingress_links.get(digest, [])
                retained.append({"path": str(root / "ingress" / name), "phase": phase,
                                 "stat_only": ident, "filename_sha256_claim": digest,
                                 "related_metadata": links,
                                 "classification": "retained_ingress_requires_reconciliation",
                                 "content_read": False, "process_exit_inferred": False})
                self.problem("retained_ingress", root / "ingress" / name,
                             "Stat/name only, no content validation or deletion; human must reconcile retained original.")
            # Failure metadata can never authorize replay or imply a child exited.
            for name in self.reader.directory(root / "failures"):
                self.problem("retained_failure_record", root / "failures" / name,
                             "Original failure retained for operator review; not overwritten or inferred terminal.")
            self.reader.directory(root / "ingress_dedup")
        halt = self.doc_optional(self.gate / "HALT_NEW_DATA_REQUESTS.json", 65536)
        if halt is not None:
            self.problem("HALT_present", self.gate / "HALT_NEW_DATA_REQUESTS.json",
                         "Stop marker retained; census cannot clear or bypass it.")
        old_attempts = self.reader.directory(self.root / "endpoints/attempts")
        self.old_binary_attempt_names = sorted(old_attempts)
        return {"retained_ingress": retained, "HALT": halt,
                "old_binary_attempt_files": len(old_attempts),
                "old_binary_attempt_scope": "Names/stats only. An accepted record is not proof of receiver process exit.",
                "lock_scope": "No lock acquisition, PID liveness query or claim of absence of outside writers."}

    def selection(self, evidence):
        # Outer evidence must be a small receipt, not a complete page response.
        # Successful new data reads should use controller_source_check below.
        value = self.reader.pin(evidence["pin"], 65536)
        for step in evidence.get("pointer", []):
            need(type(step) in (str, int), "explicit raw JSON selector")
            value = value[step]
        decoder = evidence.get("decode", "none")
        if decoder == "json_string":
            need(isinstance(value, str), "JSON string selector")
            value = parse(value)
        elif decoder == "mcp_single_text_json":
            need(isinstance(value, dict) and value.get("isError") is not True,
                 "successful original MCP envelope for structured terminal")
            texts = [x["text"] for x in value.get("content", []) if x.get("type") == "text"]
            need(len(texts) == 1, "one original text result")
            value = parse(texts[0])
        else:
            need(decoder == "none", "known decoding adapter")
        return value

    def known_original_copy_terminal(self, row, request, observation):
        """Interpret two pinned original receipts, without a provider or writer call."""
        need(row["kind"] == "remote_source_copy" and row["id"] == COPY_KEY and
             row.get("tool_name") == "pty_start" and
             row.get("original_host") == COPY_HOST and
             row.get("original_session_id") == COPY_SESSION,
             "one explicitly bound original copier, not an arbitrary PTY")
        req_ref, end_ref = row["request"], row["response"]
        need(req_ref.get("pointer") == ["request"] and
             req_ref.get("decode", "none") == "none" and
             req_ref["pin"]["bytes"] == 19190 and
             req_ref["pin"]["sha256"] == COPY_START_RECEIPT_SHA and
             end_ref.get("pointer", []) == [] and
             end_ref.get("decode", "none") == "none" and
             end_ref["pin"]["bytes"] == 14821 and
             end_ref["pin"]["sha256"] == COPY_END_RECEIPT_SHA,
             "raw complete receipt pair and explicit selectors")
        start = self.reader.pin(req_ref["pin"], 65536)
        need(start["schema"] == "hepta.theta-copy.same-key-reconciliation.v2" and
             start["typed_request_exactly_equal_original"] is True and
             start["original_request_file_sha256"] == COPY_ORIGINAL_REQUEST_FILE_SHA and
             encode(request) == encode(start["request"]) and
             sha(encode(request)) == COPY_START_REQUEST_SHA,
             "full same-key original typed launch request")
        need(request["host"] == COPY_HOST and request["idempotency_key"] == COPY_KEY and
             request["executable"] == "/usr/bin/python3" and
             isinstance(request["args"], list) and len(request["args"]) == 8 and
             request["args"][:3] == ["-I", "-S", "-c"] and
             sha(request["args"][3].encode("utf-8")) == COPY_BOOTSTRAP_SHA and
             request["args"][6:] == [COPY_WORKER_SHA, TRANSPORT_SHA],
             "pinned bootstrap and original code/protocol arguments")
        # Base64 source arguments are already covered by the full typed request hash.
        # They are not decoded, imported or executed by this census.
        def mcp_text(value):
            need(isinstance(value, dict) and
                 set(value) == {"content", "isError", "structuredContent"} and
                 value["isError"] is False and value["structuredContent"] is None,
                 "actual successful text-only MCP envelope, no guessed fallback")
            blocks = value["content"]
            need(isinstance(blocks, list) and len(blocks) == 1 and
                 isinstance(blocks[0], dict) and
                 set(blocks[0]) == {"type", "text"} and
                 blocks[0]["type"] == "text" and isinstance(blocks[0]["text"], str),
                 "one exact original JSON text block")
            decoded = parse(blocks[0]["text"])
            need(isinstance(decoded, dict), "original MCP object")
            return decoded
        started = mcp_text(start["response"])
        need(started["host"] == COPY_HOST and started["session_id"] == COPY_SESSION and
             started["audit_recorded"] is True and started["automatic_retry"] is False and
             started["reused"] is False and started["status"]["state"] == "running",
             "actual original start acknowledgement; reused:false is preserved")
        need(isinstance(observation, dict) and
             set(observation) == {"actual_result", "manifest_info_request",
                                  "manifest_info_response", "pty_request",
                                  "pty_response", "terminal"},
             "whole original completion record")
        read_request = observation["pty_request"]
        need(isinstance(read_request, dict) and
             set(read_request) == {"host", "session_id", "offset", "limit", "raw_bytes"} and
             read_request["host"] == COPY_HOST and read_request["session_id"] == COPY_SESSION and
             type(read_request["offset"]) is int and read_request["offset"] == 0 and
             type(read_request["limit"]) is int and read_request["limit"] == 16384 and
             read_request["raw_bytes"] is True,
             "original raw full-range read of this same session")
        settled = observation["pty_response"]
        need(isinstance(settled, dict) and set(settled) == {"status", "value"} and
             settled["status"] == "fulfilled", "actual completed PTY read response")
        terminal = mcp_text(settled["value"])
        need(encode(terminal) == encode(observation["terminal"]),
             "saved terminal mirror equals the decoded original response")
        need(terminal["host"] == COPY_HOST and terminal["session_id"] == COPY_SESSION and
             terminal["archive_path"] ==
             "/home/qq/.local/state/hepta-runtime-mac-worker/terminals/" +
             COPY_SESSION + "/output.log" and terminal["storage"] == "target_archive",
             "same session and provider archive identity")
        status, initial = terminal["status"], started["status"]
        need(isinstance(status, dict) and status["state"] == "exited" and
             type(status["exit_code"]) is int and status["exit_code"] == 0 and
             status["capture_error"] is None and status["output_complete"] is True and
             terminal["output_complete"] is True and
             terminal["truncated_before_offset"] is False and
             terminal["text_is_lossy"] is False and terminal["utf8_pending"] is False,
             "provider-observed exit and complete error-free capture")
        need(type(terminal["offset"]) is int and terminal["offset"] == 0 and
             all(type(v) is int and v == 1588 for v in
                 (terminal["next_offset"], terminal["available_end"],
                  status["bytes_seen"], status["bytes_stored"])) and
             terminal["available_end"] <= read_request["limit"],
             "complete zero-origin range, including every captured byte")
        need(isinstance(status["boot"], str) and bool(status["boot"]) and
             status["boot"] == initial["boot"] and
             type(status["created_unix_ms"]) is int and
             status["created_unix_ms"] == initial["created_unix_ms"] and
             all(type(status[k]) is int and status[k] > 0 and status[k] == initial[k]
                 for k in ("pid", "owner_pid")),
             "start/end identity metadata agrees, without a PID-liveness inference")
        # closed=false is the observed archive/session flag. It is not a running flag.
        need(status["closed"] is False and
             terminal["persistent_across_runtime_restart"] is True,
             "retain actual closed/persistence observations without reinterpreting them")
        hex_text = terminal["bytes_hex"]
        need(isinstance(hex_text, str) and len(hex_text) == 2 * 1588 and
             re.fullmatch(r"[0-9a-f]+", hex_text), "exact bounded raw stdout hex")
        stdout = bytes.fromhex(hex_text)
        need(sha(stdout) == COPY_STDOUT_SHA == terminal["chunk_sha256"] and
             isinstance(terminal["text"], str) and
             stdout.decode("utf-8", errors="strict") == terminal["text"],
             "raw/text capture identity and original complete stdout SHA")
        lines = stdout.split(b"\r\n")
        need(len(lines) == 3 and lines[-1] == b"", "two original CRLF JSON records")
        control, result = parse(lines[0]), parse(lines[1])
        need(encode(control) == encode({
            "stage": "byte_transport_control_frozen", "worker_sha256": COPY_WORKER_SHA,
            "protocol_sha256": TRANSPORT_SHA, "new_model": 0, "new_archive": 0}),
            "captured bootstrap pins and exact control declaration")
        need(encode(result) == encode(observation["actual_result"]) and
             result["passed"] is True and result["error"] is None and
             result["protocol_sha256"] == TRANSPORT_SHA and
             result["source_sha256"] == ARCHIVE_SHA and
             result["source_version_after"] == COPY_SOURCE_VERSION and
             result["complete_original_hashes_equal"] is True and
             result["original_modified"] is False and
             all(type(result[k]) is int and result[k] == 0
                 for k in ("new_model", "new_forward", "new_optimizer", "new_archive")),
             "captured copy result is the retained result, not a substitute summary")
        need(result["excluded_complete_chunks"] == 176 and
             result["copied_original_chunks"] == 2247 and result["sidecar_files"] == 4493 and
             result["sidecar_manifest"] == {
                 "path": COPY_OUTPUT_ROOT + "/MANIFEST.json", "bytes": 1749055,
                 "sha256": COPY_MANIFEST_SHA} and
             result["compressed_manifest"] == {
                 "path": COPY_OUTPUT_ROOT + "/MANIFEST.json.gz", "bytes": 513265,
                 "sha256": COPY_MANIFEST_GZ_SHA},
             "actual source-copy metadata; no sidecar or archive payload is read")
        info_request, info_settled = (observation["manifest_info_request"],
                                      observation["manifest_info_response"])
        need(info_request == {"host": COPY_HOST,
                              "path": COPY_OUTPUT_ROOT + "/MANIFEST.json.gz"} and
             isinstance(info_settled, dict) and set(info_settled) == {"status", "value"} and
             info_settled["status"] == "fulfilled",
             "original bounded manifest metadata request")
        info = mcp_text(info_settled["value"])
        need(info["path"] == info_request["path"] and info["size"] == 513265 and
             info["sha256"] == COPY_MANIFEST_GZ_SHA and
             info["version"] ==
             "66306:54600287:513265:1797630877811163015:1797630877811163015" and
             info["metadata"]["link_count"] == 1,
             "original file-info metadata agrees with captured result")
        return {
            "classification": "observed_original_copy_exit_and_complete_capture",
            "terminal_supported": True, "exit_code": 0,
            "provider_adapter": "pinned-original-copy-text-mcp.v1",
            "original_host": COPY_HOST, "original_session_id": COPY_SESSION,
            "complete_stdout_bytes": 1588, "complete_stdout_sha256": COPY_STDOUT_SHA,
            "capture_complete": True, "copy_result_passed": True,
            "reconciliation_reused_observed": False,
            "closed_observed": False, "process_identity_from_receipts_only": True,
            "manifest_metadata_matches_captured_result": True,
            "archive_or_sidecar_payloads_read": False,
            "detached_descendants_ruled_out_by_this_adapter": False,
            "evidence_scope": (
                "Only the one pinned original copier session is supported by its actual "
                "provider exit and full raw capture. Previous unknown acknowledgements "
                "and failed reads remain historical records. No global writer terminal, "
                "complete archive, stopped scheduler, or manual admission is inferred.")
        }

    def outer_ledger(self):
        ledger = self.reader.document(self.args.outer_index, 4 << 20,
                                      self.args.outer_index_sha256)
        need(ledger["schema"] == "hepta.theta-writer-terminal-census.outer-index.v1",
             "explicit outer inventory schema")
        state = ledger.get("state")
        if state != "FROZEN_KNOWN_REQUEST_INDEX":
            self.problem("outer_inventory_not_frozen", self.args.outer_index, str(state))
        rows = ledger.get("records", [])
        need(isinstance(rows, list) and len(rows) <= 4096 and
             len({x["id"] for x in rows}) == len(rows), "bounded unique outer inventory")
        answer = []
        controller_coverage = collections.defaultdict(list)
        old_reader_coverage = collections.defaultdict(list)
        for row in rows:
            result = {"id": row["id"], "kind": row["kind"], "terminal_supported": False,
                      "classification": "unknown", "evidence_scope": "not yet interpreted"}
            answer.append(result)
            try:
                need(row["kind"] in ("remote_source_copy", "local_receiver", "original_binary_reader",
                                     "transfer_controller", "read_request"), "known outer kind")
                request = self.selection(row["request"])
                need(sha(encode(request)) == row["canonical_request_sha256"],
                     "same exact request selected from original record")
                result["request_evidence"] = row["request"]["pin"]
                response_ref = row.get("response")
                if response_ref is None:
                    result["classification"] = "no_terminal_response_recorded"
                    continue
                result["response_evidence"] = response_ref["pin"]
                response = self.selection(response_ref)
                rule = row.get("terminal_rule")
                if rule == "controller_source_check":
                    need(row["kind"] == "read_request", "source check settles only a read request")
                    token = row["receiver_token"]
                    need(token in self.valid_check_tokens and response == self.check_records[token],
                         "same original immutable source check")
                    self.validation(response, token)
                    need(request == response["request"], "same official read request")
                    result.update(classification="original_response_validated_by_controller",
                                  terminal_supported=True,
                                  original_response_json_sha256=response["original_response_json_sha256"],
                                  evidence_scope="Original source-validated response was present; no raw page body is reread and no receiver/controller process exit is inferred.")
                elif rule == "original_binary_receipt":
                    need(row["kind"] == "read_request" and
                         pathlib.Path(response_ref["pin"]["path"]).parent == self.root / "endpoints/attempts" and
                         pathlib.Path(response_ref["pin"]["path"]).name in self.old_binary_attempt_names and
                         isinstance(response, dict) and response["request"] == request and
                         type(response["accepted"]) is bool, "original binary receipt metadata")
                    if response["accepted"]:
                        need(response["roundtrip_exact"] is True and
                             response["template_marker"] == "@@ORIGINAL_DATA_BASE64_FROM_PARTIAL@@" and
                             "original_response_json_template" in response,
                             "successful binary response retained as metadata template")
                    result.update(classification="original_binary_receipt_observed",
                                  terminal_supported=True, accepted=response["accepted"],
                                  evidence_scope="Returned binary-read response was recorded; not a receiver/enclosing-process termination proof.")
                elif rule == "local_exec_exit":
                    need(row["kind"] in ("local_receiver", "original_binary_reader", "transfer_controller"),
                         "local process adapter cannot settle remote copy")
                    need(isinstance(response, dict) and type(response.get("exit_code")) is int,
                         "observed local process exit code, not PID disappearance")
                    result.update(classification="observed_local_api_process_exit",
                                  terminal_supported=True, exit_code=response["exit_code"],
                                  evidence_scope="Only the process represented by this exact API request; no detached-descendant inference.")
                elif rule == "direct_read_api_return":
                    need(row["kind"] == "read_request" and
                         row["tool_name"] in ("binary_read", "read_multiple_files", "file_info", "pty_read") and
                         isinstance(response, dict) and isinstance(response.get("content"), list) and
                         type(response.get("isError")) is bool,
                         "returned direct read API record")
                    need(response["isError"] is True or row["tool_name"] in ("file_info", "pty_read"),
                         "successful data payload is not reread; use original receipt/source-check metadata")
                    # A queued background response is not a completed underlying read.
                    for block in response["content"]:
                        if block.get("type") == "text":
                            try:
                                nested = parse(block["text"])
                            except (ValueError, TypeError):
                                continue
                            need(not isinstance(nested, dict) or
                                 ("operation_id" not in nested and "async_state" not in nested),
                                 "background admission/status requires separate terminal reconciliation")
                    result.update(classification="observed_read_api_return",
                                  terminal_supported=True, api_is_error=response["isError"],
                                  evidence_scope="API request only; never proves remote source-copy or local callback process termination.")
                elif rule == "h_original_copy_complete_capture_v1":
                    result.update(self.known_original_copy_terminal(row, request, response))
                elif rule == "remote_pty_exit":
                    need(row["kind"] == "remote_source_copy" and row["id"] == COPY_KEY,
                         "one original copy identity")
                    expected_session = row.get("original_session_id")
                    need(isinstance(expected_session, str) and bool(expected_session) and
                         isinstance(response, dict) and "session_id" in response and
                         isinstance(response["session_id"], str) and bool(response["session_id"]) and
                         response["session_id"] == expected_session and
                         response.get("running") is False and
                         type(response.get("exit_code")) is int,
                         "explicit nonempty same-session PTY observation")
                    # Actual provider terminal schema is not yet qualified in this draft.
                    # Even matching proposed fields never grant terminal support here.
                    result.update(classification="unqualified_remote_pty_observation_requires_review",
                                  terminal_supported=False, exit_code=response["exit_code"],
                                  original_session_id=expected_session,
                                  evidence_scope="Proposed field observation only. Actual provider schema and original identity require independent review; no remote-copy exit is certified by this draft.")
                else:
                    result["classification"] = "uninterpreted_evidence_requires_review"
                    result["evidence_scope"] = "No unsupported provider field is guessed or treated as termination."
                result["request_evidence"] = row["request"]["pin"]
                result["response_evidence"] = response_ref["pin"]
                if result["terminal_supported"] and row["kind"] == "transfer_controller":
                    for token in row.get("covers_receiver_attempts", []):
                        need(token in self.intent_rows, "coverage names an observed original attempt")
                        controller_coverage[token].append(row["id"])
                if result["terminal_supported"] and row["kind"] == "original_binary_reader":
                    for name in row.get("covers_old_binary_attempts", []):
                        need(name in self.old_binary_attempt_names, "coverage names an existing binary attempt")
                        old_reader_coverage[name].append(row["id"])
            except (KeyError, ValueError, TypeError, OSError, IndexError) as exc:
                result["classification"] = "unknown_or_inconsistent_outer_evidence"
                result["terminal_supported"] = False
                result["error"] = repr(exc)
        if sum(row["kind"] == "remote_source_copy" for row in rows) != 1:
            self.problem("outer_copy_inventory", self.args.outer_index,
                         "Exactly the original source-copy identity must be listed.")
        attestation = ledger.get("operator_inventory_statement")
        # This statement is reported, never promoted into a machine-issued attestation.
        if not attestation:
            self.problem("operator_inventory_statement_missing", self.args.outer_index,
                         "Filesystem enumeration cannot prove all requests/writers were listed or stopped.")
        # Coverage is an explicit, inspectable operator association. It is not
        # inferred from a PID, successful file count, or file creation order.
        good_ids = {x["id"] for x in answer if x["terminal_supported"]}
        missing_controllers = [token for token in self.intent_rows
                               if not (set(controller_coverage[token]) & good_ids)]
        missing_old_readers = [name for name in self.old_binary_attempt_names
                              if not (set(old_reader_coverage[name]) & good_ids)]
        if missing_controllers or missing_old_readers:
            self.problem("outer_process_coverage_gap", self.args.outer_index,
                         "Some observed local attempts lack a terminal enclosing-process record.")
        return {"index_state": state, "records": answer,
                "operator_inventory_statement_as_supplied": attestation,
                "inventory_completeness_proven_by_census": False,
                "all_listed_terminal_observations_supported": bool(answer) and
                all(x["terminal_supported"] for x in answer),
                "unknown_ids": [x["id"] for x in answer if not x["terminal_supported"]],
                "controller_attempts_without_terminal_outer_record": sorted(missing_controllers),
                "old_binary_attempts_without_terminal_outer_record": sorted(missing_old_readers),
                "association_scope": "covers_* fields are supplied by the operator and checked against named records; causal association still requires manual review of the pinned original requests.",
                "trust_boundary": "Original records and their association in this operator-supplied index are trusted inputs, not independently discovered remote activity."}

    def run(self):
        self.load()
        self.receiver_attempts()
        deliveries = self.deliveries()
        accepted = self.accepted()
        residual = self.ingress_and_failures()
        outer = self.outer_ledger()
        batches = []
        for batch in self.admission["batches"]:
            attempts = [x for x in deliveries if x["attempt"].startswith(batch["batch_id"] + "-")]
            successes = [x for x in attempts if x["classification"] == "terminal_success"]
            unknown = [x for x in attempts if x["classification"] not in
                       ("terminal_success", "terminal_failure", "source_checked_no_receiver_intent_observed")]
            if unknown:
                state = "has_unresolved_lifecycle"
            elif any(x["classification"] == "terminal_failure" for x in attempts):
                state = "has_known_failed_delivery_stop"
            elif successes:
                state = "successful_delivery_observed"
            elif attempts:
                state = "checked_without_receiver_intent_observed"
            else:
                state = "no_delivery_records_observed"
            batches.append({"index": batch["index"], "batch_id": batch["batch_id"],
                            "classification": state, "attempts": [x["attempt"] for x in attempts]})
        drift = self.reader.restat()
        if drift:
            self.problem("metadata_snapshot_drift", "multiple", "; ".join(drift))
        counts = dict(collections.Counter(x["classification"] for x in batches))
        unknown_receivers = [x["attempt"] for x in deliveries if x["classification"] in
                             ("unknown", "unknown_inconsistent_evidence", "launch_or_exit_unknown",
                              "receiver_return_recorded_exit_unobserved")]
        return {
            "schema": "hepta.theta-writer-terminal-census.report.v1",
            "state": "READ_ONLY_WITNESS_FOR_MANUAL_REVIEW",
            "report_complete": True, "manual_admission_created": False,
            "automatic_permission_to_verify": False,
            "writer_inventory_complete": False,
            "controller_stopped_new_writes_proven": False,
            "source_sha256": self.args.source_sha256, "transport_protocol_sha256": TRANSPORT_SHA,
            "controller_source_sha256": CONTROLLER_SHA, "bootstrap_source_sha256": BOOTSTRAP_SHA,
            "admission_sha256": self.args.admission_sha256,
            "outer_index_sha256": self.args.outer_index_sha256,
            "batch_counts": counts, "batches": batches, "deliveries": deliveries,
            "unknown_receiver_attempts": unknown_receivers,
            "accepted_metadata": accepted, "retained": residual, "outer_inventory": outer,
            "problems": self.problems, "metadata_snapshot_unchanged": not drift,
            "input_file_pins": sorted(self.reader.files.values(), key=lambda x: x["path"]),
            "directory_observations": [{"path": p, "identity": x["identity"],
                                        "entry_count": len(x["entries"])}
                                       for p, x in sorted(self.reader.directories.items())],
            "metadata_bytes_read_including_repeats": self.reader.total,
            "actual_counts": {"census_runs": 1, "receiver": 0, "controller": 0,
                             "verifier": 0, "remote": 0, "model": 0, "optimizer": 0,
                             "archive_payload_bytes_read": 0, "archive_payload_hashes": 0,
                             "file_mutations": 0, "PID_liveness_queries": 0},
            "scope": "Historical known-evidence census, not a global atomic snapshot, process monitor or final admission. No PID/file-count/accepted-count shortcut is used for termination."
        }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-sha256", required=True)
    p.add_argument("--protocol", required=True)
    p.add_argument("--admission", required=True)
    p.add_argument("--admission-sha256", required=True)
    p.add_argument("--outer-index", required=True)
    p.add_argument("--outer-index-sha256", required=True)
    args = p.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    available = os.sched_getaffinity(0)
    need(available, "one existing CPU")
    os.sched_setaffinity(0, {min(available)})
    def timeout(_signum, _frame):
        raise TimeoutError("30s census alarm")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(30)
    start, cpu = time.monotonic(), time.process_time()
    report = Census(args).run()
    report["resources"] = {"CPU_seconds": time.process_time() - cpu,
                           "wall_seconds": time.monotonic() - start,
                           "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    raw = encode(report)
    need(len(raw) <= MAX_OUTPUT, "bounded report")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as exc:
        # A failed/partial census is never upgraded to an admission or a successful readback.
        failure = {"schema": "hepta.theta-writer-terminal-census.failed.v1",
                   "report_complete": False, "manual_admission_created": False,
                   "automatic_permission_to_verify": False,
                   "error": repr(exc), "traceback": traceback.format_exc()}
        sys.stdout.buffer.write(encode(failure))
        sys.stdout.buffer.flush()
        raise
