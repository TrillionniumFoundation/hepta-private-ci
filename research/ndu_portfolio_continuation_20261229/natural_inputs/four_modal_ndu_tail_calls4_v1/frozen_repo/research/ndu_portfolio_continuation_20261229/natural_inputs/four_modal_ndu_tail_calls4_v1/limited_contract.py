"""Source-only new request budget; original quotes, prices and models are unchanged."""
from fractions import Fraction
from four_modal_joint_v1 import four_contract as original

PROFILE = "hepta.four-modal-ndu-tail-calls4.v1"
HARD_LIMITS = (4_726_272, 4, 619, 68_688)
EXPECTED_SERVICE_PROGRESS = (0, 2, 2, 0)
EXPECTED_SERVICE_COST = (1_238_528, 4, 92, 19_520)
EXPECTED_SERVICE_STAGES = 4
EXPECTED_FIRST_WAIT_SLOT = 4
EXPECTED_COMMITTED_CRASH_SLOT = 5
EXPECTED_REMAINING_WAITS = 31
EXPECTED_FINAL_OWNER_OPERATIONS = 45
MAXIMUM_OWNER_OPERATIONS_USED = 51


def descriptor():
    rules = original.ndu_draft(HARD_LIMITS)
    rules.update(schema=PROFILE,
        source_only=True, native_execution_observed=False,
        changed_request_field="hard_limits.neural_calls: 28 -> 4",
        original_horizon_unchanged=True,
        holding_includes_all_original_remaining_stages=True,
        expected_progress_is_a_proved_gate_not_an_injected_policy=True,
        unreachable_format_padding_has_no_model_or_controller_state=True,
        full_setup_optimality_claim=False)
    return rules


def exact_selection_bound():
    """Pure rational derivation for later qualified execution; not run at freeze."""
    rho = Fraction.from_float(original.PROFILE["rho"])
    lam = Fraction.from_float(original.PROFILE["lambda_"])
    scale, horizon = original.SCALE, original.NDU_HORIZON
    maximum_call_price = max(original.resource_price(a) for a, c in original.NEXT_COST.items()
                             if c[1] == 1)
    maximum_free_stage_price = max(original.resource_price(a) for a, c in original.NEXT_COST.items()
                                  if c[1] == 0)
    assert maximum_call_price == 112_257_600 and maximum_free_stage_price == 100
    assert 0 < lam < rho < Fraction(1, 49) and horizon == 36
    max_price = 4 * maximum_call_price + 4 * maximum_free_stage_price
    max_holding_drop = rho * Fraction(max_price, scale) + Fraction(8 * 257, scale)
    loss_lower = Fraction(3, 10) / (1 + rho) ** horizon
    cost_upper = Fraction(max_price, scale) + horizon * max_holding_drop
    gap_lower = loss_lower - cost_upper
    coarse = Fraction(828_755_216, 490_000_000_000)
    assert gap_lower > coarse > Fraction(1, 1000) > Fraction(1, 100_000_000)
    assert original.spent(EXPECTED_SERVICE_PROGRESS) == EXPECTED_SERVICE_COST
    assert original.terminal_loss(EXPECTED_SERVICE_PROGRESS) == 11_003_000_000
    return dict(maximum_resource_price_ticks=max_price,
        loss_lower=[loss_lower.numerator, loss_lower.denominator],
        cost_upper=[cost_upper.numerator, cost_upper.denominator],
        selection_gap_lower=[gap_lower.numerator, gap_lower.denominator],
        coarse_gap_lower=[coarse.numerator, coarse.denominator],
        exact_f64_rho=[rho.numerator, rho.denominator],
        execution_observed=False, native_calls=0, model_calls=0)
