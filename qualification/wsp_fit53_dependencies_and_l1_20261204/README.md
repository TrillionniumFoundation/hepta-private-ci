# Actual fit53 dependency qualification and exact Belief-edit bounds

This archive closes two narrow questions left after the actual fit53 B49
qualification in PR #8007. It adds evidence and reproducible proof code, with
no production code, active checkpoint, model deployment or training change.

## Which parameters actually affect the replay?

The exact existing Runtime commit is
`1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414`; the unchanged CI executable has
SHA-256 `7bf3ea2506fd580ffd8849f3dfe26ce931578a9a2bb264977584aec5ee95c238`.
Its actual fit53 checkpoint is a 384,444-byte JSON artifact with SHA-256
`d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c`.
The 419,464-byte artifact mentioned in the earlier owner qualification is its
safetensors container, not the JSON length.

The reviewed computation uses stored transition/confusion matrices. Raw,
physical, generator, optimizer-constraint, nominal-raw and parameter-count
annotations do not enter the numerical path. Structural induction over the
causal state and finite teacher recursion proves noninterference when only
those annotations change, conditional on admission and completion in the same
arithmetic environment. This is a fact about the implemented replay, not a
claim that inconsistent annotations define a valid physical reset process.

Before executing new replays, the plan, source, original inputs, target
contract and full executable were frozen. Ten actual read-only MCP calls
covered five fixed variants in each of the two disclosed worlds and eight
traces per call. Both annotation controls preserved every returned row byte.
The single WAIT-bias control changed all eight WAIT scores per world while
preserving the protected outputs. The transition-mixture control changed
seven mass rows per world. All inputs and executable were unchanged after
execution. The terminal successful durable process took 19.422640 seconds.

The full transcript and ten complete replies are in the separately retained
308,332-byte private archive, SHA-256
`391a1db5cc6a2d71a4e7b478be78f9955e708592547487705bd5718826ae6cfd`.
Its manifest checks all 19 source/result files. This public review archive
contains the frozen program, plan, proof, summary and execution receipts;
it does not duplicate full private checkpoint or activation data.

The target is the sign of the latent state at deadline six. REPAIR repairs a
sensor flag. Neither is a First-Passage target or latent physical Reset.
Physical-parameter editing therefore requires a separate dependency-aware
transaction that regenerates and verifies derived transition tables. This
probe does not implement that transaction or qualify any quality improvement.

## How close is the accepted Belief edit to minimum change?

The actual previously accepted candidate changed 12 of 49 permitted Belief
coefficients, leaving 4,275 other network words and all non-network fields
unchanged. It matches the fixed structural target on all 792 complete states;
that native experiment is not repeated here. The original-margin linear
envelope has 1,018 affine action constraints, L-infinity bound 16 and L1 bound
128. The acceptance margin is delta = 2^-20.

For any nonnegative multiplier vector y, exact weak duality gives the lower
bound

    L(y) = -b^T y - 16 sum_j max(0, |(A^T y)_j| - 1).

The residual penalty is essential: floating NNLS displayed zero stationarity
residual, but the exact decoded words have a nonzero residual. One NNLS call
proposed 12 multipliers; it neither reran the candidate LP nor trained a model.
All inputs, multipliers, constraints and candidate coefficients are interpreted
as exact rational values. The candidate is feasible for the original delta
envelope and is not strictly feasible for every internal 2*delta inequality.

| Quantity | Rounded display; certificates retain exact fractions |
| --- | ---: |
| Lower bound L | 4.06960242138376 |
| Actual candidate L1 upper bound U | 4.0697250816335755 |
| U - L | 0.00012266024981554807 |
| (U - L) / U | 0.00003013968937830872 |

Thus the remaining certified gap, normalized by the candidate cost, is at
most about 0.003014%. This applies to the declared sufficient affine action
class. It does not establish the smallest number of changed words, minimum
norm over every native sigmoid program, the best neural policy, generalization,
or NDU/net-market optimality.

The primary certificate took 2.288299 seconds. A separately frozen independent
implementation used only standard-library exact arithmetic, reconstructed all
792 domains and 1,018 inequalities from retained native threshold words,
checked actual model words and protected coordinates, and reproduced every
fraction exactly in 0.534321 seconds. It imports neither the primary checker
nor SciPy and performs no optimization. Both implementations preserve the
failed stricter 2*delta feasibility result. The audit is retrospective proof
of an already disclosed fixed candidate, not a new blind evaluation.

## Reproduction and limits

Run `python verify_archive.py` for complete archive integrity and consistency
of the published exact bound. Full numerical reproduction additionally needs
the private, individually pinned inputs named in the two PLAN files. The
independent audit and original source include their exact invocation contracts.
The full private dependency transcript and the B49 source artifacts are
retained separately; absence of those inputs is not treated as a passed replay.

The dependency probe, certificate construction, independent proof and existing
native policy qualification are distinct pieces of evidence. There are zero
new gradient updates, zero new candidate-model LP solves and zero new policy
quality claims in this follow-up. Repository CI remains a separate gate.
