# New computation of the original Fit53 affine system

This stage exists because the original hidden representation, model and graphs
were recovered, but the old constraint-identity/RHS/optimizer archives were
not. It is a separately measured computation, not a replacement historical
receipt and not a replay of the missing optimizer vector.

The scientific sources remain draft until the protocol says
`FROZEN_FOR_ONE_LOCAL_STUDY`. The private request names the immutable original
input root and a fresh output directory. Original arrays and newly derived
arrays stay private. This directory publishes source, commitments and safe
scalar evidence only.

## One bounded chain

1. Authenticate the original 412,929-byte protocol, original model/H, all 32
   graph files, each state order, and the corresponding original hidden slice.
2. Compute 32 new cached-head forwards with the unchanged original score
   function. There are no hidden forwards, new worlds, training batches or
   model edits.
3. Compute the exact fixed-B Bellman policy from the stored dyadic graph,
   with the original lowest-action-index tie rule. Only the existing winning
   terminal and legal continuation actions are available to this optimum.
4. Use the unchanged original policy-cell builder to derive A and its
   directed inner/outer right-hand sides. Preserve every completed world's
   numerical snapshot before proceeding to the next world.
5. Require complete equality with the earlier recorded A, outer-RHS,
   row-identity and parent-Q word hashes, dimensions, and original exact
   radius. Any mismatch stops before a numerical solve.
6. Only after those gates and a fresh budget check, search one new nonnegative
   multiplier direction on the already selected 46-row subset. Independently
   check the resulting exact Cauchy certificate and rehash every original
   input. No parameter vector is edited.

The old optimizer vector is neither an input nor an output. Numerical
convergence is not a proof. A positive exact certificate concerns only the
recorded affine subset and the original radius. Historical loss-classification
or owner provenance is not recreated, so this stage by itself asserts no new
value-loss lower bound, incumbent optimality gap or end-to-end model gain.

## Reusable targets, with a precise rounding convention

Each private `WORLD_<index>.npz` retains raw and aligned continuation targets,
original score words, optimal action indices, fixed-terminal winners, and the
world's affine arrays. Illegal continuation targets are zero placeholders and
must be excluded by the original legal mask in any downstream objective.

The raw target is `float(Q*_B)`. The aligned target is a **single** rounding of
the exact rational `Q*_B + Fraction(T_B) - r_B`. It is not computed by several
rounded floating-point additions. The existing mathematical score construction
is documented in [PR 7427](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7427),
commit `a62281bd48eabe6b3afedce0f710fe5617740972`,
`qualification/wsp_renewal_transfer_limits_20261129/THEORY.md`, section 6.
This implementation uses its kappa=1 case and does not claim a new theorem.

Rounding the target, projecting it into a shared head, or enforcing the finite
parameter ball can change actions. A downstream model-quality experiment must
therefore evaluate the actual serialized candidate using the original score
and policy evaluator; the target's exact policy theorem does not substitute
for that evaluation.

## Sources, process and cost

`SOURCE_MAP.json` gives exact public Git objects for unchanged dependencies.
`fixed_b_targets.py` and `run.py` are the new modules in this stage. The dual
proposal/checker comes from PR 7643; the cooperative single-Python owner comes
from PR 7648. All dependency files must be materialized with the exact byte
counts and SHA values in `PROTOCOL.json` before the owner may launch.

The owner is for reviewed science code that does not spawn processes. It is
not a general sandbox. It requires actual pidfd/wait4 reaping and ECHILD before
reading the complete output tree; a live or unexpected child does not qualify.
It archives completed failure prefixes as well as successes and checks every
archive member's whole bytes. Complete waited child cost, owner packaging cost
and the outer exit are retained separately. The body's 110 CPU/125 wall limits
and the enclosing 120 CPU/150 wall envelope do not claim to measure an
unobserved interpreter-exit tail.
