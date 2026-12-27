"""Fixed normative price problem; no hardware-time calibration is claimed.

Original PRICE/6-vs7 base/9 Emit/18 Refine/setup/copy/extra-root are preserved.
One whole new modal block costs one normative PRICE, and the visible controller
costs one PRICE. Those four block prices are not asserted equal measured work.
Offline enumerations, training and durable IO are separately counted in full.
"""
from fractions import Fraction as F
import struct
import natural400_adaptive_actor_core as core
import natural400_media as media
import modal_finite_objective as objective
import modal_finite_table as table

PRICE = F(1, 2000)
EXTRA_ROOT_WORD = '3f589374bc6a7efa'
MODAL_UNITS = (1, 1, 1, 1)
CRITIC_UNITS = 1


def policy(old_fee_source_sha256):
    if (type(old_fee_source_sha256) is not str or len(old_fee_source_sha256) != 64
            or any(c not in '0123456789abcdef' for c in old_fee_source_sha256)):
        raise ValueError('Pinned original fee-source identity')
    if core.PRICE != float(PRICE):
        raise ValueError('The original stored price word must not change')
    extra = F.from_float(struct.unpack('>d', bytes.fromhex(EXTRA_ROOT_WORD))[0])
    # Preserve the actual old F64 multiplication words for these two charges.
    emit_word = F.from_float(9 * core.PRICE)
    refine_word = F.from_float(18 * core.PRICE)
    value = {'schema': 'ndu.modal4.fixed-fee-policy.v1', 'old_fee_source_sha256': old_fee_source_sha256,
        'price_nominal': str(PRICE), 'price_actual_hex': core.PRICE.hex(),
        'static_base_units': 6, 'dynamic_base_units': 7, 'emit_units': 9, 'refine_units': 18,
        'emit_actual_fraction': str(emit_word), 'refine_actual_fraction': str(refine_word),
        'new_whole_modal_units': MODAL_UNITS, 'new_critic_units': CRITIC_UNITS,
        'setup': str(F(1, 1024)), 'copy_price': str(F(1, 1 << 24)),
        'extra_root_F64_word': EXTRA_ROOT_WORD, 'extra_root_exact': str(extra),
        'hardware_time_calibrated': False, 'old_preference_map_or_prices_changed': False,
        'deployment_sampling_implemented': False,
        'path_allowance_is_upper_bound_not_mandatory_spending': True,
        'offline_all_subsets_and_signed_branches_paid_in_actual_work_ledger': True}
    return {'value': value, 'identity': table._digest(value), 'extra': extra,
            'emit': emit_word, 'refine': refine_word}


def per_row(packet, price_policy):
    media.validate_packet(packet)
    value = price_policy['value']
    if table._digest(value) != price_policy['identity']:
        raise ValueError('Immutable preregistered fee policy')
    visible = sum(m.visible_count for m in packet.memories)
    common = F(1, 1024) + F(visible, 1 << 24) + price_policy['extra']
    residuals = tuple(u * PRICE for u in MODAL_UNITS)
    static = tuple(6 * PRICE + price_policy['emit'] + common +
                   sum((residuals[m] for m in range(4) if mask & (1 << m)), F())
                   for mask in range(16))
    result = {'static_total': static,
        'terminal': tuple(price_policy['emit'] + c for c in residuals),
        'current': (price_policy['refine'],) * 4,
        # Four root blocks have really run before a visible continuation choice.
        # They are sunk root costs, never attenuated by moving them inside C0.
        'dynamic_root': 7 * PRICE + common + sum(residuals, F()),
        'critic': CRITIC_UNITS * PRICE, 'resource_policy_sha256': price_policy['identity'],
        'old_fee_record_sha256': value['old_fee_source_sha256'], 'hardware_time_calibrated': False}
    objective.fee_identity(result)
    return result


def record(packet, fees, price_policy):
    expected = per_row(packet, price_policy)
    if fees != expected:
        raise ValueError('No data-dependent tariff changes or missing common-prefix charges')
    return {'fees': fees, 'fee_identity': objective.fee_identity(fees),
        'visible_count': sum(m.visible_count for m in packet.memories),
        'entry_delta_before_continuation_only': PRICE,
        'Stop_pays_actual_common_four_blocks_and_critic_but_no_dynamic_entry': True,
        'constant_static_bypass_does_not_run_or_pay_critic': True,
        'one_chosen_continuation_path': {
            'root': fees['dynamic_root'], 'current': fees['current'],
            'terminal': fees['terminal'], 'critic': fees['critic']},
        'original_fee_words_and_new_exact_normative_prices_distinguished': True,
        'all_output_enumeration_is_offline_work_not_online_path_tariff': True}
