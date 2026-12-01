# A finite first-hit memory mechanism and its exact decision-value limit

Status: DRAFT. This is a new manufactured mechanism study, not evidence that a current Hepta checkpoint has a missing history variable. No original checkpoint, hidden array, graph or fresh-world result is an input to the proposed experiment.

## What is already correct in the original model

The authenticated fit53 parent has schema `joint-policy-v1`, a renewal core with 33 physical states, three stored generators, 12 transition tables, and a 43-public + 33-mass + 9-bank input to its 85→48→4 network. Its declared event is the sign at deadline 6. The bank forecasts endpoint threshold probabilities. The two refractory states and their endogenous recovery/reset dynamics are already present.

The original `NumpyPolicy.represent` replays causal observations, normalizes the physical filter after each observation, and builds the scheduled endpoint bank. Its 43 public features include sensor state, pending request, budget, charges and future public schedules. `OwnTableLaw` uses the stored transition tables, not raw physical parameters or a reconstructed matrix logarithm. These are source facts, not grounds for calling the old endpoint target wrong.

The original event-semantics study at commit 5669aa349fde9eb0b6692dbfaa55a1b9897f6e69 already compared 2880 endpoint/first-hit values and checked reset and sensor semantics. It is not rerun here. The current finite H49 alias audit also does not establish a history collision. A hypothetical current-state-only representation and the actual H49 must not be conflated.

## The new public task and information structures

Fix the two-state continuous-time Markov chain

\[
Q=\begin{pmatrix}-1&1\\1&-1\end{pmatrix},\qquad X_0=0,
\quad s=\log2,\quad t=2\log2.
\]

The event is now explicitly \(E=\{X\text{ has visited }1\text{ by }t\}\), a different target from the endpoint event. A terminal YES/NO answer earns +1 if correct and −1 otherwise. Every arm observes \(X_t\) for free. Before observing anything, it may choose SKIP or pay a fixed cost \(c\) to observe \(X_s\). The two preregistered costs are exactly \(1/8\) and \(1/4\). There is no sensor noise, failure, other fee, optional stopping or other action in this manufactured task.

The collapsed information structure supplies only the final physical state to its terminal head. The memory structure also retains the early observation. An arbitrary function, arbitrarily large neural network or randomized decision rule with only the collapsed input cannot distinguish two histories having the same final state. This restriction does not apply to a recurrent model or a model given additional history.

## An exact atom law independent of the new filter

The ordinary transition at \(s\) is

\[
P=\begin{pmatrix}5/8&3/8\\3/8&5/8\end{pmatrix}.
\]

History probabilities are products of entries of this matrix. No hit is possible only in history 00, with no-jump probability \(e^{-t}=1/4\). The complete joint atom law is therefore:

| History \((X_s,X_t)\) | No hit | Hit |
|---|---:|---:|
| 00 | 16/64 | 9/64 |
| 01 | 0 | 15/64 |
| 10 | 0 | 9/64 |
| 11 | 0 | 15/64 |

`independent_oracle.py` derives this law directly from the ordinary transition and survival probability. It does not import the event filter, its lifted transition or its conditional probabilities.

The history-aware optimal terminal rule says NO only on 00. Its value before READ cost is \(23/32\). If only \(X_t\) is retained, then \(P(E\mid X_t=0)=9/17>1/2\), while \(P(E\mid X_t=1)=1\). The best collapsed rule always says YES and has value \(1/2\). The information gap is exactly \(7/32\), independently of parameter radius or training effort within that information structure.

There are four deterministic SKIP terminal maps and sixteen deterministic READ terminal maps. The independent oracle enumerates all twenty, including both information structures, for each of the two costs: forty exact expected values. Randomized policies are mixtures of these policies and cannot exceed their maximum. This is a complete finite policy optimization, not a claim of zero optimization.

## The event filter retains physical resets

For a finite row generator Q and an event set A, let U be its complement. Retain states `(unhit,u)` for u in U and `(hit,x)` for every physical x. The lifted row generator is

\[
\widetilde Q=\begin{pmatrix}Q_{UU}&R\\0&Q\end{pmatrix},
\qquad R_{u,x}=Q_{u,x}\,\mathbf1[x\in A].
\]

Initial mass in A is placed in the hit layer at time zero. The hit layer keeps the full physical generator, including reset from 1 back to 0. The linear marginal map M obeys \(\widetilde Q M=M Q\). Observation likelihoods depend on the physical coordinate and multiply both layers before one common normalization. The joint state therefore has the same physical marginal, while retaining the conditional event probability.

For this task the state order is `(unhit,0), (hit,0), (hit,1)`, and the exact transition at s is

\[
J=\begin{pmatrix}1/2&1/8&3/8\\0&5/8&3/8\\0&3/8&5/8\end{pmatrix}.
\]

For a general u=exp(−s), its first row is \((u,(1+u^2)/2-u,(1-u^2)/2)\); the lower block is the ordinary transition. This establishes the closed form independently of a numerical matrix exponential.

After history 00 the joint posterior is \((16/25,9/25,0)\); after 10 it is \((0,1,0)\). Both physical marginals are the same point mass at 0. A linear YES score with weights \((-1,+1,+1)\) equals the exact expected YES reward. It says NO on 00 and YES on every other observed history, without neural backpropagation.

A physical reset can return to physical state 0 while the event remains true. A sensor-health repair likewise does not clear the event bit; the full repair action still advances physical time where its task specifies that. A new episode is a different operation with a newly declared prior: starting at 0 gives unhit0, while starting at 1 already counts as hit at time zero. The experiment does not reexecute an original Hepta REPAIR action.

## Three fixed arms and the cost decision

| Arm | Terminal features | Fixed YES-score weights | Gross SKIP value | Gross READ value |
|---|---|---|---:|---:|
| ENDPOINT_READOUT | Current-state one-hot | (−1,+1) | 7/16 | 7/16 |
| COLLAPSED_READOUT_EDIT | Current-state one-hot | (+1,+1) | 1/2 | 1/2 |
| JOINT_EVENT_LINEAR | Three event-filter components | (−1,+1,+1) | 1/2 | 23/32 |

These are three explicit public fixture heads, not edits to an existing 49-word head. The first arm intentionally uses an endpoint decision for the newly declared first-hit task. The second realizes the best possible collapsed decision. The third changes the representation and realizes the full-history optimum.

The joint arm chooses READ exactly when \(c<7/32\), with SKIP on a tie. For c=1/8 it achieves 19/32, exceeding the collapsed maximum by 3/32. For c=1/4 it chooses SKIP and achieves 1/2; forced READ would achieve 15/32. The two collapsed arms choose SKIP at both positive costs. No cost or parameter sweep is permitted.

## What the executable checks, and what it does not

The exact filter must reproduce the independent atom law. The forty-policy oracle must agree with the three-arm maxima and the fixed rational answers. Every policy value and all conditional records are retained, including a failed prefix. The exact result is saved before numerical-reference imports.

The unchanged 6418-byte original `ctmc_semantics.py` supplies `transition_pair` for just two numerical comparisons: physical 2×2 and joint 3×3 generators. Its old `known_answer_checks` is not called. The new reference duration is the fixed binary64 word `0x1.62e42fefa39efp-1`. A 64-term rational atanh series encloses log2; since both generator infinity norms are 2, exact transition time perturbation is at most twice the time error. Numerical Pade/positive-series agreement is checked at 2e−12. This numerical tolerance is not an outward-rounded certificate for floating arithmetic; the exact policy oracle remains independent of it.

The source rejects private inputs and original checkpoint schemas. It performs no new current-model forward, hidden-state construction, training, QP, fresh-world sampling or Hepta policy DP. It does perform eighteen public rational linear-head calls, six gross arm expectations, twelve cost-option values, forty policy-oracle expectations and the two numerical transition pairs. All are charged to one bounded owned process.

## A possible later Hepta extension, not part of this execution

The existing checkpoint stores generators, so a separately versioned event filter can in principle be constructed without fitting new physical parameters. For a single upper-boundary event on 33 states, the joint filter has 65 states. Two competing first-boundary causes require a none/lower/upper history label and 97 states; two independent ever-hit flags are a different target and need both flags, not the three-cause label. Survival mass must remain explicit.

The current table-based deployment does not read the stored generators. Deriving new augmented transitions from those generators establishes a new algorithm/numerical contract and cannot be advertised as original-table bit parity. Adding event channels to the 85-dimensional feature vector or bypassing a terminal output is an architecture change. The new three-component head cannot be inserted into an existing H49 head by relabeling it. A future actual-checkpoint study would need its own task schema, source/capsule agreement, whole model binding and independent quality comparison. None is authorized or implied by this mechanism study.
