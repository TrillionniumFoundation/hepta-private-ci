"""Paper reservations for this new bounded composition, not physical prices."""
from h36_weight_terminal_v1.common import canonical, need
from h36_p256_fixed_family_v1.inherited_work import Work

OPTIMIZED_BANK_FIXED = 37258689
BANK_FAMILY_WRAPPER = 9079952
SHARED_TABLE = 10858893
COMPLETE_ENVELOPE = 32372672
ATTAINED_COORDINATOR = 1007752
RENDER_ARGUMENTS_BOTH = 319616
EXACT_RENDERERS_BOTH = 5645504
COMPONENT_FIXED = 96543078
COMPOSITION_FIXED = 361536
WHOLE_FIXED = COMPONENT_FIXED + COMPOSITION_FIXED
MAX_SOURCE_BYTES = 131072


def admit_budget(request, work, entry_units_before):
    from real_is_output_bank_optimized_v2.contract import BankRequest
    need(type(work) is Work and type(request) is BankRequest, "EXACT_OPTIMIZED_REQUEST_AND_WORK")
    request.validate()
    need(len(work.by_kind) <= 64 and len(canonical(work.snapshot())) <= 8192,
         "COMPOSITION_INITIAL_WORK_SHAPE")
    owners = request.pre_owner_bytes_cap + request.post_owner_bytes_cap
    upper = WHOLE_FIXED + 5*owners
    need(entry_units_before + upper <= work.limit <= 100000000,
         "WHOLE_CHAIN_RESERVATION_BEFORE_OWNER_EFFECT")
    return dict(schema="hepta.bank-attained.whole-chain-budget.v1",
        entry_units_before=entry_units_before, fixed_upper=WHOLE_FIXED,
        pre_owner_bytes_cap=request.pre_owner_bytes_cap,
        post_owner_bytes_cap=request.post_owner_bytes_cap, owner_byte_coefficient=5,
        whole_upper=upper, limit=work.limit, absolute_deadline_ns=work.deadline_ns,
        same_work=True, entry_included=True, new_work_created=False, refunds=0,
        source_total_cap=MAX_SOURCE_BYTES,
        bank_body_cap=196608, receipt_body_cap=262144, prepared_body_cap=786432,
        guarantee="logical successful-path reservation only, under all explicit new gates",
        physical_time_guarantee=False, full_monetary_fee=None)
