"""Original tariff and primitive conventions, with one actually selected path."""
from fractions import Fraction
from modal_recording import cost, KEYS
from modal_path_budget import add, controller, finish
import gc_budget as old
import gc_contract as gc
import am_contract as active
from ld_io import need


def core_limits():
    return add(old.prefix(), controller(), old.physics())


def visible_view(before, after):
    # The two numerical budget features equal the old N2 root's features.
    # Its offline-enumeration claim is not copied to this new execution.
    need(set(before) == set(after) == set(KEYS), 'Two actual complete prefix ledgers')
    used = cost(**{k: after[k] - before[k] for k in KEYS})
    need(used == old.prefix(), 'Exactly the computed common-four prefix')
    tails = tuple(add(old.physics(), old.selected_flow(m)) for m in range(4))
    upper = cost(**{k: max(row[k] for row in tails) for k in KEYS})
    return {'limits': add(old.prefix(), controller(), finish(), upper),
            'reserved': used, 'failed': False,
            'scope': 'one real lazy N1 path after an actual common-four prefix',
            'unselected_conditional_work_is_not_executed': True,
            'hard_finish_reserved_not_yet_executed': True,
            'extra_dimensions': {'exp_limit': 1, 'expm1_limit': 1, 'exp_used': 0, 'expm1_used': 0}}


def plans(packet, price_policy, view):
    f, fees = old.fees(packet, price_policy)
    need(fees['original']['fees'] == f, 'Same original fee result and its record')
    cash = (fees['Stop_total'], *fees['continuation_total'])
    expected = (f['static_total'][15] + f['critic'],) + tuple(
        f['dynamic_root'] + f['current'][m] + f['terminal'][m] + f['critic'] for m in range(4))
    need(cash == expected and all(type(x) is Fraction and 0 <= x <= gc.CASH_CAP for x in cash),
         'Original exact normative cash; no calibrated execution-price claim')
    work = (add(view['reserved'], controller(), finish()),) + tuple(
        add(view['reserved'], controller(), old.physics(), old.selected_flow(m), finish())
        for m in range(4))
    allowed = tuple(all(row[k] <= view['limits'][k] for k in KEYS) for row in work)
    need(allowed == (True,) * 5, 'The existing fixed first-profile budget admits Stop and all four actions')
    return {'fees': f, 'fee_record': fees, 'cash': cash, 'work': work, 'allowed': allowed,
            'reserved_before_draw_not_claimed_spent': True,
            'sampler_arithmetic_entropy_and_durable_IO_are_additional_uncalibrated_costs': True}


def verify_completed(core_record, codec_record, mode, plan, local):
    expected_core = add(old.prefix(), controller(), cost() if mode is None else old.physics())
    need(core_record['failed'] is False and core_record['reserved'] == expected_core
         and core_record['returned_work'] == expected_core, 'Every declared core primitive actually returned')
    need(codec_record['failed'] is False and codec_record['reserved'] == finish()
         and codec_record['returned_work'] == finish(), 'All four complete original codec paths returned')
    flow = cost() if mode is None else old.selected_flow(mode)
    total = add(expected_core, flow, codec_record['returned_work'])
    action = 0 if mode is None else mode + 1
    need(total == plan['work'][action], 'Actual common/core/selected-flow/codec work equals the selected allowance')
    if mode is None:
        need(local is None, 'Stop owns no unused candidate context')
    else:
        need(local is not None and local.forwards == 1 and local.reverses == 0 and local.context is None
             and local.attempted == local.returned == {'candidate': 1, 'exp': 1, 'expm1': 1},
             'Exactly one selected candidate and its two flow exponentials, with no VJP')
    return {'actual_declared_primitive_work': total,
            'actual_active_work': active.work() if mode is None else active.forward_work(1 << mode),
            'normative_completed_path_cash': plan['cash'][action],
            'hardware_instruction_or_time_price_calibrated': False,
            'prior_encoder_cost_reused_but_not_refunded': True,
            'offline_full_table_cost_incurred_or_refunded_here': False}
