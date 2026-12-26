# Finite sampling admission: independent full static review

## Conclusion and scope

No definite source blocker was found in the reviewed, frozen arithmetic profile. All eleven frozen verdicts, their first-error locations, their retained mathematical prefixes, and the six exact structural counters follow from the source by static inspection and hand calculation.

This is a **new full prototype/driver/input review**. It does not enlarge the earlier F1-only review in INDEX 5a216362dc75b04bce13c32710ada5e62aa99eef, whose sampling report is d32e4c7c29d9454af7f3fd0e0aee2c670605bd8d. The previous adjacent-layer amendment remains a separate result.

No candidate function or fixed driver was constructed or called. There was no V8 candidate execution, random sampling, fitting, model call, H, host command, source modification, expected-output modification, or normal-ref mutation. Tool-side work was limited to reading source, parsing frozen JSON as data, comparing text and identities, and creating/readback-verifying this review. Actual qualification remains pending and belongs to Root.

The complete current read set contains eight immutable objects and 170025 bytes: the delivery index, all 292 lines of the arithmetic kernel, all 101 lines of the driver, the complete 101445-byte eleven-case input/oracle file, plan, prototype contract, source bindings, and manifest. All eight were read back in full and equal their retained original bytes. READS.json provides exact identities. The r2/v5 theorem bodies were not re-audited as an additional full theorem task here.

## Source references

| Reference | File | Git blob |
|---|---|---|
| S0 | DELIVERY_INDEX.json | 79d4cf4ed206a6628f020192c7e0179740b23219 |
| S1 | finite_sampling_admission.js | 8e45796ac2b1b72c66b1aa58a8b5675bbacf4bd4 |
| S2 | finite_sampling_fixed_cases.js | ee0204b9b967d48a50dfc38026b2657e464c43c0 |
| S3 | FIXED_INPUTS.json | 44a9223ded0715309c430503bf30b682a5ba4fcc |
| S4 | FIXED_PLAN.json | 52b8352c00c84e269eaab3500f25a34bcc0ac8ff |
| S5 | PROTOTYPE_ZH.md | 46733086e5ca93e843d9fe8ccf0f9d9a28ffc717 |
| S6 | SOURCE_BINDINGS.json | 66c702c631a6dab671d66f2ce230b6e5fceb2b4d |
| S7 | MANIFEST.json | 4213667e0b77641fb6e23ff31ee8e41ec51858b0 |

## 1. BigInt and Fraction domain

S1 lines 30–118 implement exact signed BigInt arithmetic with a positive rational denominator and Euclidean gcd reduction. The canonical decimal parser rejects leading zeros, plus signs, negative zero, exponents, and noninteger encodings. Small numeric fields must be safe integers. Canonical input rationals must already be reduced; zero is therefore 0/1. A zero denominator cannot reach division. In rat, the positive denominator makes gcd positive even when the numerator is zero; taking the absolute numerator before Euclid avoids signed-remainder ambiguity.

Rational division is only the exact division by a gcd. There is no F64 rounding, saturating arithmetic, or truncating fractional division. Addition/subtraction use exact cross-products; comparison uses checked signed cross-products and therefore preserves negative-capital order. All accepted stored integer results and numerator/denominator components have at most 128 magnitude bits.

The domain is deliberately more restrictive than arbitrary rational arithmetic. Products, cross-products, sums and rat inputs are checked **before** reduction. A mathematically reducible result can consequently be refused as IntegerBits. Two valid operands can produce at most a 256-bit multiplication temporary before rejection; a decimal parse is bounded by its 40-character input before its magnitude is checked. These limits agree with S4/S5 and are not a completeness claim for all mathematical rationals.

Work reservations precede each declared semantic operation. A refusal preserves the counter, requested reservation and cap. The gcd has both a per-call 256-step cap and a global cap. Direct integer comparisons, parsing, iteration and bit-string conversion are not all counted as rational comparisons; the named counters are semantic-accounting categories, not all native instructions, memory bytes or physical cost.

Standard JSON.parse does not reject duplicate JSON keys. This is not a blocker for the eleven exact pinned strings, but the prototype should not be described as a general canonical-JSON verifier. Root must check the full source/input pins before invocation; neither the kernel nor driver cryptographically verifies its own identity.

## 2. Full catalogue, probabilities and S7

S1 lines 126–190 require exact object fields, bounded dimensions, unique row IDs and rank/action keys, and a one-to-one match with the declared rank/action catalogue. Atom IDs are unique; counts must have the same order and complete atom set. Nonnegative counts sum exactly to positive n. Every empirical probability is count/n reduced exactly. Zero-frequency atoms remain in the probability and structural lists.

For a predeclared complete k-atom row with fixed n iid samples from that row law, TV equals the maximum over subsets of the signed mass difference. Applying one-sided Hoeffding to all nonempty, nonfull subsets gives

P(TV > beta) <= (2^k - 2) exp(-2 n beta^2).

There is no additional factor two: complements already belong to the subset family. A union across the predeclared rows requires no cross-row independence. It does require the stipulated row-wise sampling law, fixed sampling design and sample sizes (or a separately valid conditional design); inspecting counts cannot prove these assumptions.

For beta=a/b and delta_row=2^(-q), S7 checks

20 n a^2 >= 7 (k+q) b^2.

It implies 2 n beta^2 >= 0.7(k+q) > (k+q) log(2), hence the displayed union bound is at most delta_row. The constant uses log(2)<0.7; no exp/log is computed by S1. The known complete singleton profile separately requires beta=0 and q=0 and has delta_row=0. Merely observing one nonzero count in a larger structural alphabet does not invoke that singleton rule.

For the fixed k=3, q=8, beta=1/16, rhs=19712. n=986 gives lhs=19720, whereas n=985 gives lhs=19700. The latter rejection is a failure of this conservative sufficient profile, not proof that all statistical methods require n>=986. Four admitted row budgets sum to 1/64. The global confidence check is nonstrict.

The simultaneous TV event is uniform over bounded values on the complete fixed atom sets. This is the reason a critic/actor chosen from the declared fixed value box after observing the same batch can use the bound. The kernel neither verifies the value-box/operator hypotheses nor licenses data-selected alphabets, sample sizes or arbitrary model representations. It correctly leaves sampling_hypotheses_verified=false and protected_runtime_identity_verified=false in every return.

## 3. Zero-frequency branches, representation and risk

S1 lines 210–247 visits every structural atom, regardless of count. The checked sum cost+reserve must not exceed remaining, and child_rank must equal rank+1. Thus C03 cannot drop the unobserved expensive atom, and C11 cannot pass by skipping a layer. The budget check is a declared scalar witness; it does not replace the original session's full resource vector, paid-state or completion authority.

The alias consistency gate 2*d_rep >= known_alias_separation has the correct direction: a common approximation to two separated true values needs at least half their separation as a uniform error allowance. Passing this necessary gate, especially with separation=0, does not prove sufficiency of the encoder or a genuine uniform representation bound.

Coverage="bidirectional" plus catalogue equality is a declared-profile admission, not a proof of a true lift. A sound-only lift has weaker conclusions and is explicitly rejected by this prototype. There are no real state witnesses, operator implementations or learned representations in these synthetic inputs.

Conditional risk uses the same empirical probabilities as the row. All child capitals, including zero-frequency atoms, enter its span. With separate representation TV bound r, radius=min(1,beta+r) and

upper = sum_i q_i capital_i + span(capital)*radius

are a conservative upper bound on the true expectation under the stated common-law assumptions. Signed capitals are handled correctly; their range, not their absolute maximum, controls the TV term. The gate upper<=parent allows equality. Utility d_rep and risk_rep_tv remain separate inputs; utility residuals cannot fill in an unknown risk bound.

This implementation checks one scalar risk column for every declared row. It neither verifies the branch-capital witness recursively against real children nor certifies all production risk constraints. It conservatively rejects the declared table if any required row fails, rather than searching for a smaller admissible menu.

## 4. Layer composition, residuals and strict gain

For each layer S1 takes independent maxima of d_rep+branch_defect+span*beta and nonnegative lip across declared actions. Taking separate maxima is conservative. Under the adjacent-layer, common-box, legal-pasting and lift hypotheses, lines 269–283 implement

Delta_T = terminal_error,
Delta_t = d_t + L_t Delta_(t+1),

Enew_T = terminal_error + new_terminal_residual,
Enew_t = rho_t + alpha_t + d_t + L_t Enew_(t+1),

Eold_T = terminal_error + old_terminal_residual,
Eold_t = old_direct_residual_t + d_t + L_t Eold_(t+1).

Candidate maximal-backup residual plus actor gap and incumbent direct selected residual are kept distinct. The gain is new_estimate-old_estimate-Enew_0-Eold_0 and must be strictly greater than the nonnegative margin. Delta is reported separately and is not subtracted a second time.

For C01/C05, d=(1/16,1/16), L=(3/2,3/2), terminal error zero. Hand substitution gives

Delta=(5/32,1/16,0),
Enew=(95/512,19/256,0),
Eold=(45/256,9/128,0),
gain=3/8-95/512-45/256=7/512>0.

C10 instead supplies 185/512, exactly the sum of the two root error bounds, so its retained gain is 0/1 and strict admission fails.

## 5. Complete eleven-case static verdict audit

Every S3 input_raw was independently hashed as data and matched its copies in S4 and S6. All are ASCII, so the driver's string length check coincides with the frozen byte count. Expected semantic key order also matches the construction/projection order in S1/S2.

| Case | Static result | Source-determined reason or retained boundary |
|---|---|---|
| C01 | accept | All four rows pass; gain=7/512. |
| C02 | ConfidenceSampleSize | First confidence lhs19700<19712; current row retains n/probabilities/confidence, with no atom budgets. |
| C03 | PathBudget | Zero-count a1 needs4+1=5>4; its failing budget row is retained after a0. |
| C04 | ConditionalRisk | First-row mean=-1/64, span=1/2, buffer=1/32, upper=1/64>0; negative slack retained. |
| C05 | accept | First-row mean=-1/32, upper=0; the nonstrict risk boundary passes and gain remains7/512. |
| C06 | FullCoverageRequired | sound_lift_only is rejected in catalogue before any row is entered. |
| C07 | AliasDefect | d_rep=0 cannot cover known separation1/16; representation record follows all three structural budgets. |
| C08 | CountsAtomSet | The zero-count a2 entry is missing; rejection occurs before any count processing, leaving only row id/rank/action. |
| C09 | ConfidenceAllocation | Four complete row deltas sum1/64>1/128; confidence retained, composition absent. |
| C10 | GainNotStrict | Complete composition is retained, with exact zero gain. |
| C11 | NonAdjacentRank | rank0/a0 declares child_rank2; its first budget record is retained, composition not reached. |

The expected six structural counters (parses, rows_entered, rows_completed, counts_checked, atoms_checked, rank_steps) are respectively:

C01 (1,4,4,12,12,2);
C02 (1,1,0,3,0,0);
C03 (1,1,0,3,2,0);
C04 (1,1,0,3,3,0);
C05 (1,4,4,12,12,2);
C06 (1,0,0,0,0,0);
C07 (1,1,0,3,3,0);
C08 (1,1,0,0,0,0);
C09 (1,4,4,12,12,0);
C10 (1,4,4,12,12,2);
C11 (1,1,0,3,1,0).

Their hand-summed total is (11,22,16,63,57,6). The frozen two accepts and nine designated rejects are consistent. STATIC_CASE_AUDIT.json records each identity, input delta, expected first-error tuple and static justification. These are predictions, not actual test results.

## 6. Work bounds and driver behavior

A completed fixed four-row case requires at most160 rational constructions: 31 per row and36 outside the rows. The fixed rational pairs have at most7 Euclidean remainder steps per gcd. Thus a conservative hand bound is gcd_steps<=1120. Rational comparisons<=98, exports<=210, integer_ops<=2036 and checks<7000 are below the frozen caps. The largest possible checked intermediate magnitude for these fixed values is bounded by19 bits (the final denominator can be512*512). Rejecting cases stop at the listed prefixes. These calculations are static bounds; exact low-level counters remain to be returned by the actual run.

The driver has five initial checks, 29 per case and four final checks, giving328 on its all-expected-return path. Serialization is 4*11+2+1=47, below48. It places the case record before calling the kernel and stores the actual return immediately. It then compares the entire ordered semantic projection and caps, all six exact structural counters, and ranges of all other counters. A designated rejection counts as a passed case only if that full prefix matches.

The eleven expected semantic JSON strings total18112 characters; each is below32768. The bounded extra schema/work/caps/identity fields leave the fixed complete report well below262144. The report check precedes setting passed/complete: those two flags become shorter, and its last check increments327 to328 without increasing decimal width. The report cap is a completion gate, not a mechanism that truncates a failure prefix.

The kernel catches its first failure, preserves completed rows/current row/confidence/composition already built, and leaves both completion flags false. The final flags are set only after all counted exports and the strict gain check. The driver similarly stops at the first unexpected mismatch and preserves the earlier actual returns. There is no retry, replacement case, or automatic cap expansion.

## 7. Limits that remain explicit

1. These eleven cases do not cover every parser/cap branch, the singleton branch, nonzero risk_rep_tv clipping, every negative-value combination, or maximum-width arithmetic. The full static review is not exhaustive testing or native/HIA qualification.
2. No sampler or empirical confidence event was observed. The counts are synthetic frozen values. An accepted arithmetic output is conditional on external iid, complete-support, representation, operator, legal-lift and budget witnesses.
3. The profile supports a small adjacent-layer catalogue and one scalar risk column. It does not establish a general DAG controller, continuous NDU solver, learned encoder sufficiency, all-risk feasibility or production global optimality.
4. BigInt allocation and VM execution are not physical resource measurements. Independent operation caps can reject even if the dimension caps are respected.
5. Root must invoke the exact pinned kernel/driver/input, preserve all actual counters and errors, and retain any mismatch without editing these expected outcomes.

No source revision is requested by this review. Root can assess the unchanged frozen package for its separately authorized single qualification invocation; this report itself supplies no execution evidence.
