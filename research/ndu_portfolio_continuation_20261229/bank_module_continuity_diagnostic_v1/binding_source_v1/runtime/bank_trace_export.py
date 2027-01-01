"""Export declared trace fields and original bytes, never a pickle of live handles."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import math
import time
import traceback
from types import MappingProxyType, TracebackType
from bank_retention_io import need, clock
from bank_trace_views import Views

DATA_MODULES = frozenset((
    "h36_bank_attained_v1.types", "real_is_output_bank_optimized_v2.contract",
    "real_is_output_bank_v1.contract", "h36_weight_terminal_v1.contract",
    "h36_weight_table_v1.contract", "h36_p256_full_graph_v1.contract",
    "h36_p256_table_graph_v1.contract", "h36_terminal_envelope_v1.contract",
    "h36_p256_fixed_family_v1.policy", "h36_p256_fixed_family_v1.numerics",
    "h36_p256_fixed_family_v1.selection", "h36_p256_fixed_family_v1.producer",
    "finite_census_interval_v2.interval_fixed", "dyadic_is_renderer_v1.render",
    "durable_state_v1.budget_types", "joint_state_v1.joint_owner"))
LIVE_FIELDS = {
    ("real_is_output_bank_optimized_v2.registry", "Registry"): (
        "request", "private", "edit", "edit_raw", "parameters", "identity",
        "objective", "generation", "profile", "resource_digest", "bindings", "guard_baseline"),
    ("real_is_output_bank_optimized_v2.private_inputs", "PrivateInputs"): (
        "root", "raw", "manifest_sha", "manifest", "parents", "configs", "file_records", "valid_count"),
    ("joint_real_forward_v1.joint_bridge", "JointForward"): (
        "binding", "control", "frontier", "failed", "pending", "history"),
    ("joint_real_forward_v1.joint_bridge", "CommittedBatch"): (
        "batch_id", "records", "controller_digest"),
}


def typename(value):
    return type(value).__module__ + "." + type(value).__name__


class Export:
    def __init__(self, retainer, failure):
        self.retainer, self.failure = retainer, failure
        self.seen, self.objects, self.nodes = {}, 0, 0
        self.kept = []  # Prevent id reuse for temporary diagnostic dictionaries.
        self.results, self.snapshots, self.emissions = {}, {}, {}
        self.omitted_live, self.codec_measurements = [], []
        self.views = Views(retainer)

    def diagnostic(self, error, tb=None):
        value = {"module": type(error).__module__, "type": type(error).__name__,
                 "message": None, "traceback": None, "diagnostic_complete": True}
        for key, function in (("message", lambda: str(error)),
                ("traceback", lambda: "".join(traceback.format_exception(
                    type(error), error, tb if tb is not None else error.__traceback__)))):
            try:
                text = function()
                need(len(text.encode("utf-8")) <= 1 << 20, "ERROR_DIAGNOSTIC_CAP")
                value[key] = text
            except BaseException as later:
                value["diagnostic_complete"] = False
                self.failure.remember("error_diagnostic_" + key, later)
        return value

    def original(self, row, label):
        need(type(row) is dict, "ORIGINAL_ROW_DICT")
        data = row.get("raw")
        if data is None:
            return {"raw_unavailable": True, "observed_fields": sorted(row)}
        declared = {key: row[key] for key in ("name", "bytes", "sha256") if key in row}
        return self.retainer.add(label, data, declared)

    def collect_existing(self, value, seen=None, depth=0):
        """Find original snapshot/outbox bytes in the producer's returned views."""
        if seen is None:
            seen = set()
        clock(self.retainer.deadline)
        need(depth <= 64 and len(seen) <= 250000, "EXISTING_VIEW_TRAVERSAL_CAP")
        if type(value) not in (dict, list, tuple):
            return
        if id(value) in seen:
            return
        seen.add(id(value))
        if type(value) is dict:
            if (type(value.get("payload")) is bytes
                    and type(value.get("process_id")) is str
                    and type(value.get("state_digest")) is str):
                key = (value["process_id"], value["state_digest"])
                if key in self.snapshots:
                    need(self.snapshots[key] == value["payload"], "SAME_STATE_ORIGINAL_BYTES")
                self.snapshots[key] = value["payload"]
            if (type(value.get("emission")) is bytes
                    and type(value.get("process_id")) is str
                    and type(value.get("operation_id")) is str):
                self.emissions[value["process_id"], value["operation_id"]] = value["emission"]
            iterable = (v for k, v in value.items() if k not in ("inputs", "registry", "bridge", "work"))
        else:
            iterable = value
        for item in iterable:
            self.collect_existing(item, seen, depth + 1)

    def payloads(self, producer):
        self.collect_existing(producer)
        actual = producer.get("actual_results", [])
        need(type(actual) is list and len(actual) <= 8, "ORIGINAL_ACTUAL_RESULTS_BOUND")
        for number, row in enumerate(actual):
            result = row.get("result")
            if result is None:
                continue
            need(type(result) is dict, "ACTUAL_RESULT_DICT")
            replacement = {k: v for k, v in result.items() if k not in ("payload", "emission")}
            self.results[id(result)] = replacement
            for field in ("payload", "emission"):
                if field not in result:
                    continue
                label = "producer.actual_results.%d.result.%s" % (number, field)
                value = result[field]
                if value is None:
                    replacement[field] = None
                    continue
                member, action = row.get("member"), row.get("action")
                original = (self.snapshots.get((member, result.get("state_digest")))
                            if field == "payload" else
                            self.emissions.get((member, "is-bank." + str(action) + ":" + str(member))))
                if original is not None:
                    replacement[field] = self.retainer.add(label, original,
                        provenance="original_owner_serialization_from_retained_view")
                    continue
                # Only the documented payload/emission domain enters the original codec.
                started, cpu = time.monotonic_ns(), time.process_time_ns()
                item = {"label": label, "invoked": False, "returned": False}
                self.codec_measurements.append(item)
                try:
                    from durable_real_forward_v1.durable_bridge import encode
                    need(self.retainer.codec_calls < 16, "RETENTION_CODEC_CALL_CAP")
                    clock(self.retainer.deadline)
                    self.retainer.codec_calls += 1
                    item["invoked"] = True
                    encoded = encode(value)
                    item["returned"] = True
                    replacement[field] = self.retainer.add(label, encoded,
                        provenance="new_retention_codec_bytes_not_original_owner_serialization")
                except BaseException as error:
                    self.failure.remember("actual_payload_retention", error)
                    replacement[field] = {"retention_missing": True, "type": typename(value)}
                finally:
                    try:
                        item.update(wall_ns=time.monotonic_ns() - started,
                                    cpu_ns=time.process_time_ns() - cpu)
                    except BaseException as error:
                        self.failure.remember("codec_clock_diagnostic", error)

    def project(self, value, label="trace", depth=0):
        clock(self.retainer.deadline)
        self.nodes += 1
        need(self.nodes <= 500000 and depth <= 64, "TRACE_PROJECTION_BOUND")
        kind = type(value)
        if value is None or kind in (bool, str, int):
            if kind is str:
                need(len(value.encode("utf-8")) <= 64 << 20, "TRACE_STRING_CAP")
            if kind is int:
                need(value.bit_length() <= 16384, "TRACE_INTEGER_CAP")
            return value
        if kind is float:
            return value if math.isfinite(value) else {"nonfinite_float_hex": value.hex()}
        if kind is bytes:
            referenced = self.views.byte_reference(value)
            return referenced if referenced is not None else self.retainer.add(label, value)
        if kind is bytearray:
            raise TypeError("unrepresented bytearray outside declared valid-prefix view")
        if kind is Fraction:
            return {"rational": [value.numerator, value.denominator]}
        if isinstance(value, BaseException):
            return self.diagnostic(value)
        if kind is TracebackType:
            return {"traceback_without_locals": "".join(traceback.format_tb(value))}
        referenced = self.views.replacement(value)
        if referenced is not None:
            return referenced
        if id(value) in self.results:
            value = self.results[id(value)]
            kind = dict
        if id(value) in self.seen:
            return {"object_ref": self.seen[id(value)]}
        self.objects += 1
        number = self.objects
        self.seen[id(value)] = number
        self.kept.append(value)
        header = {"object_id": number, "type": typename(value)}
        if kind in (dict, MappingProxyType):
            pairs = []
            for key, item in value.items():
                if key == "inputs":
                    pairs.append([key, {"not_serialized": "live call arguments; exact input files and typed request retained separately"}])
                else:
                    name = key if type(key) is str else "key"
                    pairs.append([self.project(key, label + ".key", depth + 1),
                                  self.project(item, label + "." + name, depth + 1)])
            return dict(header, items=pairs)
        if kind in (list, tuple, set, frozenset):
            sequence = value
            if kind in (set, frozenset):
                need(all(type(x) in (str, int) for x in value), "SCALAR_SET_ONLY")
                sequence = sorted(value, key=lambda x: (type(x).__name__, x))
            return dict(header, items=[self.project(x, label + ".%d" % i, depth + 1)
                                       for i, x in enumerate(sequence)])
        module, name = kind.__module__, kind.__name__
        if module == "h36_weight_terminal_v1.common" and name == "Journal":
            row = {k: getattr(value, k) for k in (
                "rows", "names", "total", "point_attempts", "cover_events", "cover_head", "pending")}
            return dict(header, fields=self.project(row, label + ".journal", depth + 1))
        if module == "h36_p256_fixed_family_v1.inherited_work" and name == "Work":
            return dict(header, fields={k: self.project(getattr(value, k), label + "." + k, depth + 1)
                for k in ("limit", "deadline_ns", "started_ns", "units", "attempted_units",
                          "calls", "expired", "by_kind", "library_observed", "secondary")})
        selected = LIVE_FIELDS.get((module, name))
        if selected is not None:
            record = {}
            for key in selected:
                if hasattr(value, key):
                    item = getattr(value, key)
                    if key == "root":
                        item = str(item)
                    record[key] = self.project(item, label + "." + key, depth + 1)
            return dict(header, declared_fields=record, live_model_handles_omitted=True)
        if is_dataclass(value) and module in DATA_MODULES:
            return dict(header, fields={f.name: self.project(getattr(value, f.name),
                label + "." + f.name, depth + 1) for f in fields(value) if f.name != "_token"})
        reason = "live_or_transient_object_not_in_declared_original_byte_domain"
        self.omitted_live.append({"label": label, "type": typename(value), "reason": reason})
        need(len(self.omitted_live) <= 4096, "OPAQUE_DIAGNOSTIC_CAP")
        if any(part in label for part in ("pending_value", "pending_original", "pending_encoded")):
            self.failure.remember("unrepresented_pending_value",
                                  TypeError("unrepresented pending type: " + typename(value)))
        return dict(header, not_serialized=reason)

    def journal(self, log, label):
        for number, row in enumerate(log.rows):
            self.original(row, label + ".rows.%d" % number)
        if log.pending is not None:
            self.original(log.pending, label + ".pending")

    def export(self, trace):
        producer = trace.get("bank_trace", {}).get("original_producer_trace", {})
        for name, parent in (("composition", trace), ("bank", trace.get("bank_trace", {}))):
            key = "composition_journal" if name == "composition" else "journal"
            if key in parent:
                try:
                    self.journal(parent[key], name)
                except BaseException as error:
                    self.failure.remember(name + "_journal", error)
        for number, row in enumerate(producer.get("originals", [])):
            try:
                self.original(row, "producer.originals.%d" % number)
            except BaseException as error:
                self.failure.remember("producer_original", error)
        for key in ("pending_original", "pending_file"):
            if producer.get(key) is not None:
                try:
                    self.original(producer[key], "producer." + key)
                except BaseException as error:
                    self.failure.remember("producer_pending", error)
        try:
            self.payloads(producer)
        except BaseException as error:
            self.failure.remember("actual_result_payloads", error)
        self.views.prepare(trace, self.failure)
        projection = self.project(trace)
        return {"schema": "hepta.bank-composition.declared-trace-export.v1",
                "trace": projection, "codec_measurements": self.codec_measurements,
                "typed_groups": self.views.groups,
                "typed_group_bytes": self.views.group_bytes,
                "referenced_existing_objects": len(self.views.objects),
                "policy_original_byte_ranges": len(self.views.byte_ranges),
                "generic_projection_nodes": self.nodes,
                "omitted_live_handles": self.omitted_live,
                "projection_is_not_a_lossless_pickle_of_the_live_trace": True,
                "original_bytes_and_owner_database_retained_separately": True,
                "Work_is_never_checked_charged_reset_or_refunded_by_export": True}
