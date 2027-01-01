"""Construct once after a retained intent; every later point uses the same Grid."""
from h36_weight_terminal_v1.common import Meter, need, digest
from .guards import require_family, remember
from .types import BankFamily, BankTableSession, _issue
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from h36_p256_table_graph_v1.grid import build_grid
from h36_p256_table_graph_v1.meter import Meter as TableMeter
from h36_weight_table_v1.compact import fee_words, FEE_CAP
from h36_weight_table_v1.contract import (PUBLIC_N, TERMINAL_PACKET,
    TERMINAL_GENERATION, TABLE_PACKET, TABLE_GENERATION, profile)
from .types import BANK_SESSION_VERSION as VERSION, TABLE_INTENT as INTENT, BANK_PACKET


def prepare_bank_table(family, *, expected_family_digest, work, trace):
    m = Meter(work, trace, (family, expected_family_digest))
    try:
        def check():
            need(type(family) is BankFamily, "DISTINCT_ACTUAL_BANK_FAMILY")
            require_family(family, work)
            digest(expected_family_digest)
            need(family.digest == expected_family_digest, "EXPECTED_SHARED_FAMILY")
            need(INTENT not in family.journal.names, "ONE_TABLE_CONSTRUCTION_PER_FAMILY")
            trace["profile"] = profile()
            trace["library_before"] = _counters()
            _counter_gate(trace["library_before"])
        m.step("family_check", 4096, check)
        log = family.journal
        intent = dict(schema="hepta.real-is-bank-table-intent.v1",
            family_digest=family.digest, binding_digest=family.binding.digest,
            backend=VERSION, grid_n=PUBLIC_N, original_h1_attempt_cap=PUBLIC_N+1,
            work_binding=family.work_binding, earlier_units=work.units,
            parent_terminal_packet=TERMINAL_PACKET,
            parent_table_packet=TABLE_PACKET,
            target="NUMERICAL_TABLE_FOR_THIS_CLOSED_BANK_ONLY",
            actual_bank_packet=BANK_PACKET,
            retries=False, execution_permission="DENY_ALL")
        intent_raw, intent_digest = log.record(INTENT, intent, 16384, m)
        trace["intent_raw"], trace["intent_digest"] = intent_raw, intent_digest
        local = {}
        trace["table_trace"] = local
        table_meter = TableMeter(work, local, (family.digest, TABLE_GENERATION))
        grid = build_grid(PUBLIC_N, TABLE_GENERATION, table_meter)
        trace["grid"] = grid
        fee_raw = fee_words(family, m)
        fee_digest = log.put("shared_table.fees.bin", fee_raw, FEE_CAP, m)
        trace["fee_raw"], trace["fee_digest"] = fee_raw, fee_digest
        calls_raw = local["grid_build"]["calls_raw"]
        log.put("shared_table.h1.json", calls_raw, 262144, m)
        log.put("shared_table.grid.json", grid.raw, 65536, m)

        def audit():
            after = _counters()
            _counter_gate(after)
            calls = local["grid_build"]["calls"]
            need(len(calls) == PUBLIC_N+1
                 and all(r["primary"] is None and r["local_returned"]
                         and r["outer_completed"] and r["delta"] is not None for r in calls),
                 "ALL_SHARED_H1_CALLS_COMPLETE")
            before = trace["library_before"]
            delta = {key:sum(r["delta"][key] for r in calls) for key in before}
            expected = {key:before[key]+delta[key] for key in before}
            trace["construction_delta"], trace["library_after"] = delta, after
            trace["expected_library_after"] = expected
            need(after == expected and delta["tree.solves"] == PUBLIC_N+1,
                 "ONE_COMPLETE_ORIGINAL_H1_CONSTRUCTION")
            return delta
        delta = m.step("point_binding", 4096, audit)

        def document():
            return dict(schema=VERSION, family_digest=family.digest,
                original_binding_raw=family.binding.raw.decode("ascii"),
                original_binding_digest=family.binding.digest,
                original_evidence_kind=family.binding.evidence_kind,
                actual_bank_packet=BANK_PACKET, numerical_basis_only=True,
                intent_digest=intent_digest, grid_n=PUBLIC_N,
                table_digest=grid.digest, h1_calls_digest=grid.calls_digest,
                fee_words_digest=fee_digest, fee_words_bytes=len(fee_raw),
                fee_format="ordered nodes: WAIT pair then original service pairs; signed big-endian33",
                denominator_bits=256, backend=VERSION,
                terminal_packet=TERMINAL_PACKET, terminal_generation=TERMINAL_GENERATION,
                table_packet=TABLE_PACKET, table_generation=TABLE_GENERATION,
                original_declared_source_generation="retained inside original_binding_raw",
                program_source_verification="external frozen Runtime binding, not inferred from IDs",
                profile=trace["profile"], work_binding=family.work_binding,
                library_before=trace["library_before"], library_after=trace["library_after"],
                construction_delta=delta, work_before=trace["work_before"],
                entry_units_before=trace["entry_units_before"], work_after=work.snapshot(),
                work_snapshot_stage="inside session encoding before hash and final return",
                originals_before_session=log.snapshot(), actual_owner_admission=None,
                physical_bank_cost=None, source_authenticity=None,
                execution_permission="DENY_ALL")
        raw, key = log.build_record("shared_table.session.json", document, 262144, m)

        def finish():
            out = _issue(BankTableSession, family=family, work=work,
                work_binding=family.work_binding, grid=grid, raw=raw, digest=key,
                intent_digest=intent_digest, fee_raw=fee_raw, fee_digest=fee_digest,
                profile=trace["profile"], construction_delta=tuple(sorted(delta.items())))
            trace["provisional"], trace["work_after_return"] = out, work.snapshot()
            return out
        out = m.step("family_return", 4096, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        remember(m, error)
        raise
