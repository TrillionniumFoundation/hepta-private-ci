"""Narrow dispatch-only adapter. All original state/commit/fee guards remain."""
from fractions import Fraction
import json
from frozen_input_bank import canonical, hex_sha
from raw32_generation_handoff import MemoryGenerationStream
from memory_generation_live import MemoryGenerationEpisode, GenerationState, KINDS

OWNED_PLANT = "hepta.single-owned-fixed-checkpoint-generation.v1"


class _OwnedStream(MemoryGenerationStream):
    def __init__(self, epoch, *args, **kwargs):
        self._epoch = epoch
        super().__init__(*args, **kwargs)

    def _check_parameters(self, row):
        # Not an immutability proof: the finite private call graph supplies that
        # premise. The initial/final full words remain separately mandatory.
        self._epoch._metadata_guard(self)

    def _current_handoff_contract(self):
        value = json.loads(super()._current_handoff_contract())
        value.update(owned_plant=OWNED_PLANT,
                     parameter_guard="PRIVATE_CALL_GRAPH_PLUS_INITIAL_FINAL_FULL48")
        return canonical(value)

    def report(self):
        report = super().report()
        report["inherited_stream_schema"] = report.pop("schema")
        report["schema"] = OWNED_PLANT
        report["per_operation_parameter_word_scan"] = False
        report["owner_meter_additional_to_stream_fee"] = True
        report["closing_parameter_check_not_prepaid"] = True
        return report


class _OwnedEpisode(MemoryGenerationEpisode):
    # Only constructor type admission changes. tick/stop/child are inherited
    # verbatim; no alternate decoder, state-commit or STOP implementation.
    def __init__(self, streams, context_id, selector_setup_fee, selector_invoice_sha256,
                 mask_extra_fees, epoch):
        if (type(streams) is not dict or set(streams) != set(KINDS) or
                any(type(streams[k]) is not _OwnedStream or streams[k]._epoch is not epoch for k in KINDS) or
                not hex_sha(context_id) or not hex_sha(selector_invoice_sha256)):
            raise ValueError("two explicit fixed-plant streams and an independently bound context")
        if (type(selector_setup_fee) is not Fraction or selector_setup_fee < 0 or
                type(mask_extra_fees) is not tuple or len(mask_extra_fees) != 4 or
                any(type(v) is not Fraction or v < 0 for v in mask_extra_fees) or
                any(max(v.numerator.bit_length(), v.denominator.bit_length()) > 256
                    for v in (selector_setup_fee,) + mask_extra_fees)):
            raise ValueError("frozen nonnegative selector/setup and joint-mask invoice")
        views = {k: streams[k].observable() for k in KINDS}
        reports = {k: streams[k].report() for k in KINDS}
        if any(views[k]["kind"] != k or views[k]["generation_steps"] != 0 or
               views[k]["generation_budget"] != 2 for k in KINDS):
            raise ValueError("fresh generation phase; completed encoder coverage is separate")
        if (reports["image"]["parent_generation"] != reports["speech"]["parent_generation"] or
                reports["image"]["checkpoint_container_sha256"] !=
                reports["speech"]["checkpoint_container_sha256"]):
            raise ValueError("one shared original 48-tensor checkpoint for the entire episode")
        self._streams = dict(streams)
        self._context_id = context_id
        self._selector_fee = selector_setup_fee
        self._selector_invoice = selector_invoice_sha256
        self._mask_fees = mask_extra_fees
        self._state = GenerationState((), (), 2, 2)
        self._required_reads = tuple(views[k]["memory_manifest"]["required_reads"] for k in KINDS)
        self._bindings = tuple(views[k]["generation"] for k in KINDS)
        self._contract = self._contract_bytes()
        self.journal = dict(status="ACTIVE", primary_error=None, ticks=[],
                            stop_attempt=None, context_id=context_id,
                            parent_encoder_work_is_not_generation_ticks=True,
                            same_semantic_multimodal_context_established=False,
                            selector_setup_fee=selector_setup_fee,
                            selector_invoice_sha256=selector_invoice_sha256,
                            external_invoice_application_verified=False,
                            original_joint_gate_or_actor_weights_used=False,
                            target_quality_calls=0, risk_calls=0, H_calls=0,
                            parameter_updates=0,
                            initial_stream_reports=reports)


