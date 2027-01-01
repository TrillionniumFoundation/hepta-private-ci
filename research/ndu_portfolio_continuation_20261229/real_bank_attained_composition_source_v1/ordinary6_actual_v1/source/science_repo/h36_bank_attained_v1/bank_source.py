"""Public real-bank routes; never accept a hand-built SealedBank or owner flag."""
from h36_weight_terminal_v1.common import Meter, Journal, need, digest
from h36_weight_terminal_v1.topology import check_profile
from .bank_scope import parse_scope
from .bank_family import prepare_from_producer
from .guards import remember


def _start(work, trace, inputs, scope_raw, expected_scope_digest):
    m = Meter(work, trace, inputs)
    try:
        log = Journal(work)
        trace["journal"] = log
        scope, state = parse_scope(scope_raw, expected_scope_digest, m)
        m.step("profile", 65536, check_profile)
        log.put("bank.arithmetic-request.json", scope_raw, 16384, m)
        return m, log, scope, state
    except BaseException as error:
        remember(m, error)
        raise


def acquire_bank_family(owner, request, scope_raw, *, expected_scope_digest, work, trace):
    """One actual original acquisition, then conditional arithmetic on its return."""
    m = None
    try:
        m, log, scope, state = _start(work, trace, (owner, request, scope_raw),
                                      scope_raw, expected_scope_digest)
        local = {}
        trace["original_producer_trace"] = local
        trace["producer_mode"] = "DIRECT_ORIGINAL_ACQUISITION"
        def acquire():
            from real_is_output_bank_v1.controller import acquire_bank
            return acquire_bank(owner, request, work=work, trace=local)
        sealed = m.step("bank_record", 4096, acquire)
        trace["local_sealed_return"] = sealed
        return prepare_from_producer(sealed, trace["producer_mode"], local,
                                     scope_raw, scope, state, m, log)
    except BaseException as error:
        if m is not None:
            remember(m, error)
        raise


def read_bank_family(owner, run_id, scope_raw, *, expected_scope_digest,
                     expected_bank_digest, expected_objective,
                     expected_source_generation, work, trace):
    """Charged genuine closed-owner read; historical acquisition Work stays unknown."""
    m = None
    try:
        m, log, scope, state = _start(work, trace,
            (owner, run_id, scope_raw, expected_bank_digest, expected_objective,
             expected_source_generation), scope_raw, expected_scope_digest)
        m.step("binding", 4096, lambda: (
            digest(expected_bank_digest), digest(expected_objective),
            digest(expected_source_generation)))
        local = {}
        trace["original_producer_trace"] = local
        trace["producer_mode"] = "ORIGINAL_READONLY_CLOSED_BANK"
        def read():
            from real_is_output_bank_v1.owner_readback import read_sealed_bank
            return read_sealed_bank(owner, run_id, expected_objective=expected_objective,
                expected_source_generation=expected_source_generation, work=work, trace=local)
        sealed = m.step("bank_record", 4096, read)
        trace["local_sealed_return"] = sealed
        def pin():
            from h36_weight_terminal_v1.common import sha
            need(sha(sealed.bank_raw) == expected_bank_digest, "EXACT_EXPECTED_BANK")
        m.step("bank_record", 262144, pin)
        return prepare_from_producer(sealed, trace["producer_mode"], local,
                                     scope_raw, scope, state, m, log)
    except BaseException as error:
        if m is not None:
            remember(m, error)
        raise
