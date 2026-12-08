# Changing versions: conditional tracking and switching counterexamples

This extends the fixed-version analysis in `README.md`. It is an exact
mathematical diagnostic, not a certificate extracted from a real neural cell.
The frozen JSON plan has SHA-256
`8824b7a951a0ee8fbeacac9a413d364bbe82559735d7f63c2fd84052a7584775`.
`switching.py` checks these exact bytes. Some formulas describe fixed examples
rather than configurable parameters; a plan change requires code/plan review.

## 1. Separate stable versions need not be stable when switched

Consider

\[
A_1=\begin{pmatrix}1/2&2\\0&1/2\end{pmatrix},\qquad
A_2=\begin{pmatrix}1/2&0\\2&1/2\end{pmatrix}.
\]

Each has eigenvalues 1/2 and a weighted maximum-norm certificate with
kappa=3/4: weights (8,1) for A1 and (1,8) for A2. These are different norms.
Alternation gives

\[
P=A_2A_1=\begin{pmatrix}1/4&1\\1&17/4\end{pmatrix},\qquad
P\mathbf1=(5/4,21/4)^T\ge(5/4)\mathbf1.
\]

Since P is nonnegative, induction gives P^n*1 >= (5/4)^n*1. Both coordinates
grow without bound at pair boundaries. After ten prescribed pairs the exact
state is `(956722026041/1048576, 4052739537881/1048576)`.

Common positive weights would require 2*v2 <= (kappa-1/2)*v1 and
2*v1 <= (kappa-1/2)*v2. Thus kappa>=1/2 and
4 <= (kappa-1/2)^2, impossible for kappa<1. Individual strict certificates
do not establish stability under arbitrary version switching.

With changing norms, define c_t = sup_z ||z||_(t+1)/||z||_t. The recurrence
instead contains c_t*kappa_t. For weighted maximum norms,
c_t=max_i(w_(t,i)/w_(t+1,i)). A common norm sets c_t=1. Otherwise, decay of
initial error needs decaying products; persistent drift also requires bounds on
the corresponding product-tail sums. Translating changing-norm bounds back to
one physical norm requires uniform norm equivalence, which a finite family of
fixed positive weight vectors has automatically. Arbitrarily rescaling weights
could otherwise hide growing physical error.
For this particular two-matrix example c<=8: eight fixed-map updates between
switches give the sufficient block-boundary factor 8*(3/4)^8=6561/8192<1
around their shared zero fixed point. This is a conditional calculation for
these supplied matrices, not a universal eight-tick rule for Hepta.

## 2. Tracking a moving fixed point

Assume every F_t maps the same nonempty complete domain D into itself, with
one fixed norm and contraction constants kappa_t<1. Each has a unique fixed
point p_t in D. For synchronous updates x_(t+1)=F_t(x_t), define

\[
e_t=\|x_t-p_t\|_v,\qquad d_t=\|p_{t+1}-p_t\|_v.
\]

The triangle inequality and contraction give

\[
e_{t+1}\le\kappa_t e_t+d_t,
\qquad
e_t\le\left(\prod_{i=0}^{t-1}\kappa_i\right)e_0+
\sum_{j=0}^{t-1}d_j\prod_{i=j+1}^{t-1}\kappa_i.
\]

If kappa_t<=kappa<1 uniformly and d_t<=d, then

\[
e_t\le\kappa^t e_0+\frac{d(1-\kappa^t)}{1-\kappa},
\qquad\limsup_t e_t\le\frac d{1-\kappa}.
\]

`tracking_envelope` evaluates the finite recurrence with exact fractions;
it does not establish these assumptions for a neural model or state owner.
In the positive example both matrices satisfy A*v<=3*v/4 for v=(2,1).
Their maps are centered at p_t=(t/8,t/16), so d=1/16 and the limiting
tracking bound is 1/4. The 128 updates obey every finite bound.
Matrix switching on the unbounded domain R^2 generally gives no finite
uniform operator-change bound; this example uses known fixed-point drift.

## 3. Operator change has two amplification factors

If additionally

\[
\sup_{x\in D}\|F_{t+1}(x)-F_t(x)\|_v\le\varepsilon,
\]

comparison under F_(t+1) gives
d_t <= epsilon/(1-kappa_(t+1)) <= epsilon/(1-kappa).
The tracking result therefore gives a limiting bound epsilon/(1-kappa)^2.
One factor bounds target movement; the other bounds lag behind the target.

This bound is attained asymptotically by F_t(x)=3*x/4+t/32 on R with x0=0.
Here p_t=t/8, epsilon=1/32, d=1/8, and

\[
e_t=\tfrac12\bigl(1-(3/4)^t\bigr)\longrightarrow\tfrac12.
\]

The finite trajectory equals the envelope at every one of the 128 events.
The state and target themselves are unbounded; only their difference is bounded.
This is not a proof of absolute state boundedness.

## 4. Individual contraction factors below one are not enough

For F_t(x)=(1-1/(t+2)^2)*x, x0=1, all individual factors are below one
and all fixed points are zero. But the product telescopes to

\[
x_t=\frac{t+2}{2(t+1)}\longrightarrow\tfrac12.
\]

The 128-step result is exactly 65/129. A uniform gap is one sufficient
condition for decaying initial error; other product conditions can be studied.

## Reproduction and limits

Run `python -B -m unittest test_switching -v` and `python -B switching.py`
from this directory. Six checks cover switching, sharp drift, the nonuniform
gap counterexample, exact recurrences, and invalid-input rejection.

The exact frozen code passed six checks locally and on HeptaRuntime Colab CPU
(Python 3.13.18). The cloud test command took 0.131031 seconds and the standalone
experiment 0.067005 seconds. Its exact JSON equals the local experiment byte
for byte. This study shared a cloud job with a separate differentiation study;
their tests and task counts are not pooled. The owned runtime was collected
and released. These timings exclude external allocation/collection overhead.

`switching-evidence.tar.gz` retains the original cloud JSON, command outputs,
four executed source files, source hashes and provider provenance. It is 36,240
bytes, SHA-256 `df9496b3bdd3ea61d6b44a1e1d97c52a80ec1842d8625246b51ba3c31cbc8a46`.
`switching-local-validation.json` retains local command/output identities.
The repository `just fmt` completed after all tests with no applicable formatting
changes; source bytes remain identical and no tests were rerun after formatting.

These are synchronous maps in one fixed state space. Cell split/merge,
dimensional changes, state migration, hard routing, asynchronous delays and
learned gains require their own assumptions. Useful stable memory need not
satisfy this sufficient contraction model. No task benefit, seven-type
necessity or RSI improvement follows from these examples.
