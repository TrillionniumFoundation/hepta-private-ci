"""Original lossless MM4 graphs, new strict accounting and payload-seal ACK.

No native process/factor or new LowerTerminal object is serialized. All plain
inputs, returned words, registered old tapes, hard bytes and failure prefixes
are stored. Numerical return validation belongs after this callback.
"""
from pathlib import Path
import hashlib
import json
import re
import time
import zlib
import numpy as np
from mm4_typed import Encoder, GraphView, admitted_classes
import hl_contract as C
from hl_io import pin_bytes, read, write, json_bytes, durable_directory

LOWER_CALL = re.compile(r"^hard_lower\.[0-9a-f]{64}\.(text|numeric[123]|joint)\.(request|return|failure)$")


class RetainedView:
    def __init__(self, root, blobs):
        self.root, self.blobs = Path(root), blobs

    def raw(self, pin):
        if (type(pin) is not dict or set(pin) != {"bytes", "sha256", "compressed"}
                or type(pin["bytes"]) is not int or not 0 <= pin["bytes"] <= C.FILE_CAP
                or self.blobs.get(pin["sha256"]) != pin):
            raise ValueError("Exact bounded registered content-addressed blob")
        data, _ = read(self.root / "blobs" / (pin["sha256"] + ".zlib"), C.FILE_CAP, pin["compressed"])
        dec = zlib.decompressobj(); raw = dec.decompress(data, pin["bytes"] + 1)
        if (not dec.eof or dec.unused_data or dec.unconsumed_tail or pin_bytes(raw) != {k: pin[k] for k in ("bytes", "sha256")}):
            raise ValueError("Complete bounded compressed member EOF and original SHA")
        return raw

    def load_part(self, pin):
        saved = json.loads(self.raw(pin))
        arrays = tuple(np.frombuffer(self.raw(a["raw"]), dtype=a["dtype"]).reshape(a["shape"])
                       for a in saved["arrays"])
        return {"schema": saved["schema"], "logical_id": saved["logical_id"], "part": saved["part"],
                "nodes_jsonl": self.raw(saved["nodes_jsonl"]), "arrays": arrays,
                "byte_values": tuple(self.raw(x) for x in saved["byte_values"])}

    def graph(self, entry):
        raw, _ = read(self.root / "entries" / entry["name"], C.FILE_CAP,
                      {k: entry[k] for k in ("bytes", "sha256")})
        value = json.loads(raw)
        if value["label"] != entry["label"] or value["phase"] != entry["phase"] or value["sequence"] != entry["sequence"]:
            raise ValueError("Complete entry identity and phase")
        # JSON has no tuple type. Restore only the manifest's documented parts
        # tuple; graph-contained list/tuple tags are never coerced.
        graph = dict(value["graph"])
        if type(graph.get("parts")) is not list:
            raise ValueError("Explicit JSON graph-parts projection")
        graph["parts"] = tuple(graph["parts"])
        return value, GraphView(graph, self.load_part)


class Retention(RetainedView):
    def __init__(self, root, *, run_identity, arm, seconds=C.MATH_WALL):
        self.root = Path(root); durable_directory(self.root)
        for name in ("blobs", "entries", "seals", "comparisons"):
            durable_directory(self.root / name)
        self.blobs, self.entries, self.seals, self.comparisons = {}, [], [], []
        self.started, self.seconds = time.monotonic(), seconds
        self.raw_bytes = self.disk_bytes = 0
        self.phase, self.arm, self.run_identity = "admission", arm, run_identity
        self.closed = False; self.classes = admitted_classes()
        self.native_commands = dict.fromkeys(("HELLO", "LINEARIZE", "VJP", "QUIT"), 0)
        self.native_returns = dict(self.native_commands); self.native_terminal = None
        self.native_operations = {}; self.lower_counts = dict.fromkeys(("request", "return", "failure"), 0)
        self.terminal_returns = 0; self.last = {}

    def gate(self):
        if self.closed: raise RuntimeError("No science or captures after retention close")
        if time.monotonic() - self.started > self.seconds: raise TimeoutError("Frozen arm work deadline")
        if self.disk_bytes > C.EVIDENCE_DISK_CAP or self.raw_bytes > C.RAW_UNIQUE_CAP:
            raise ValueError("Frozen complete evidence byte caps")

    def set_phase(self, phase):
        self.gate()
        if type(phase) is not str or not re.fullmatch(r"[a-z0-9_]{1,64}", phase):
            raise ValueError("Explicit bounded phase")
        self.phase = phase

    def _write(self, name, raw, *, closing=False):
        if not closing: self.gate()
        if self.disk_bytes + len(raw) > C.EVIDENCE_DISK_CAP: raise ValueError("Pre-write total evidence ceiling")
        pin = write(self.root / name, raw)
        self.disk_bytes += len(raw)
        return pin

    def blob(self, raw):
        self.gate()
        if type(raw) is not bytes or len(raw) > C.FILE_CAP: raise ValueError("Whole bounded original blob")
        digest = hashlib.sha256(raw).hexdigest()
        if digest in self.blobs:
            if self.blobs[digest]["bytes"] != len(raw): raise ValueError("Content identity collision")
            return dict(self.blobs[digest])
        if self.raw_bytes + len(raw) > C.RAW_UNIQUE_CAP: raise ValueError("Raw unique evidence ceiling")
        compressed = zlib.compress(raw, 3)
        pin = {**pin_bytes(raw), "compressed": self._write("blobs/" + digest + ".zlib", compressed)}
        self.blobs[digest] = pin
        if self.raw(pin) != raw: raise ValueError("Exact uncompressed return readback")
        self.raw_bytes += len(raw)
        return dict(pin)

    def emit_part(self, part):
        arrays = [{"dtype": v.dtype.str, "shape": list(v.shape), "raw": self.blob(v.tobytes(order="C"))}
                  for v in part["arrays"]]
        value = {"schema": part["schema"], "logical_id": part["logical_id"], "part": part["part"],
                 "nodes_jsonl": self.blob(part["nodes_jsonl"]), "arrays": arrays,
                 "byte_values": [self.blob(v) for v in part["byte_values"]]}
        return self.blob(json_bytes(value))

    def _entry(self, label, value, compare):
        self.gate()
        if type(label) is not str or len(label) > 256 or len(self.entries) >= C.MAX_ENTRIES:
            raise ValueError("Finite complete capture count and name")
        sequence = len(self.entries) + 1
        graph = Encoder(sequence, self.emit_part, self.classes).encode(value)
        returned = {"sequence": sequence, "phase": self.phase, "label": label,
                    "run_identity": self.run_identity, "graph": graph}
        name = "%06d.json" % sequence
        pin = self._write("entries/" + name, json_bytes(returned))
        item = {"name": name, "label": label, "phase": self.phase, "sequence": sequence, **pin}
        self.entries.append(item); self.last[label] = item
        # The complete original logical return and all raw pools are durable
        # BEFORE semantic comparison, including a comparison that may fail.
        if compare:
            view = GraphView(graph, self.load_part)
            report = {"entry": item, "passed": False}
            original_error = None
            try:
                report["typed_readback"] = view.validate()
                report["compare_original"] = view.compare_original(value, self.classes)
                report["passed"] = True
            except BaseException as exc:
                report["error"] = {"type": type(exc).__name__, "message": str(exc)}
                original_error = exc
            finally:
                view.close()
            comparison_name = "comparisons/%06d.json" % sequence
            try:
                cp = self._write(comparison_name, json_bytes(report))
                self.comparisons.append({"name": comparison_name, **cp})
            except BaseException as keep_error:
                if original_error is None: raise
                original_error.add_note("comparison retention also failed: " + repr(keep_error))
            if original_error is not None: raise original_error
        return {"durable": True, "sequence": sequence, "sha256": pin["sha256"],
                "run_identity": self.run_identity, "phase_id": self.phase}

    def snapshot(self, label, value, *, compare=False):
        selected = label in ("modal.complete_hard_output_return", "complete_live_scalar_forward",
            "complete_live_pullback_return", "Direct.complete_static15_pullback")
        receipt = self._entry(label, value, compare or selected)
        if LOWER_CALL.fullmatch(label): self.lower_counts[label.rsplit(".", 1)[-1]] += 1
        if type(value) is dict and "modal_returns" in value and "terminal_definition_identity" in value:
            self.terminal_returns += 1
        if label in ("modal.complete_cohort_generation_seal", "mm4.direct.complete_cohort_generation_seal"):
            kind = "full" if label.startswith("modal.") else "direct"
            proof = self._payload_readback(value, kind, receipt)
            receipt["payload_readback"] = proof
        return receipt

    def _payload_readback(self, value, kind, seal_receipt):
        expected_bundles, expected_payloads = (48, 192) if kind == "full" else (32, 128)
        if (self.phase not in C.RELEASE_PHASES[self.arm] or value["bundles"] != expected_bundles
                or value["payloads"] != expected_payloads or value["target_reader_called"] is not False
                or type(value["rows"]) is not tuple or len(value["rows"]) != 2):
            raise ValueError("Fixed complete generation closure before target-cache consumption")
        payloads = []; evidence = []
        for row in value["rows"]:
            metadata = row["metadata"]
            refs, frames = metadata["complete_return_receipts"], metadata["frame_identities"]
            if len(refs) != len(frames): raise ValueError("All emitted bundle references")
            for reference, (key, frame) in zip(refs, frames, strict=True):
                seq = reference["sequence"]
                if (reference.get("durable") is not True or reference.get("run_identity") != self.run_identity
                        or reference.get("phase_id") != self.phase or not 1 <= seq <= len(self.entries)):
                    raise ValueError("Actual current-phase durable return")
                entry = self.entries[seq-1]
                if entry["label"] != "modal.complete_hard_output_return" or entry["sha256"] != reference["sha256"]:
                    raise ValueError("The exact original complete emitted return")
                _, view = self.graph(entry)
                try:
                    validation = view.validate()
                    actual = view.materialize()
                finally: view.close()
                if (actual["frame_identity"] != frame
                        or actual["emitted"]["observation_identity"] != metadata["packet_identity"]
                        or type(actual["emitted"]["payloads"]) is not tuple
                        or len(actual["emitted"]["payloads"]) != 4):
                    raise ValueError("Actual complete emitted words belong to this row/frame")
                recorded = []
                for mode, raw in enumerate(actual["emitted"]["payloads"]):
                    if type(raw) is not bytes or len(raw) > 32768: raise ValueError("Original hard payload domain")
                    p = {"key": key, "mode": mode, **pin_bytes(raw)}
                    recorded.append(p); payloads.append({"row_identity": row["row_identity"], **p})
                wanted = tuple(x for x in metadata["payloads"] if x["key"] == key)
                if tuple(recorded) != wanted: raise ValueError("Each saved codec payload SHA/length/key")
                evidence.append({"entry": entry, "typed": validation, "frame_identity": frame,
                                 "output_identity": actual["output_identity"], "payloads": recorded})
        if len(evidence) != expected_bundles or len(payloads) != expected_payloads:
            raise ValueError("Complete finite payload table")
        report = {"schema": "ndu.modal4.payload-readback.v1", "phase_id": self.phase, "kind": kind,
            "run_identity": self.run_identity, "bundles": expected_bundles, "payloads": expected_payloads,
            "verified": True, "seal_receipt": seal_receipt, "complete_returns": evidence,
            "payload_inventory": payloads, "new_codec_or_score_calls": 0}
        name = "seals/%02d.json" % (len(self.seals) + 1)
        pin = self._write(name, json_bytes(report)); ref = {"name": name, **pin}
        self.seals.append({"phase_id": self.phase, "kind": kind, "record": ref,
            "bundles": expected_bundles, "payloads": expected_payloads, "seal_sequence": seal_receipt["sequence"]})
        return {k: report[k] for k in ("schema", "phase_id", "kind", "bundles", "payloads", "verified")} | {"record": ref}

    def retain(self, envelope): return self.snapshot(envelope["label"], envelope["value"])
    def live(self, label, value): return self.snapshot(label, value)

    def native(self, value):
        receipt = self.snapshot("native_original", value)
        operation = value.get("operation"); self.native_operations[operation] = self.native_operations.get(operation, 0) + 1
        if operation == "native_numeric":
            target = self.native_commands if value["phase"] == "request" else self.native_returns
            target[value["command"]] += 1
        if operation == "native_worker_terminal": self.native_terminal = value
        return receipt

    def returned_reference(self, label, value):
        """The actual outer return is compared with the already saved full graph."""
        entry = self.last[label]
        _, view = self.graph(entry)
        try:
            validation = view.validate(); comparison = view.compare_original(value, self.classes)
        finally: view.close()
        answer = {"entry": entry, "validation": validation, "complete_outer_return_comparison": comparison,
                  "all_return_bytes_already_durable": True}
        self.snapshot("paired.outer.actual_return_reference", answer)
        return answer

    def counts(self):
        recorder = {}
        for e in self.entries:
            if e["label"].endswith(":request") or e["label"].endswith(":return"):
                key = e["label"].rsplit(":", 1)[-1]
                recorder.setdefault(e["phase"], {"request": 0, "return": 0})[key] += 1
        return {"logical_captures": len(self.entries), "recorder_by_phase": recorder,
            "lower_inner": dict(self.lower_counts), "terminal_returns": self.terminal_returns,
            "native_commands": dict(self.native_commands), "native_returns": dict(self.native_returns),
            "native_operations": dict(self.native_operations), "native_terminal": self.native_terminal,
            "generation_seals": tuple(self.seals), "raw_unique_bytes": self.raw_bytes,
            "evidence_disk_bytes_before_index": self.disk_bytes}

    def finish(self):
        if self.closed: raise ValueError("Retention closes once, including failed prefixes")
        self.closed = True
        result = {"schema": "ndu.mm4.hard-lower.complete-retention.v1", "run_identity": self.run_identity,
            "arm": self.arm, "entries": self.entries, "blobs": self.blobs, "counts": self.counts(),
            "comparisons": self.comparisons,
            "original_MM4_graph_encoder": True, "live_native_session_serialized": False,
            "all_graph_semantic_readback_requires_separate_reader": True}
        pin = self._write("INDEX.json", json_bytes(result), closing=True)
        return {"index": {"name": "INDEX.json", **pin}, "counts": result["counts"]}
