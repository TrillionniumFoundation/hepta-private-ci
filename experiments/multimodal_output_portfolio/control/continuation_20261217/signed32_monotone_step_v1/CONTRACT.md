# Signed32 promises / monotone-step local shadow — frozen implementation contract

Status: proposed source; no AST, Rust compilation, test, formatter, H process, model, solver, CI or ref operation was performed. ROOT must review and run a normal whole-crate gate before treating this as implemented behavior. This is one local supplied-candidate verifier, not a Bellman optimizer or an owner route.

## Fixed source and minimal change
Baseline is research commit 38a12d6bd2631c18ff9316236b129301fe766b10. Applicable root AGENTS is faa57cc0db48123e1011f1eb47692cd3bbbcfc3a; the three nested AGENTS and both proposed new paths returned normal NOT_FOUND at that commit.
The original monotone module is f9d10d723ffdb29c597144fb7dd410d9edad1923, affine module 1504ec8113fdb711c79f2dd6a654448e18d07fd4, and lib preimage 6057be18fc410e4b68caa5a53d697c16590ad968. Cargo d92d388b0c5bd29552ed0b2719551af973b5cfc4 and BUILD 61062234fe806ebb92fef76eb2f0d598295eed35 are unchanged.
Two independent new Rust files plus six added lib lines are the entire product delta: 206 core lines, 293 test lines, one private module and five explicit exports, +505/−0. No dependency, owner, old evaluator, production routing or existing test changes.
Source and complete postimages are separately pinned in DELIVERY. Exact delta contains the whole new files and two unique sequential ASCII replacements; PATCH is a complete unified rendering. Source preimages must still match at actual application.

## Exact represented promise contract
Let S=2^16, Q=2^32. The existing original request owns the only atom law. It validates 1..128 atoms, dimensions 1..4, fixed known duration, full moments, nonnegative utility tilt, exact physical mass sum S, original fee evidence, interval/domain and digest conditions.
Each supplied successor aligns to one original atom by position and exact atom_id, including zero-mass atoms. Arrays require all 32 rows. For every row r, parent raw b_r and child raw a_ir must belong to [−Q,Q]; these define signed values in [−1,1] only in this new represented data domain.
The verifier forms E_r=Σ_i p_i a_ir and N_r=E_r−S b_r using checked i128 multiplication, addition and subtraction. It accepts these rows iff every N_r≥0. The receipt gives E_r and N_r with exact common denominator SQ=2^48. No mean is rounded to Q32.
Because p_i≥0 and Σ_i p_i=S, every partial weighted sum has absolute value at most SQ=2^48. Also |S b_r|≤2^48, so |N_r|≤2^49. Defensive Arithmetic errors remain; no proof relies on machine overflow wrapping.
Negative probabilities cannot inhabit the existing u32 field. Out-of-range u32 values (including u32::MAX) and invalid total mass are rejected by the original evaluator. This API adds no serializer or alternative probability representation.

## Physical law, public aliases, cost and priority
The ORIGINAL monotone evaluator runs FIRST on the borrowed unchanged request. Its complete error value is wrapped as Step before any new wrapper validation. It remains the sole law/moment/fee validator, including Unknown/Pending evidence on zero-probability atoms; this module does not normalize beta, fees, probabilities or innovations.
New checks then cover successor count, checked total history length, two nonzero identity commitments, parent domain, each atom binding/child domain/public alias, then all 32 inequalities. No weaker copy of the old parser is introduced.
All physical probabilities enter promise sums. In particular μ>0 with Γ=0 cannot be discarded or reweighted. The monotone utility result still uses its original positive tilted kernel internally. The two measures serve different obligations.
For aliases within this supplied local request, exact public successor byte equality forces equal 32-component promises AND equal ORIGINAL continuation intervals. The comparison precedes right-fee subtraction; different known hidden right fees may remain in the same public class and are settled by the original joint law.
Public-history vectors have checked_add total length ≤4096 before borrowing or comparing their contents. Their BTreeMap keys borrow slices without cloning. Parent history retains its separate original 4096 limit. At most 128 distinct declared public successors are returned. This local check does not compare aliases across separate calls or authenticate that declared bytes are truly observable.
The original known-duration profile and its right-fee/new-left-fee timing are untouched. No extra positive-time audit step or random-duration aggregation is introduced. STOP/terminal settlement and suffix feasibility remain caller obligations.

## Bounded identity and output
The new request digest binds a versioned profile, original monotone input digest, promise_semantics_digest, public_information_digest, ordered parent promises, ordered atom identities, framed successor bytes and ordered child promises.
The semantics digest declares the ordered 32 rows, units, thresholds, initial-scope and settlement rule. The public-information digest declares the observer convention. Nonzero digests are commitments, not proofs of truth, measurability or unchanged implementation binaries.
At maximum shape the new request digest buffer is 41,906 bytes; the new evidence buffer is 1,135 bytes. The row arithmetic has at most 4,096 multiply-adds, plus 32 threshold comparisons; borrowed alias lookup is bounded by 128 keys and 4,096 total key bytes. Old bounded evaluator work/allocation is additional and unchanged.
The full native monotone receipt is moved into the new receipt without rewriting values, Z, remainder, fees, iterations or evidence. Its continuous-model, continuous-discretization, critic and owner uncertainty fields stay as returned: all four are None in this fixed source. The outer authority is DENY_ALL, independently of the embedded DENY_ALL.
Hash equality is only represented input/evidence identity. Backend correctness, observed terminal quality, policy reachability, cross-node global consistency and continuous error remain unknown. No rational experimental threshold is silently rounded or claimed equivalent to a Q32 threshold.

## Eight meaningful regression leaves (source only, not executed)
1. Native full receipt equality, analytic +13/32→+1/4 root, all four None, outer DENY_ALL and complete borrowed input equality.
2. Four-dimensional 16-atom exact covariance law: a positive-physical, zero-tilt atom contributes −1/16 to row 7; parent 0 rejects, parent −1/16 passes.
3. Equal public bytes allow different right fees when original continuations agree; unequal promise or original continuation rejects.
4. Every one of 32 rows detects decrease, with endpoint equality and the exact maximum 2^49 nonnegative margin.
5. A 1/4 versus 3/4 physical law with variance 3/16 yields an expectation of 1/(4Q), retained exactly rather than rounded to one raw Q32 unit.
6. Missing/extra successors, exact 4096 versus 4097 total bytes, both signed extremes/out-of-domain promises, and atom-position mismatch.
7. Original random-duration, invalid-probability and Pending/Unknown zero-mass fee errors retain precedence over malformed wrapper metadata.
8. Declared semantic/public identity and actual successor data alter wrapper identity; consistent atom/metadata reordering preserves numeric values but changes strict ordered identity; missing commitments reject.

The implementation closes the local arithmetic and same-public-data connection from final proof d625ae81e3aab75f5832357b98b4b749754456ab. It does not instantiate the proof's terminal truth, feasible child strategies, joint posterior, initial population allocation, full-history dynamic program or shared-network composability assumptions. An eventual whole-crate gate must include all old tests and these eight leaves; no such result is prefilled.
