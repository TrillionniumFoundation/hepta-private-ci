# Independent review of the harmonic policy-improvement certificate

Reviewed final proof:
`46e802f6b1fd8e4c9ab44efccccd907140e19038d3ad454ba544fa3d5bae514f`.
Reviewed and independently executed source:
`a30cee406362abefb07408aedc85df9f2b56512760097fd2c731a6c56c5e4383`.
The original source and original result were not edited.

## Algebra and scope

The divided-difference identity is correct. Both reciprocal denominators use
the candidate sigma kernel; one evaluates the old continuation and the other
the new continuation. Writing beta*K/(q_old*q_new*U_old*U_new) with these
definitions gives the exact difference of the two harmonic backups. Replacing
either kernel by the old policy would generally be wrong. The coefficient is
nonnegative, and the forward expansion telescopes because the terminal payoff
is common to both policies.

At a candidate STOP node the residual is g-U_old and the propagation row is
zero. No future value or additional STOP cost is silently propagated. The
divided-difference weights need not sum to one and depend on both true value
functions, so the identity is not a claim that a fitted old critic suffices to
compute them. Its local limit agrees with the independently reviewed absolute
adjoint beta*K/(q^2*U_next^2).

The sufficient improvement argument is valid on the candidate's reachable
subtree: nonnegative true residuals there imply a nonnegative root difference,
and nondecrease at those reachable nodes. A statement about every possible
initial state requires the residual condition on every such state's reachable
subtree, rather than only the subtree of one fixed root. The executed reference
checks all finite states and therefore satisfies the stronger version.

The finite-H induction is valid for exact maximization over the complete
declared action class followed by exact policy evaluation. After one round the
last decision stage is optimal; each additional round makes the preceding
stage optimal while preserving the later optimal values. This does not apply
to an incomplete candidate set, a constrained shared neural actor, or H SGD
steps.

## Boundary found in the initial prose and now repaired

The initial general statement that a pure-action greedy search can always
select the previous policy was too broad if the previous policy is mixed and
the action coefficients differ. The actual 64-model reference already uses
common i/beta and was not affected.

For the explicitly declared mixed-policy operator that averages i, beta and q
separately, the two pure triples

\[
(i,\beta,q)=(1/10,9/10,1),\qquad(9/10,1/20,1/2)
\]

both have value 1. Their equal mixture has i=1/2, beta=19/40, q=3/4 and value
17/15. Replacing it by a pure action loses 2/15. This is an exact hypothetical
profile counterexample, not a claim about the already registered neural
profile.

The final proof now explicitly keeps the previous complete mixed policy as an
admissible candidate. It permits reduction to pure actions only under the
stated common-i/beta joint-kernel condition, and separately restricts the
H-round optimality claim to exact maximization over the full action class.
These repairs close the prose ambiguity without changing the valid source or
its results. The independent exact calculation is preserved in
`harmonic_policy_mixing_boundary_independent_control_check.json`, SHA
`0ce12df90ccfe6abd43dbe06db3aaedfc6c97a3b5f5c5895b01064b03c2dab4c`.

## Critic intervals and logarithmic propagation

The reciprocal interval direction and conservative improvement test are
correct. A multiplicative value interval implies the same symmetric factor
around the approximate reciprocal moment. Hence the candidate lower bound is
i+beta*exp(-epsilon)/q_hat, and comparing it against the old current upper
bound exp(epsilon)*U_hat is sufficient. Keeping the old policy when the test
fails prevents an uncertified replacement. This requires an actual uniform
certificate on the needed states; average fitting loss does not establish it.

The log Jacobian is kappa times the normalized reciprocal-value tilted kernel.
Integrating along the log-continuation line segment gives a nonnegative
propagation matrix with row sum bounded by the supremum kappa on that segment.
The final text explicitly requires epsilon_t>=0. That sign is needed when
propagating a negative lower-error bound using an upper bound on row sums. The
result does not turn a noisy action maximum into an unbiased Bellman value.

The finite-query Hoeffding/union construction is a sufficient probability
certificate under its stated independent bounded sampling assumptions. The
text appropriately excludes unrestricted adaptive queries, an unverified PRNG
independence claim, and a native continuous-state uniform critic certificate.

The planner-cost condition is also necessary and correctly stated: all
planning, state cloning, candidate generation and codec work must be charged
to the policy being compared. After resource use, comparing to an untouched
full-budget baseline would compare different states. Updating the generator
or encoder invalidates an old kernel/critic certificate unless a new error
argument is supplied.

## Actual independent execution

The following command was executed with a new output filename:

```bash
python -B harmonic_policy_improvement_reference.py \
  --output harmonic_policy_improvement_independent_control_results.json
```

The new output is byte-exact to the original result:
`43ad245485f290deb2c62cfc7609166e8a2aa23072c6780dad30dd4f984a62be`.
It reproduces 384 nodewise policy-difference identities, 1,152 nonnegative
greedy residuals, 64 complete H-round matches to Bellman, 768 critic interval
action bounds, 354 certified changes, 64 globally nondecreasing conservative
finite policies, and 58 counterexamples to physical-visitation expansion.

There were zero neural calls, random draws, optimizer updates, or formal
TRAIN/DEV/TEST use. No blocking mathematical or implementation error remains
in this reviewed finite scope. Actual native planning cost, critic coverage,
continuous-state control, and generator-training guarantees remain separate
tasks.

## Final wording pin

After this review, the author also made the reachable-subtree scope explicit
in section 3: the root and covered reachable nodes are guaranteed to improve;
uncovered unreachable states are not additionally guaranteed. The final proof
SHA is `4e17611692ffc2a99b655a4c83dbc0557168389f182fdaf521e5136ec905cae3`.
This is a wording clarification matching the reviewed argument. The v1 source,
original result, and independent result retain their identities above; no new
reference execution was needed or performed for this wording change.
