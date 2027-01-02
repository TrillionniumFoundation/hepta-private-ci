# Three-observation stopping baseline under the unchanged objective

This is a directly authored finite-state policy and a numerical loading contract. It is not a trained foundation model or a production selection receipt.

Both this baseline and the [long-term candidate](../hcsn_lattice_stopping_20261231/HEAD.json) use a fixed hidden binary state, initial belief 1/2, independent observations with correctness 3/4, no state changes, unit reward for a correct terminal prediction and observation cost **1/64**. The objective is the complete episode return

\[
J_\pi=\mathbb E[\mathbf 1\{a=Z\}-N/64].
\]

The baseline's maximum of three observations restricts its policy. It does not change the objective, discount or observation price. All its episodes terminate within that limit.

## Authored policy and exact value

Observe twice. If the observations agree, predict that state immediately. If they disagree, take one final observation and predict its state. The finite-horizon Bellman recursion with terminal-first ties verifies that this policy is optimal among policies using at most three observations from the declared initial belief.

The first two observations agree with probability 5/8. Therefore
\[
\mathbb E[N]=2+3/8=19/8,\qquad
P(\text{correct})=27/32,\qquad
J_{\rm baseline}=27/32-(19/8)/64=413/512.
\]

The long-term candidate has success probability 27/28 and expected observation count 39/7, giving value 393/448. Its exact supplied-law advantage is
\[
393/448-413/512=253/3584.
\]
It spends 179/56 additional expected observations. The improvement comes from the success/cost tradeoff under the same target and price.

These are mathematical expectations under the declared model. They are not measured device-task gains, independent production outcomes or a license to claim general RSI.

## Explicit clocked states

The artifact has eight states. A belief of 1/4 after one observation requests another observation; the same belief after three observations terminates. These states cannot be collapsed into one belief-only index.

The typed Rust reader checks the complete canonical document, immutable content pin, unchanged objective and law, observation counts, transitions, terminal values and exact recursive equations for value, success and remaining steps. It rejects unsupported states. The comparison helper requires the exact objective digest; a separately valid candidate with price 1/63 is rejected.

The numerical output and pure transition helper grant no action authority and do not attest observation provenance. Separate artifact owner admission, signed independent evaluation, authorized selection and next-process use are still required.

## Reproduction

The parameters in HEAD.json are directly filled by tools/hcsn/stopping_three_step_20261231/author.py. It performs no fitting or optimization. verify.py independently runs a rational Bellman calculation to check the supplied artifact. The Rust fixture is byte-identical to HEAD.json.
