# Exact audit of the existing full657 INNER point

## Existing evidence and the new question

The original fixed-B phase formed 657 inequalities in 147 coordinates, ran one
INNER numerical QP, and saved its returned point and multipliers. Its fit53
result then returned EXACT_OUTER_CELL_EXCLUDED after an exact OUTER dual
excluded the original radius. It did not reach represented-candidate validation.
The numerical convergence flag and approximately 1.1e-14 maximum reported
violation do not constitute a rational feasibility certificate.

This audit evaluates that one unchanged saved point. It does not run a solver,
change the RHS, rebuild A, scale a direction, repair a coordinate or inspect a
new graph. The previous 46-row feasible witness is a different problem.

## The variable follows the original source

Original cell_solve.solve_one passes A and b_inner to solve_dual. Original
cell_validate.validate_candidate then executes, in binary64,

    represented[:3] = parent[:3] + point.reshape(3, 49)

Original policy_cell.build_cell explicitly states that its halfspaces bind
the exact final represented head minus the parent head. Therefore the saved
point is a delta p, not an absolute Q vector and not automatically the actual
represented difference.

Let q0 and p be the exact dyadic values of their saved binary64 words. The two
distinct audits are

    raw slack_i = A_i p - b_inner_i
    q#_j = RN64(q0_j + p_j)
    d#_j = exact(q#_j) - exact(q0_j)
    represented slack_i = A_i d# - b_inner_i

Every matrix coefficient and RHS is the exact value of the authenticated
binary64 word. No tolerance is introduced. All 657 rows remain in original
order. Each slack must be nonnegative, including rows with negative RHS.

The RN64 computation uses integers, nearest-even rounding, gradual subnormals
and explicit signed-zero handling. It is independent of the host's arithmetic
mode. Overflow is rejected. The 147 derived Q words are real new arithmetic
outputs and are counted. They are not a constructed or loaded checkpoint.
Any subsequent model application requires its own whole-byte round trip and
source/numeric admission; this module does not provide that authority.

## The enclosure domain follows the source arithmetic

Original build_cell computes

    R0^2 = sum(q0_j^2) / 4
    B0   = sum(abs(q0_j)) / 2.

Its row_enclosures actually uses B0 in the total magnitude bound

    sum_j abs(q0_j h_j) + B0 sum_j abs(h_j).

R0^2 is returned as metadata; it is not an additional factor in that expression.
The error is gamma98 times this bound plus 98*eta/(1-98u), where u=2^-53,
eta=2^-1074 and gamma98=98u/(1-98u). The original builder requires the uniform
magnitude plus error to be strictly below the maximum finite binary64 value.

For every final difference d with max_j abs(d_j)<=B0, the triangle inequality
therefore preserves this same error envelope. In particular ||d||2<=B0 is a
sufficient stronger domain. The original radius R0 is yet another stronger
condition because ||q0||2<=||q0||1.

The audit reports all three predicates separately, for p and for d#. It never
labels a coordinate-box admission as an L2-radius admission. Norm comparisons
use exact squared norms; a decimal square root is not an acceptance test.

The source prerequisites remain conditional: identical original A/hidden
profile and fixed terminal words, the originally admitted finite-range checks,
the bound's RN/gradual ordered arithmetic contract and original lowest-index
tie rule. This pure audit does not requalify those external premises.

## Why INNER uses a non-strict exact comparison

For a winner w and rival r, the original builder stores an outward upper
binary64 enclosure of

    anchor_r - anchor_w + error_w + error_r + strict_margin,

where strict_margin is the exact binary64 value of 1e-8 when w>r, and zero
otherwise. The strict margin is not the real rational 1/100000000.
Consequently A_i d# >= b_inner_i implies the corresponding finite-score
comparison under the original error bound. A lower-index winner may tie;
a higher-index winner has the positive margin already incorporated in b_inner.

The audit does not regenerate or round this RHS again. The separately saved
original RHS and the reconstructed container's RHS must be byte-for-byte equal.

## Conclusions and non-conclusions

A successful exact represented-slack and B0-domain check supplies a conditional
certificate for this recorded INNER system. It would settle feasibility of
this particular represented vector in that domain. Raw-p feasibility alone
does not do so. A negative slack or domain failure rejects this witness only:
it is not a Farkas certificate and does not prove that the full system is empty.

No actual candidate actions, policy values, NDU, checkpoint serialization,
production application or fresh-world generalization are established here.
The original point bytes remain unchanged. Actual original input computation
is DRAFT/NOT_RUN; only four manufactured controls are authorized in this phase.

## Output, failure and accounting

Full raw/represented slacks, negative-row identities, 147 represented Q words
and represented differences belong in a private original-result archive.
Safe reporting may contain counts, scalar extrema, domains and hashes.

The caller-owned audit records attempted/completed additions and products,
completed row prefixes and their exact slacks. A later budget/error changes
status to FAILED_PREFIX even if all rows happened to finish. Only a normal
return has status RETURNED. Retained rationals are capped at 8192 bits;
temporary arithmetic is not claimed to obey that retained-object bound.
