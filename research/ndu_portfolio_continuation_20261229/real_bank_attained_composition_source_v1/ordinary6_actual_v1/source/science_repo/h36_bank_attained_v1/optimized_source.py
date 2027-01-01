"""Genuine optimized acquisition/read, then an immutable arithmetic bank family."""
from h36_weight_terminal_v1.common import digest, need
from .bank_source import _start
from .bank_family import prepare_from_producer
from .guards import remember


def acquire_optimized_bank_family(owner, request, scope_raw, *,
                                  expected_scope_digest, work, trace):
    m = None
    try:
        m, log, scope, state = _start(work, trace, (owner, request, scope_raw),
                                      scope_raw, expected_scope_digest)
        local = {}
        trace["original_producer_trace"] = local
        trace["producer_mode"] = "OPTIMIZED_DIRECT_ACQUISITION"
        def acquire():
            from real_is_output_bank_optimized_v2.controller import acquire_bank
            return acquire_bank(owner, request, work=work, trace=local)
        sealed = m.step("bank_record", 4096, acquire)
        trace["local_sealed_return"] = sealed
        return prepare_from_producer(sealed, trace["producer_mode"], local,
                                     scope_raw, scope, state, m, log)
    except BaseException as error:
        if m is not None:
            remember(m, error)
        raise


def read_optimized_bank_family(owner, run_id, scope_raw, *, expected_scope_digest,
        expected_bank_digest, expected_objective, expected_source_generation,
        owner_bytes_cap, work, trace):
    m = None
    try:
        m, log, scope, state = _start(work, trace,
            (owner, run_id, scope_raw, expected_bank_digest, expected_objective,
             expected_source_generation, owner_bytes_cap), scope_raw, expected_scope_digest)
        m.step("binding", 4096, lambda: (
            digest(expected_bank_digest), digest(expected_objective),
            digest(expected_source_generation)))
        local = {}
        trace["original_producer_trace"] = local
        trace["producer_mode"] = "OPTIMIZED_READONLY_CLOSED_BANK"
        def read():
            from real_is_output_bank_optimized_v2.owner_readback import read_sealed_bank
            return read_sealed_bank(owner, run_id, expected_objective=expected_objective,
                expected_source_generation=expected_source_generation,
                owner_bytes_cap=owner_bytes_cap, work=work, trace=local)
        sealed = m.step("bank_record", 4096, read)
        trace["local_sealed_return"] = sealed
        m.step("binding", 4096, lambda: need(
            local["validated_receipt_document"]["bank_sha256"] == expected_bank_digest,
            "EXACT_OPTIMIZED_EXPECTED_BANK"))
        return prepare_from_producer(sealed, trace["producer_mode"], local,
                                     scope_raw, scope, state, m, log)
    except BaseException as error:
        if m is not None:
            remember(m, error)
        raise
