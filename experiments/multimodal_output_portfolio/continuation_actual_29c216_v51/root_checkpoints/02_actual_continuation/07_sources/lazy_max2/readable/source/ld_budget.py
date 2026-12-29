"""Finite two-step work reservations and exact original-component tariff.

The original clock features are not this cash or primitive budget. A declared
whole-flow price remains normative; neither this ledger nor a wall timer is a
hardware calibration. Failed reservations are never continued or refunded.
"""
from fractions import Fraction
from modal_recording import cost, KEYS
from modal_path_budget import add, controller, finish
import gc_budget as old
import gc_contract as gc
import am_contract as active
import ld_contract as C
from ld_io import need


def core_limits():
    return add(old.prefix(), controller(), controller(), old.physics(), old.physics())


def path_limits():
    alternatives = tuple(add(old.physics(), old.selected_flow(m)) for m in range(4))
    upper = cost(**{k: max(x[k] for x in alternatives) for k in KEYS})
    return add(old.prefix(), controller(), controller(), upper, upper, finish())


def initial(packet, price_policy, before, after):
    need(set(before) == set(after) == set(KEYS), 'Complete actual common-prefix work')
    used = {k: after[k] - before[k] for k in KEYS}
    need(used == old.prefix(), 'One actual input/initial/readout and all four original root candidates')
    fees, original = old.fees(packet, price_policy)
    common_cash = fees['static_total'][15] - price_policy['emit']
    need(type(common_cash) is Fraction and common_cash >= 0
         and fees['dynamic_root'] - common_cash == gc.PRICE,
         'Original static common cost plus one first dynamic-entry delta')
    tariff = {'fees': fees, 'original_record': original, 'common_once': common_cash,
        'dynamic_entry_once': gc.PRICE, 'emit_once': price_policy['emit'],
        'cash_cap': gc.CASH_CAP, 'hardware_time_calibrated': False,
        'new_two_step_composition_not_a_relabelled_one_step_path': True}
    book = {'work': used, 'cash': common_cash, 'decisions': 0, 'paid_modes': ()}
    return tariff, book


def validate(book):
    need(type(book) is dict and set(book) == {'work', 'cash', 'decisions', 'paid_modes'}
         and type(book['work']) is dict and set(book['work']) == set(KEYS)
         and all(type(x) is int and x >= 0 for x in book['work'].values())
         and type(book['cash']) is Fraction and 0 <= book['cash'] <= gc.CASH_CAP
         and type(book['decisions']) is int and 0 <= book['decisions'] <= C.MAX_DECISIONS
         and type(book['paid_modes']) is tuple and len(book['paid_modes']) <= C.MAX_PAID
         and all(type(m) is int and m in range(4) for m in book['paid_modes']),
         'Exact completed-prefix book, not predicted future spend')
    limits = path_limits()
    need(all(book['work'][k] + finish()[k] <= limits[k] for k in KEYS),
         'Complete hard finish remains reserved')
    return book


def visible_view(book, tariff, depth):
    validate(book)
    need(type(depth) is int and depth in (0, 1)
         and depth == len(book['paid_modes']) == book['decisions'],
         'One next decision only after the entire previous paid return')
    limits = path_limits()
    need(book['cash'] + tariff['fees']['critic'] + tariff['emit_once'] <= tariff['cash_cap'],
         'Next critic and Stop/emit are feasible before critic dispatch')
    return {'limits': limits, 'reserved': dict(book['work']), 'failed': False,
        'remaining': {k: limits[k] - book['work'][k] for k in KEYS},
        'cash_completed': book['cash'], 'cash_remaining': tariff['cash_cap'] - book['cash'],
        'hard_finish_reserved': finish(), 'emit_cash_reserved': tariff['emit_once'],
        'depth': depth, 'paid_remaining': C.MAX_PAID - depth,
        'scope': C.PROFILE + ':actual-completed-prefix-before-this-critic',
        'legacy_reference_actor_clock_is_separate': True,
        'extra_dimensions': {'exp_limit': 2, 'expm1_limit': 2,
                             'exp_used': depth, 'expm1_used': depth}}


def plans(book, tariff, depth):
    view = visible_view(book, tariff, depth)
    fees = tariff['fees']
    entry = tariff['dynamic_entry_once'] if depth == 0 else Fraction()
    next_cash = book['cash'] + fees['critic']
    cash = (next_cash + tariff['emit_once'],) + tuple(
        next_cash + entry + fees['current'][m] + active.cash(1 << m) + tariff['emit_once']
        for m in range(4))
    work = (add(book['work'], controller(), finish()),) + tuple(
        add(book['work'], controller(), old.physics(), old.selected_flow(m), finish())
        for m in range(4))
    allowed = tuple(c <= tariff['cash_cap'] and all(w[k] <= view['limits'][k] for k in KEYS)
                    for c, w in zip(cash, work))
    # The finite input/profile retains the five-action law at both depths. No
    # hidden data-dependent removal of actions or a false Stop is introduced.
    need(allowed == (True,) * 5, 'Fixed two-step profile admits every complete local alternative')
    return {'depth': depth, 'view': view, 'allowed': allowed,
        'completed_cash_if_stop_or_paid_then_emit': cash,
        'completed_work_if_stop_or_paid_then_emit': work,
        'all_are_reservations_until_actual_returns': True}


def after_critic(book, tariff):
    validate(book)
    return {'work': add(book['work'], controller()),
            'cash': book['cash'] + tariff['fees']['critic'],
            'decisions': book['decisions'] + 1, 'paid_modes': book['paid_modes']}


def flow_cash(book, tariff, mode):
    validate(book)
    need(book['decisions'] == len(book['paid_modes']) + 1 and type(mode) is int and mode in range(4),
         'Selected physical continuation after exactly one actual critic')
    entry = tariff['dynamic_entry_once'] if not book['paid_modes'] else Fraction()
    # Called only after physical actor/kernel/16ticks/cache return. The emit
    # reserve is excluded from available cash, but is not declared spent.
    prefix = book['cash'] + entry + tariff['fees']['current'][mode]
    available = tariff['cash_cap'] - prefix - tariff['emit_once']
    need(available >= active.cash(1 << mode), 'Whole selected flow and later emit fit before dispatch')
    return {'paid_prefix': prefix, 'remaining_cash': available}


def after_paid(book, tariff, mode, flow):
    fc = flow_cash(book, tariff, mode)
    need(flow['already_paid_prefix'] == fc['paid_prefix']
         and flow['cash_before'] == fc['remaining_cash']
         and flow['cash_increment'] == active.cash(1 << mode),
         'Actual original ActiveStep cash return, one whole-block charge only')
    result = {'work': add(book['work'], old.physics(), old.selected_flow(mode)),
              'cash': fc['paid_prefix'] + active.cash(1 << mode),
              'decisions': book['decisions'], 'paid_modes': book['paid_modes'] + (mode,)}
    validate(result)
    need(result['cash'] + tariff['emit_once'] <= tariff['cash_cap'], 'Unspent final emit remains reserved')
    return result


def verify_completed(core, codec, book, tariff, locals_, terminal_reason):
    validate(book)
    count = len(book['paid_modes']); decisions = book['decisions']
    need((count, decisions) in C.COMPLETED_PATHS and len(locals_) == count,
         'Exactly Stop, paid-Stop, or paid-paid then forced horizon')
    need((terminal_reason == 'stop' and count < 2 and decisions == count + 1)
         or (terminal_reason == 'horizon' and count == decisions == 2),
         'Explicit terminal cause, no third decision or fictitious Stop draw')
    expected_core = add(old.prefix(), *(controller() for _ in range(decisions)),
                        *(old.physics() for _ in range(count)))
    for record, expected, label in ((core, expected_core, 'core'), (codec, finish(), 'codec')):
        need(not record['failed'] and record['reserved'] == record['returned_work'] == expected,
             'Complete real primitive work: ' + label)
        need(all(r.get('return_retained') is True for r in record['rows']), 'Every actual return was retained')
    flows = add(*(old.selected_flow(m) for m in book['paid_modes']))
    need(book['work'] == add(expected_core, flows), 'Current budget includes every previous selected flow')
    for local in locals_:
        need(local.forwards == 1 and local.reverses == 0 and local.context is None
             and local.attempted == local.returned == {'candidate': 1, 'exp': 1, 'expm1': 1},
             'One real candidate, exponential and expm1 per paid step; no VJP')
    cash = book['cash'] + tariff['emit_once']
    expected_cash = (tariff['common_once'] + decisions * tariff['fees']['critic']
        + (tariff['dynamic_entry_once'] if count else Fraction())
        + sum((tariff['fees']['current'][m] + active.cash(1 << m) for m in book['paid_modes']), Fraction())
        + tariff['emit_once'])
    total = add(book['work'], finish())
    need(cash == expected_cash and cash <= tariff['cash_cap']
         and all(total[k] <= path_limits()[k] for k in KEYS), 'No missing or duplicate work/cash component')
    return {'actual_declared_primitive_work': total, 'limits': path_limits(),
        'normative_completed_path_cash': cash, 'cash_cap': tariff['cash_cap'],
        'common_charges': 1, 'dynamic_entry_charges': int(count > 0),
        'critic_charges': decisions, 'refine_charges': count,
        'whole_selected_flow_charges': count, 'emit_charges': 1,
        'retained_sampler_and_IO_costs_are_additional_actual_work': True,
        'hardware_time_calibrated': False, 'no_unused_branch_refund_or_charge': True,
        'completed_prefix_before_emit': book, 'original_component_tariff': tariff}
