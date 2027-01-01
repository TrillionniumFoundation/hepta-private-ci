"""New bank provenance plus the unchanged finite Gram/topology arithmetic."""
from types import MappingProxyType

from h36_weight_terminal_v1.common import canonical, sha, need, digest
from h36_weight_terminal_v1.topology import build_topology, fee_clock_record
from .types import BankBinding, BankFamily, BANK_FAMILY_VERSION, BANK_PACKET, _issue
from .bank_words import decode_originals, exact_words, gram


def prepare_from_producer(sealed, mode, producer_trace, scope_raw, scope, state, m, log):
    """Private call site only: public entries themselves invoke the pinned producer."""
    def original_return():
        need(producer_trace.get("work") is m.work
             and producer_trace.get("returned") is True
             and producer_trace.get("provisional") is sealed
             and producer_trace.get("primary") is None,
             "COMPLETE_DIRECT_ORIGINAL_PRODUCER_RETURN")
        need(producer_trace["work_binding"]
             == (m.work.limit, m.work.deadline_ns, m.work.started_ns),
             "UNCHANGED_PRODUCER_WORK_CLOCK")
        return dict(mode=mode, original_bank_basis_packet=BANK_PACKET,
            producer_entry_units_before=producer_trace["entry_units_before"],
            producer_work_before=producer_trace["work_before"],
            producer_work_after=producer_trace["work_after"],
            source_call_units_after=m.work.units,
            actual_owner_read_was_inside_pinned_producer=True,
            current_call_reexecutes_models=mode.endswith("DIRECT_ACQUISITION")
                or mode == "DIRECT_ORIGINAL_ACQUISITION",
            historical_acquisition_work=(None if mode.endswith("READONLY_CLOSED_BANK")
                                         else "included in the same live caller Work"),
            restoration_does_not_reconstruct_acquisition_Work=True,
            source_file_identity="pinned producer plus external frozen RUN binding")
    source = m.step("bank_record", 32768, original_return)
    source_raw, source_key = log.record("bank.source.json", source, 131072, m)
    optimized = mode.startswith("OPTIMIZED_")
    bank, receipt = decode_originals(sealed, m, producer_trace, optimized)
    bank_cap, receipt_cap = (196608, 262144) if optimized else (262144, 524288)
    original_keys = {}
    for name, raw, cap in (
        ("bank.original.json", sealed.bank_raw, bank_cap),
        ("bank.edit.json", sealed.edit_raw, 131072),
        ("bank.receipt.json", sealed.receipt_raw, receipt_cap)):
        original_keys[name] = log.put(name, raw, cap, m)
    words, members = exact_words(bank, m)
    slot, progress, tail, epsilon = state

    def binding_document():
        frontier = receipt["observation"]["frontiers"]["controller"]
        digest(frontier["state_digest"])
        need(frontier["run_id"] == bank["run_id"]
             and frontier["process_id"] == "controller"
             and type(frontier["epoch"]) is int and frontier["epoch"] == 0
             and type(frontier["revision"]) is int and frontier["revision"] == 4,
             "ACTUAL_STOPPED_BANK_FRONTIER")
        return dict(schema=BANK_FAMILY_VERSION, family_id=scope["family_id"],
            evidence_kind=mode, source_bank_digest=receipt["bank_sha256"],
            source_receipt_digest=original_keys["bank.receipt.json"],
            source_edit_digest=receipt["edit_sha256"], source_record_digest=source_key,
            source_generation=bank["source_generation"],
            source_bank_generation=bank["bank_generation"],
            source_objective=bank["objective_digest"], source_owner_frontier=frontier,
            source_owner_phase="TERMINAL", source_owner_remaining=[0, 0, 0, 0],
            source_actual_resource_counts=bank["actual_resource_counts"],
            source_resource_profile=bank["resource_profile"],
            arithmetic_request_digest=sha(scope_raw),
            arithmetic_state=dict(slot=slot, progress=progress, tail_mode=tail),
            arithmetic_state_origin="declared model state, not the bank owner frontier",
            arithmetic_objective="original completion/fees plus 0.3 image and 0.4 speech loss",
            fee_clock_digest=scope["fee_clock_digest"], law=scope["law"],
            component_ids=["bank.component.0", "bank.component.1"],
            component_digests=members, paid=[True, True],
            paid_meaning="both outputs acquired; not a complete monetary-cost certificate",
            epsilon=[epsilon.numerator, epsilon.denominator],
            same_context_multimodal=False, physical_joint_law=None,
            future_owner_admission=None, full_monetary_fee=None,
            execution_permission="DENY_ALL")
    document = m.step("binding", 65536, binding_document)
    raw, binding_key = log.record("bank.binding.json", document, 16384, m)
    grams, denominators = [], []
    m.p["bank_gram_prefix"] = grams
    for value in words:
        matrix, denominator = gram(value, m)
        grams.append(matrix)
        denominators.append(denominator)
    nodes, ids, topology = build_topology(m)
    m.p["nodes"] = nodes
    def prepared_document():
        return dict(schema="hepta.real-is-bank-prepared-family.v1",
            binding_digest=binding_key, source_record_digest=source_key,
            bank_digest=receipt["bank_sha256"], receipt_digest=original_keys["bank.receipt.json"],
            source_generation=bank["source_generation"], component_digests=members,
            gram_numerators=grams, gram_denominators=denominators,
            topology=topology, fee_clock=fee_clock_record(),
            work_binding=(m.work.limit, m.work.deadline_ns, m.work.started_ns),
            owner_snapshot_is_historical_for_the_arithmetic_graph=True,
            acquisition_cost_in_NDU_objective=None, actual_owner_admission=None,
            full_monetary_fee=None, execution_permission="DENY_ALL")
    prepared_raw, key = log.build_record("prepared.json", prepared_document, 786432, m)
    m.p["prepared_raw"] = prepared_raw

    def finish():
        binding = BankBinding(raw, binding_key, mode, slot, progress, tail, (True, True),
            epsilon, ("bank.component.0", "bank.component.1"), members,
            bank["run_id"], document["source_owner_frontier"]["state_digest"],
            bank["objective_digest"])
        out = _issue(BankFamily, binding=binding, members=members,
            grams=tuple(grams), denominators=tuple(denominators), nodes=nodes,
            ids=MappingProxyType(ids), digest=key, work=m.work,
            work_binding=(m.work.limit, m.work.deadline_ns, m.work.started_ns),
            journal=log, words=words, bank_raw=sealed.bank_raw,
            edit_raw=sealed.edit_raw, receipt_raw=sealed.receipt_raw,
            source_record=source_raw, source_mode=mode)
        m.p["provisional"], m.p["work_after_return"] = out, m.work.snapshot()
        return out
    out = m.step("family_return", 4096, finish)
    m.p["returned"] = True
    return out
