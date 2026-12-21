# Independent finite-policy and exact-fit analysis

This document and `analyze_policy_class.py` are a recovery revision reconstructed
after the cloud workspace disconnected. They are not claimed to be byte-identical
to the previous files. The new analysis must run on actual retained evidence and
records its own source SHA256. A historical PASS is never copied into its output.

The script uses only Python's standard library and imports neither the experiment
driver nor the other verifier. It enumerates all 32 memoryless deterministic
five-bin policies on all 697 instructions; replays every stored training row with
its prescribed task stream, policy, label and transition; recomputes every
population outcome; and checks every fitted parameter with scalar rational
elimination. Both complete-candidate gates and rejection state preservation are
checked against the actual installed parent.

## Reproduction and evidence ownership

Run from the repository root, after generating the frozen protocol's evidence:

```sh
python experiments/trace_useful_learning_v2/closed_loop/analyze_policy_class.py \
  experiments/trace_useful_learning_v2/closed_loop/evidence
```

The default output is `evidence/policy_class_analysis.json`. It records the new
analysis source identity, archived protocol/driver identities, manifest and summary
identities, every study identity, all fitted solutions, ranked policies and
recomputed costs. Identical reruns are idempotent. Different existing output is
preserved; choose a fresh `--output` when changing source or inputs. Original
training/evaluation evidence and the other verifier's output are never modified.
Checks use explicit exceptions, so Python's `-O` cannot disable them.

The recovered driver remains pinned to SHA256
`156c2692236fd284fd59e702f509b3035f815c2dd7d95f64ae7e96c58ae9a914`,
and the protocol to
`6121b893103771312f59dc5a060c6b491ebb71e4da148e155f1c6e2ff3a84529`.
The analyzer validates these identities from the archived bytes before checking
the studies. Times and host-dependent study hashes can differ on a new run; the
fresh results carry those fresh identities.

## Scalar rational solution, independent of matrix elimination

For each action, let n_j count observations in feature bin j, s_{ja} count target
action a, N=sum_j n_j and Q=2^24. Recorded prior coordinates p_{ja},p_{ba} are Q24
integers. With lambda one, the normal equations in Q24 coordinates are

\[
(n_j+1)w_{ja}+n_jb_a=Qs_{ja}+p_{ja},\qquad
\sum_j n_jw_{ja}+(N+1)b_a=Q\sum_j s_{ja}+p_{ba}.
\]

Eliminating the five feature coefficients gives

\[
b_a=\frac{Q\sum_j s_{ja}+p_{ba}
-\sum_j n_j(Qs_{ja}+p_{ja})/(n_j+1)}
{1+\sum_j n_j/(n_j+1)},\qquad
w_{ja}=\frac{Qs_{ja}+p_{ja}-n_jb_a}{n_j+1}.
\]

The denominator is positive. `fractions.Fraction` evaluates both action solutions
for all 100 fits in the frozen twenty-seed protocol. The script reconstructs each
integer normal residual and checks recorded parameters within 0.500001 Q24 units
of this independent exact optimum. It checks every coordinate, not just the
policy's resulting actions.

Writing e for recorded Q24 coordinates minus the exact solution, the exact
original objective excess is

\[
\frac{e^\top(X^\top X+I)e}{Q^2}
=\frac{\sum_j n_j(e_j+e_b)^2+\sum_j e_j^2+e_b^2}{Q^2}
\]

per action. If r=(X^T X+I)e, the matrix's smallest eigenvalue is at least one, so
the gap is at most sum(r^2)/Q^2. Both the exact gap and the recorded bound are
checked. These are checks of the recorded rounded fits; they do not establish a
universal float64 solver error bound.

## Complete five-bin deterministic policy class

Every frozen affine head induces one binary action for each of four main-path
bins and the recovery bin. Conversely, bounded affine logits can represent every
such assignment. There are exactly 2^5=32 behaviors, with no additional memory
or access to the instruction or exact position.

The task's instruction subset T has size k uniform on {0,1,2,3}, and positions
uniform among subsets of that size. Loss is
0.9(1-progress/16)+0.1 actions/24.

For (0,0,0,0,0), any instruction causes an unrecoverable stall. Success is 1/4,
expected actions 22, and expected completed position is

\[
\frac14(16+15/2+14/3+13/4)=377/48.
\]

Population loss is therefore 4223/7680. For (0,0,0,0,1), each instruction requires
one recovery action; 16+k<=19<24 actions finish every task. Mean actions are 35/2
and loss is 7/96. Both policies have teacher-state action error E[k]/16=3/32.

### Unique optimum in this class

Let S be the main positions assigned action one; s=|S| belongs to
{0,4,8,12,16}. With recovery action one, completion needs |S symmetric_difference T|
extra actions.

- For s=4, every task finishes within23 actions. Mean mistakes are
  s+E[k]-2sE[k]/16=19/4, giving loss83/960, above7/96.
- For s>=8, mistakes are at least s-k>=5>k. Each task costs more than under s=0
  or exhausts its budget. An unfinished task has loss at least5/32, above every
  task loss of (0,0,0,0,1).
- With recovery zero and s>=4, S cannot equal a task of size at most3. An
  unrecoverable error is inevitable, again giving loss at least5/32.
- The remaining all-zero policy was evaluated above.

Thus (0,0,0,0,1) is uniquely optimal in this finite class. The script determines
the ranking by actual enumeration rather than hard-coding the answer.
A full-observation expert needs16 actions and loss1/15, leaving a1/160 cost gap
even for the best five-bin policy.

This exact analysis concerns a public specified simulator. It establishes no
LLM learning result, learned representation, arbitrary-policy optimum, native
deployment, independent real-user evaluation or production reward authority.
