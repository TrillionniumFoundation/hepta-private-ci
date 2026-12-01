# Separate terminal-sign reachability from continuation synthesis

This study uses only the previously disclosed 128 complete-state graphs and the original fit53 model. It reuses the same world80/state0 target fixed by the failed connected-component program. There is no new target search, entropy or use of the later 512-world confirmation.

Two B49 proposals are frozen: protect analytically certified old-correct terminal signs at states with no legal continuation; then protect all certified old-correct terminal signs. The former expresses a Q-independent terminal boundary. The latter adds a conservative nonterminal restriction that need not be necessary for a joint policy improvement.

## Necessary terminal boundary and construction margins

At a state with no legal continuation, the original terminal scores are 0 and ±c. If the old policy chooses the analytically correct terminal direction with positive reward, a later Q edit cannot make a now-wrong winning terminal correct: no Q action is legal. An exact zero-confidence STOP would also lose the old positive reward. This is a statement about actual selected terminal words and their reward, independent of any affine-logit margin.

The LP is a declared sufficient construction in the captured H49 representation. Protected signs use an adaptive margin no greater than half the old exact signed affine logit and capped at 2^-20. The same target uses construction margin 2^-19; the actual serialized acceptance gate asks for rounded logit at least 2^-20 and terminal winner5. The headroom is predefined and never tuned after a solver result.

Every returned endpoint is evaluated through the original whole-world-shape forward. It must retain every protected actual terminal winner and signed rounded-logit sign, preserve body and Q words, and fit the original joint norm budget. A numerical LP residual, or a minimum-L1 objective, is not such a certificate. L1 optimality is not L2 or policy-value optimality.

## Exact certificate scopes

One min-L1 proposal LP is allowed per family. Only a numeric infeasible result may trigger one separate uniform-slack phase-I LP for dual extraction. That second solve never produces a model candidate.

An extracted support is reconstructed with exact rational arithmetic. The checker requires nonnegative lambda, exact sum one, 49 exact zero weighted normals and a strictly negative weighted bound. It reports several different statements without conflating them:

- The original chosen margin system.
- Zero protected margins while retaining the actual target acceptance margin.
- All margins removed, which may have zero residual because beta=0 satisfies a homogeneous closed system.
- If target lambda is positive, the target affine upper bound under zero protected margins. A zero upper bound excludes a strict positive real-logit separator even though the all-zero closed system is feasible.
- Necessary relaxed inequalities for the declared actual rounded-logit gate, using a proved absolute forward-roundoff allowance and the original norm radius.

For the last statement, fixed |H_i|<=1 and ||delta_B||_2<=R imply sum|B_i|<=sum|B0_i|+49 R_up. A gamma100 plus explicit subnormal-additive bound must be at most epsilon=2^-30. A protected executed signed logit >=0 requires its exact affine form >=-epsilon. The target executed logit >=2^-20 requires its exact affine form >=2^-20-epsilon. Only a strict negative exact residual for these enlarged halfspaces proves exclusion of that actual-margin family.

This does not assume sigmoid is injective after clipping and rounding. Actual terminal winners are checked directly. It does not exclude a smaller target margin, a different target, modified H/body, unprotected directions or all possible Q/B edits.

## Later Q phase

A qualifying B checkpoint is frozen by its serialized SHA. With its actual terminal score words fixed, Q147 score inequalities are affine. The planned Q compiler preserves every old selected continuation action. At an old terminating state, the new terminal winner is allowed only if it is the same action or its reward improvement is proved by the analytic probability enclosure. If a fixed B violates that rule, the compiler rejects that B instead of changing its protection contract.

The joint squared displacement of B and Q must remain inside the original total radius. Final admission requires actual complete checkpoint forward, all-state exact policy noninferiority and positive root gain. The B-only exact-value ablation is reported for every candidate but cannot select or tune it. Both qualifying distinct families continue; identical B hashes are deduplicated.

The analytic enclosure is numerical for the admitted raw stored-table program and supplied public schedule. It is not uncertainty in an estimated market law. All old128 results are finite-domain development evidence, never a fresh-holdout claim.
