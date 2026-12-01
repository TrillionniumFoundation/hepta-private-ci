# Coupled policy-difference enclosures on a shared weighted DAG

Status: mathematical derivation and source-design proposal only. No new guard
implementation, compiler, control, model evaluation, original-value dynamic
program, gradient, uncertainty estimator or random world was executed for this
proposal. The rational examples below are hand calculations, not additional
successful tests.

The completed predecessor remains unchanged: execution source
[2f9fafad152e523f456ec1b7f0dbbfc89c5d129c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2f9fafad152e523f456ec1b7f0dbbfc89c5d129c/qualification/wsp_robust_dag_guard_20261201),
with four controls and independent original-artifact readback retained at
[62300e2f053273d4cfc31bb951c1cd0f95d6e770](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/62300e2f053273d4cfc31bb951c1cd0f95d6e770/qualification/wsp_robust_dag_guard_20261201/evidence/actual_20261201).
Those controls qualify that predecessor, not this proposed refinement.

## 1. Precise shared-model premise

Let \(\mathcal M\) be one nonempty set of physical models. There is a common
finite state set, complete possible support, and topological order
\(0,\ldots,N-1\). For each \(m\in\mathcal M\), each physical state/action pair
has a single task reward and transition row
\[
r^m(i,a),\qquad P^m(i,a,j)\ge0,\qquad P^m(i,a,j)=0\quad(j\le i).
\]
Candidate E and KEEP K are fixed legal deterministic policies throughout this
set, including the same declared tie semantics. Their exact task values satisfy
\[
V_\pi^m(i)=r^m(i,a_\pi(i))+
          \sum_{j>i}P^m(i,a_\pi(i),j)V_\pi^m(j).
\]
Neither normalization nor contraction is assumed. A weight or row sum above
one is permitted. Initial-state comparison uses one fixed root.

“Same action” below means the same physical operation at the same complete
physical state, with the same successor-coordinate map, reward, fee and stopping
semantics in each model. Equality of caller action IDs, nominal arrays or neural
output labels alone does not prove this premise. A reward term depending on the
policy's weights beyond its selected action would require a different model
contract and cannot simply be canceled.

The existing guard's error and support declarations remain conditional. Neither
the old same-action interval-intersection check nor the proposed refinement
proves that the model set is jointly feasible, that it covers reality, or that
a neural argmax is stable over it.

## 2. Reuse the residual-aware predecessor certificate

The old certificate supplies exact saved values \(v_\pi\) and valid errors
\(e_\pi\) such that, simultaneously for every model and state,
\[
|V_\pi^m(i)-v_\pi(i)|\le e_\pi(i).
\]
These errors include the represented-value residual:
\[
\eta_\pi=\widehat r_\pi+\widehat P_\pi v_\pi-v_\pi,\qquad
b_\pi=e_{r,\pi}+E_\pi|v_\pi|+|\eta_\pi|,\qquad
e_{\pi,i}=b_{\pi,i}+\sum_{j>i}\overline P_{\pi,ij}e_{\pi,j}.
\]
They must be the completed certificate for these exact inputs and sources;
a freely supplied pair of error vectors is not a substitute.

Define
\[
D_i^m=V_E^m(i)-V_K^m(i),\qquad
g_i=v_E(i)-v_K(i),\qquad
I_i^0=[g_i-e_{E,i}-e_{K,i},\ g_i+e_{E,i}+e_{K,i}].
\]
Every \(D_i^m\) belongs to \(I_i^0\). Form \(g_i\) as the exact subtraction
of admitted saved words/rationals; a rounded difference needs its own error
bound. The refinement never removes \(\eta_\pi\) from these original errors.

## 3. Exact cancellation and a minimal one-pass refinement

At a state with \(a_E(i)=a_K(i)\) in the physical sense of Section 1,
the immediate rewards and transitions are the same quantities. Subtracting
the two exact Bellman equations gives
\[
\boxed{D_i^m=\sum_{j>i}P_{ij}^mD_j^m.}
\]
This also cancels a transition-weighted fee if it is the same actual fee term
under the same physical action and row. No stored-value equality or zero
residual is needed for this identity.

From the two admitted transition bounds form the common interval
\[
\begin{split}
L_{ij}&=\max(0,\widehat P_{E,ij}-E_{E,ij},
                 \widehat P_{K,ij}-E_{K,ij}),\\
U_{ij}&=\min(\overline P_{E,ij},\widehat P_{E,ij}+E_{E,ij},
            \overline P_{K,ij},\widehat P_{K,ij}+E_{K,ij}).
\end{split}
\]
The original necessary same-action check already requires \(L_{ij}\le U_{ij}\).
There is no extra upper cap of one. Every actual common transition is inside
this interval, although not every collection of interval entries need be
jointly realizable.

For \(0\le L\le U\) and an already valid child interval \([l,u]\), define
\[
\operatorname{lo}(L,U,l)=
\begin{cases}Ll,&l\ge0,\\Ul,&l<0,\end{cases}\qquad
\operatorname{hi}(L,U,u)=
\begin{cases}Uu,&u\ge0,\\Lu,&u<0.\end{cases}
\]
These are the minimum and maximum of \(pd\) on
\([L,U]\times[l,u]\). The endpoint signs are treated separately; a midpoint
sign is not valid when the child interval crosses zero.

Process states once in reverse topological order.

- Different physical actions: retain \(I_i=I_i^0\).
- Same physical action: with completed child intervals
  \(I_j=[l_j,u_j]\), compute
  \[
  J_i=\left[
       \sum_{j>i}\operatorname{lo}(L_{ij},U_{ij},l_j),
       \sum_{j>i}\operatorname{hi}(L_{ij},U_{ij},u_j)
       \right],
  \qquad I_i=I_i^0\cap J_i.
  \]
- An empty intersection causes refusal. Do not reverse its endpoints, replace
  it by zero, or treat an empty feasible set as an acceptance certificate.

At a terminal state with the same physical action, the empty sum is
\(J_i=[0,0]\). Identical policies at every state consequently yield \(D=0\)
throughout, regardless of the size of their separate errors, provided all
premises and arithmetic admissions hold.

### Proof and non-weakening property

Fix any \(m\in\mathcal M\). At the final state the preceding cases are immediate.
Assume the constructed intervals contain all \(D_j^m\) for \(j>i\).
At a different-action state, the original certificate gives \(D_i^m\in I_i^0\).
At a same-action state, every \(P_{ij}^mD_j^m\) belongs to the endpoint product
interval. Summing and using the exact cancellation identity gives
\(D_i^m\in J_i\). It also belongs to \(I_i^0\), so it belongs to their
intersection. Reverse induction proves validity simultaneously for every model.

No independence is used: transitions, rewards, later differences, and all
model parameters may be arbitrarily correlated. Bounding each term by an outer
rectangle only enlarges its possible set. Shared descendants and multiple paths
in the DAG do not invalidate the induction. They may make the interval bound
loose.

Moreover \(I_i\subseteq I_i^0\), hence the new root lower endpoint is at least
the old lower endpoint and its upper endpoint is at most the old upper endpoint.
Under a valid nonempty model set the intersection cannot be empty. An observed
empty intersection therefore signals a violated premise, inconsistent evidence,
or an implementation/arithmetic defect; entrywise interval checks alone do not
identify which cause applies.

The new lower endpoint has the same conditional decision semantics: positive
proves a positive task-value difference over the declared set, zero proves
noninferiority, and negative is inconclusive. An upper endpoint below zero could
mathematically establish regression over that set, but adding that public status
is outside this minimal API proposal.

## 4. Hand example with a strict improvement

Take two states \(0\to1\). At the root both policies choose the same physical
action with
\[
r_0\in[-1,1],\qquad p=P_{01}\in[2/5,3/5].
\]
At the terminal state E chooses an action of exact reward 1, while K chooses
an action of exact reward 0. Use nominal root reward 0 and transition \(1/2\);
saved vectors are \(v_E=(1/2,1)\), \(v_K=(0,0)\).
Terminal uncertainties are zero. Root reward errors are 1 for each policy,
transition errors are \(1/10\), and both upper bounds are \(3/5\).
All nominal residuals are zero.

The old guard gives
\[
e_{E,0}=1+(1/10)\cdot1=11/10,\quad e_{K,0}=1,\quad
\operatorname{lower}_{old}=1/2-11/10-1=-8/5.
\]
Yet \(D_1=1\), and the common root reward cancels:
\[
D_0=p,\qquad I_0=I_0^0\cap[2/5,3/5]=[2/5,3/5].
\]
The new lower bound is \(2/5>0\). No reward estimation, policy change or
true-value recomputation was used in this symbolic example. It shows that the
refinement can strictly certify a case where the old bound is inconclusive;
it is not an empirical result on any checkpoint.

## 5. Different actions: a valid optional extension

The minimal rule deliberately falls back to \(I_i^0\) at different-action
states. It therefore requires no newly invented cross-action coupling.

A later extension can use already justified bounds on the actual differences
\(\Delta r_i=r_{E,i}-r_{K,i}\) and
\(\Delta P_{ij}=P_{E,ij}-P_{K,ij}\), with exactly the same model set.
There are two exact identities:
\[
D_i=\Delta r_i+\sum_{j>i}
       \big(P_{E,ij}D_j+\Delta P_{ij}V_K(j)\big),
\]
\[
D_i=\Delta r_i+\sum_{j>i}
       \big(P_{K,ij}D_j+\Delta P_{ij}V_E(j)\big).
\]
Use \(V_\pi(j)\in[v_\pi(j)-e_{\pi,j},v_\pi(j)+e_{\pi,j}]\),
the refined child interval for D, and certified transition/difference intervals.
For a general signed product of intervals use the minimum and maximum of all
four endpoint products. Add interval endpoints, forming \(J_i^E,J_i^K\), and
intersect \(I_i^0\cap J_i^E\cap J_i^K\). Correlation between P and \(\Delta P\),
or between values and transitions, still does not require independence; each
summed interval is a conservative enclosure of its actual term. It can be very
loose, so retaining \(I_i^0\) in the intersection is essential to non-weakening.

If only the old individual intervals are known, safe difference intervals can
be formed by interval subtraction. For example,
\[
P_E\in[L_E,U_E],\quad P_K\in[L_K,U_K]
\ \Longrightarrow\
\Delta P\in[L_E-U_K,U_E-L_K].
\]
Likewise use \([r_E^--r_K^+,r_E^+-r_K^-]\) for \(\Delta r\).
These are consequences of the original simultaneous bounds, not new estimates.
Any tighter difference interval must carry independent justification that it
contains the actual difference for every member of the same set. Nominal
equality does not justify a zero difference interval. Possible
probability-weighted fee changes remain inside the reward-difference bound.

This optional extension is also only a derived enclosure pass. It has not been
implemented, selected for an actual protocol, or tested here.

## 6. Counterexamples to invalid shortcuts

### Nominal transition equality at different actions is insufficient

Take a root and a terminal of reward 1 for both policies; root rewards are zero.
The policies choose different root actions with the same nominal transition
\(1/2\), but each actual transition is allowed in \([0,1]\).
A common model may have \(P_E=0\), \(P_K=1\).
The child difference is zero while the root difference is \(-1\).
Replacing the root difference by \(P D_{\rm child}=0\) is false. The omitted
term \((P_E-P_K)V_K\) is exactly \(-1\).

### Equality of labels without equality of physical rows is insufficient

At one terminal state, let both supplied action IDs be 0, but suppose the
unmodeled semantics assign actual rewards \(-1\) to E and 0 to K.
Both nominal rewards may be 0 with overlapping declared intervals \([-1,1]\).
Interval intersections pass, yet the true difference is \(-1\), not zero.
This violates the common state/action reward-map premise. A model-set identifier
and overlapping intervals do not authenticate that premise.

### Nominal argmax agreement is insufficient

Suppose the two nominal heads choose action 0 at a terminal state, but an
admitted uncertain feature changes E to action 1 while K remains at 0.
If rewards of 0 and 1 are 0 and \(-1\), respectively, the true difference is
\(-1\). A nominal same-action cancellation would incorrectly return zero.
Fixed legal and tie semantics plus a true fixed-policy/stability claim are
therefore still required. A separate robust-control treatment of all possible
actions would be a different algorithm and is not supplied here.

### Endpoint signs and saved-value residuals cannot be dropped

With \(P\in[0,1]\), \(D\in[-2,-1]\), the product lower bound is \(-2\),
not \(0\). With a child interval crossing zero, lower and upper products must
use their own endpoint signs.

At different-action leaves the old residual counterexample remains in force:
E has nominal reward \(-1/8\), saved value \(+1/8\), error \(1/64\);
K has nominal/saved reward 0 and error \(1/64\). Omitting eta gives the false
positive \(3/32\), whereas the old exact residual-aware lower is \(-5/32\).
The new proposal leaves that different-action state at its original interval.
It does not turn the exact physical cancellation identity into permission to
omit residuals from unrelated states.

## 7. Cost, failure and implementation boundary

Given already authenticated predecessor envelopes, the minimal refinement is
one reverse-topological interval pass: at most two endpoint products per
declared later edge at a same-action row, plus interval additions/comparisons.
Dense inputs give \(O(N^2)\) rational operations and \(O(N)\) additional completed
interval storage, excluding retained input matrices and diagnostics. Arithmetic
bit complexity and possible overflow must be accounted for separately.

This is new certificate arithmetic. It is not zero computational work and should
not be reported as such. It does not recompute original policy values or optimal
values, call a head, infer a transition, differentiate a network, solve an
optimization problem, or change the policies. The optional different-action
version has a larger constant number of interval products per edge.

A future implementation may reuse the predecessor's checked-i128 primitive and
explicit representable domain. Every new subtraction, endpoint comparison and
product must remain checked. Intermediate overflow can conservatively refuse
even if a reduced mathematical result would fit. There is no approximate
fallback and no need to claim a host RN/gradual mode for integer decisions.

Budget failure, source/input mismatch, unknown support, missing physical
same-action semantics, empty interval, or arithmetic failure must return no
new coupled certificate. Retain completed rows and a separate stage record.
An already valid predecessor certificate may remain available as its original
artifact, but a failed refinement must not be relabeled successful or used to
bypass its execution/cleanup gate. Production authorization stays false.

No inference from raw neural weights, no empirical er/E coverage, no prospective
quality claim, and no change to the existing 85-feature/H49 state schema follows
from this derivation.

## 8. Scope of the peer check

A separate source-independent hand review checked the minimal two-node
calculation, the common physical successor-map condition, the two endpoint-sign
rules, and the intersection/non-weakening argument. That review executed no tool
arithmetic, control, original data or model. It is not qualification of a new
Rust implementation. The optional different-action formulas are stated with
their own assumptions and remain source-design mathematics.
