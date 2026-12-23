# Seed 65029 validator v2: original execution-order binding correction

This amendment is sealed before this reviewer accesses seed 65029 scientific
results or summaries. The reviewer has already seen and validated seed65003.
The original producer, data, original eight arms, 128-update budget, scientific
gates, inference tolerances, scoring and timing-quality definitions are unchanged.

All requirements of ../VALIDATION_PLAN.md remain in force except the
seed-specific expected execution order. That original v1 plan SHA is
925b3619e8a4ebee4d6558cc4313b1e324f81c16969537fbe28bbf99d6f41a9c. The v1 source and seal remain intact.

The original experiment module SHA is
ef19004d815599c218a5b999a22a9e9e533fdf2d10e49af20bb7bc1ec1fde77f.
Its zero-based index uses registered SEEDS=[65003,65017,65029]. It computes
shift=(3*SEEDS.index(seed))%len(ARMS), and then the left rotation
ARMS[shift:]+ARMS[:shift]. The recorded row order_index is relative to that
rotated execution order, not the unrotated ARMS catalogue. For seed 65029,
seed_index=2, shift=6; expected_order=['tanh_tied_bias', 'tanh_full_bias', 'plain_exact', 'plain_RK4', 'additive_native_RK4', 'price_conjugate_exact', 'plain_exact_short', 'plain_exact_even'].

The initial copied v1 reviewer expected the unrotated catalogue for every
seed. That is correct for 65003 only. On faithful 65029 output it would
wrongly reject training.original_arm_order and the row order_index checks.
This was discovered by reading the immutable producer while reviewing the
65003 timing scope; no 65029 output was consulted. The exact two-site source
diff is retained as ORDER_ONLY_DIFF.patch. No failed scientific gate is removed
or relaxed. The original v1 is not silently replaced or retroactively resealed.

The common forward implementation is byte-identical. This is a binding repair,
not another model experiment or an expansion of the original 85+11 self tests.
Cloud kernel/version identity is kept in a separate execution receipt.
