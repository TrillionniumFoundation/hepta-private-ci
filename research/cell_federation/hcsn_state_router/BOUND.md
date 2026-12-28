# State-dependent sparse routing: an HCSN gain bound and admission condition

This note closes a mathematical gap left by the frozen-routing scale experiment.
A stochastic row evaluated from the state is not automatically nonexpansive.
The added requirement is a bound on how fast that row changes with the state.
This is a bound for a finite typed operator, not evidence of learned
representations, useful work, semantic organization or foundation-model quality.

## 1. Fixed space, units and local maps

Use N fixed Cells with a shared product box

$$
 C_0=\{c+y: |y_a|\le Rw_a\},\qquad C=C_0^N,\qquad
 \|x\|_w=\max_{i,a}|x_{i,a}|/w_a .
$$

The actual HCSN specialization uses the normalized boundary fraction and ready
fraction, c=(1/2,1/2), R=1/2, w=(1,1), and Q=2^24. The four local preparations
repeat drive=(-3/16,-1/16,1/16,3/16), time_pre=0, with the existing preparation
and Q24 coefficient rules. They are the same physical two-state operators used
in the earlier circuit work. Drive/time_pre remain operator context; this does
not claim dense weights were trained.

Let T_i map C_0 into itself and be alpha_i-Lipschitz in the same local norm.
The conservative common local bound is alpha_0=3/4. Each Cell has a fixed
nonempty neighbor set S_i. Neighbors outside S_i always have weight zero.

For positive temperature tau_i and finite logits ell_ij(x), define

$$
 \pi_{ij}(x)=
 \frac{\exp(\ell_{ij}(x)/\tau_i)}
 {\sum_{k\in S_i}\exp(\ell_{ik}(x)/\tau_i)},\qquad
 F_i(x)=T_i\!\left(\sum_{j\in S_i}\pi_{ij}(x)x_j\right).
$$

The support and coordinate labels are fixed across the admitted family.
This formulation does not use the prior experiment's off-diagonal 1/20 cap:
its domain guarantee comes from convex mixing and its gain guarantee from
the additional state-dependence bound below. It is a new operator family.

## 2. Exact softmax norm and temperature dependence

For p=softmax(z), the Jacobian is J=diag(p)-pp^T. For any h with
||h||_infinity <= 1, put mu=sum_j p_j h_j. Then

$$
 \|Jh\|_1=\sum_jp_j|h_j-\mu|
 \le \sqrt{\sum_jp_j(h_j-\mu)^2}
 \le 1.
$$

The first inequality is weighted Cauchy-Schwarz; the last uses
sum p_j h_j^2-mu^2 <= 1. Thus the global infinity-to-one Lipschitz constant
of z -> softmax(z/tau) is at most 1/tau. The uniform constant is sharp:
two equally weighted logits and h=(1,-1) attain it at that point.
No dimension or neighbor-count factor is necessary in this norm pair.

Common logit shifts cancel. For two normalized score vectors s and s',

$$
 \|\operatorname{softmax}(s')-\operatorname{softmax}(s)\|_1
 \le \min\!\left(2,\frac12\operatorname{osc}(s'-s)\right),
 \qquad \operatorname{osc}(v)=\max_jv_j-\min_jv_j.
$$

To see this, subtract (max v+min v)/2 from v=s'-s before applying the
Jacobian bound along the segment. Every Jacobian annihilates the all-ones
direction. The cap 2 is the diameter of the probability simplex in l1.

If every logit difference ell_ij-ell_ik is L_ijk-Lipschitz, then

$$
 L_{W,i}\le\frac{1}{2\tau_i}\max_{j,k\in S_i}L_{ijk}.
$$

The simpler bound L_W <= L_logits/tau follows when the logit vector is
L_logits-Lipschitz from the state norm to the infinity norm. Bounds on sampled
Jacobians alone do not establish either global condition.

## 3. An exact affine-feature bound

For centered state y=x-c, take affine normalized scores

$$
 s_{ij}(x)=b_{ij}+a_{ij}^Ty,\qquad
 b_{ij}=B_{ij}/\tau_i,\quad a_{ij}=A_{ij}/\tau_i .
$$

Define the dual row norm ||a||_(1,w)=sum_r |a_r| w_r, with Cell weights repeated
over the global coordinates. A valid state-gain bound is

$$
 L_{W,i}=\frac12\max_{j,k\in S_i}\|a_{ij}-a_{ik}\|_{1,w}.
$$

This expression removes arbitrary common affine logit shifts. It is computable
with exact rational arithmetic for rational parameters and temperatures. It
does not infer a certificate for an arbitrary learned feature encoder.

For a nonlinear feature encoder, a separately justified global bound on its
logit differences can replace the affine expression. Fixed sparse routing
alone does not supply that bound. An encoder that sums more and more Cell
features without normalization can have gain increasing with N even though
the softmax norm itself has no N factor.

## 4. Composite circuit gain

For x,y in C, split the mixer difference into a change of values and a change
of probabilities:

$$
 \sum_j\pi_{ij}(x)x_j-\sum_j\pi_{ij}(y)y_j
 =\sum_j\pi_{ij}(x)(x_j-y_j)
  +\sum_j(\pi_{ij}(x)-\pi_{ij}(y))(y_j-c).
$$

The center cancels because the probability differences sum to zero. Therefore

$$
 \|F_i(x)-F_i(y)\|_w
 \le \alpha_i(1+R L_{W,i})\|x-y\|_w.
$$

A uniform sufficient condition for the complete circuit is

$$
 \bar\alpha=\max_i\alpha_i(1+R L_{W,i})<1.
$$

It is a sufficient bound, not a necessary stability test. Failure of this
sufficient condition does not by itself prove divergence.

For the actual unit-weight HCSN box and alpha_0=3/4, the condition is
L_W < 2/3. Under the simpler feature bound it requires
tau > (3/2)L_logits. For scores +gamma*y_(i,ready) and
-gamma*y_(i,ready) on two fixed incoming ports, L_W=gamma/tau.
Choosing gamma=1/4 and tau=1 yields bar_alpha=27/32.

## 5. Temperature, feature and local-operator edits

Consider complete parameter versions (theta,psi) and (theta',psi') on the same
space and supports. Normalize each version by its own positive temperature.
For each Cell define

$$
 \eta_i=\frac12\max_{j,k\in S_i}
 \left(
   |\Delta(b_{ij}-b_{ik})|
   +R\|\Delta(a_{ij}-a_{ik})\|_{1,w}
 \right),\qquad r_i=\min(2,\eta_i).
$$

Then r_i bounds the probability-row difference uniformly over the full state
box. This handles temperature changes as well as feature and bias changes:
the differences are taken after division by each version's temperature.

Suppose delta_theta_i bounds ||T'_i(z)-T_i(z)|| uniformly on C_0. For affine
local maps in centered coordinates M_i y+d_i, that bound is exactly

$$
 \delta_{\theta,i}=
 \max_a\frac{|\Delta d_{i,a}|+
       R\sum_b|\Delta M_{i,ab}|w_b}{w_a}.
$$

Using either order of the two replacements gives the joint functional drift

$$
 \nu\le\max_i
 \left[\delta_{\theta,i}
       +\min(\alpha_i,\alpha_i')Rr_i\right].
$$

Both complete versions must meet the same declared bar_alpha and physical
domain contract. A candidate is compared with the last completed active
version, not with an earlier uncommitted candidate. Two individually admissible
increments can exceed the budget when combined within one state transition.
A refusal must preserve the prior pending endpoint.

An admitted edit is not evidence of positive task utility or reward
eligibility. Common-shift edits can change parameter bytes while leaving the
router function exactly unchanged.

## 6. Old feature reads, old value reads and parameter clocks

A dynamic router may read features from v and mix values from u. Unless their
coordinate reads agree, this is not generally F evaluated on one virtual
state vector. The correct two-input operator is

$$
 \Phi_i(u,v)=T_i\!\left(\sum_j\pi_{ij}(v)u_j\right).
$$

It has the separate bounds alpha_i in u and alpha_i R L_W,i in v. Relative to
a common point p,

$$
 \|\Phi_i(u,v)-\Phi_i(p,p)\|_w
 \le\bar\alpha\max(\|u-p\|_w,\|v-p\|_w).
$$

Consequently the usual delayed tracking argument still applies if every
feature and value coordinate is in the same product box and has age at most D,
every Cell is covered in H completed global transitions, and the local map
and router parameters come from one complete version of age at most P_age.
Using unrelated cached parameter versions requires a separate argument.

With adjacent functional drift at most nu and implementation error epsilon,

$$
 e_t\le
 \bar\alpha\max_{t-H-D\le s<t}e_s
 +\frac{(H+\bar\alpha D)\nu}{1-\bar\alpha}
 +\epsilon+P_{\rm age}\nu.
$$

This follows by bounding both virtual read vectors against the same current
fixed point. Fixed points move at most nu/(1-bar_alpha) per global transition.
The feature/value split therefore changes the contraction coefficient, not
the interpretation of the completed-transition clock.

For target E, the sufficient edit budget is

$$
 \nu_{\max}=
 \frac{(1-\bar\alpha)^2E-(1-\bar\alpha)\epsilon}
 {H+\bar\alpha D+P_{\rm age}(1-\bar\alpha)}.
$$

Logical H is not a measurement of physical concurrency or wall-clock latency.
For this sufficient bound to provide a uniform guarantee as the system scales,
feature gain and coverage must be controlled uniformly without silently
increasing the error allowance.

## 7. Q24 routing adds an error term

The ideal softmax circuit is a real-valued map. Its quantized implementation
need not itself be a strict contraction.

Specialize to w=(1,1). Let an exactly stochastic integer row approximate the
ideal probability row with l1 error at most eta_Q. Weight quantization changes
the mixed state by at most R*eta_Q. Mixer rounding contributes 1/(2Q), and
native nearest-half-up rounding contributes another 1/(2Q) after the local
map. Thus a valid physical implementation bound is

$$
 \epsilon_Q\le
 \alpha_0 R\eta_Q+\frac{\alpha_0+1}{2Q}.
$$

For two ports, round one probability to nearest-half-up Q24 and set the other
weight to its exact complement. Then eta_Q <= 1/Q. With alpha_0=3/4 and R=1/2,
epsilon_Q <= 5/(4Q). The previous frozen-Q24-row bound 1/Q must not be reused
unchanged for this ideal-softmax interpretation.

A host implementation can certify the probability rounding using rational
exponential intervals. For a>=0, let S_m=sum_(k=0)^m a^k/k!. If a/(m+2)<1,

$$
 S_m\le e^a\le
 S_m+\frac{a^{m+1}}{(m+1)!}\frac{1}{1-a/(m+2)}.
$$

The upper bound follows from a geometric bound on the positive remaining
term ratios. Invert the interval for e^(-a). Normalize positive intervals to
bound the softmax probability. Publish a Q24 probability only if both interval
endpoints round to the same integer under the specified rule. A finite term
limit must refuse unresolved rounding; it must not silently fall back to an
uncertified Float64 answer.

For bar_alpha=27/32, H=4, D=P_age=2, E=1/16 and epsilon=5/(4Q), the resulting
budget is 3276775/12884901888. A one-port bias increment 1/1024 at tau=1 has
certified drift at most 3/16384 under the conservative local bound; two such
increments have bound 3/8192. The first is below the budget and the aggregate
is above it. This is an admission-refusal construction, not a claim that every
rejected candidate is dynamically unstable.

## 8. Why hard top-k needs another condition

Hard top-k changes the support as the scores cross. At a tie, selected ports
can carry different Cell values and a nonzero weight can move abruptly between
them. Finite Lipschitz logits therefore do not give a global finite Lipschitz
bound for the selected mixer.

An actual HCSN counterexample can route Cell 0 between two neighbors whose
boundary fractions are 0 and 1, with equal ready fractions. Select the first
or second port according to the sign of Cell 0's ready deviation from 1/2.
Inputs differing by 2h in that ready coordinate change the ideal unrounded
boundary output by db_0/Q, independent of h. The output/input ratio is
db_0/(2hQ), which is unbounded as h decreases. Every frozen selected row is
stochastic and every frozen local HCSN map remains contractive.

A positive global selected-versus-unselected score margin on a connected
invariant box and continuous logits prevents any support change on that box;
the fixed-support result then applies. A margin measured only on observed
states provides merely local protection. If each normalized score is L-Lipschitz, a
normalized current gap m protects support when 2*L*||Delta x||+2*delta<m,
where delta bounds an additional normalized-score edit in the infinity norm.
For L=0, only the edit term consumes this margin. Feature delays must also remain within the certified
neighborhood. None of these local facts establishes a global top-k theorem.

A support switch can be continuous in special cases, for example when the
switched ports have exactly identical values at every switching state or
the transferred weight vanishes continuously. Such a structural cancellation
must be proved; a tie-break rule alone does not supply it.

## 9. Implementation and research boundary

The proposed executable scope is exact affine-feature admission, two-port
host softmax quantization, actual HCSN local coefficients, and retained
counterexamples. The former frozen-matrix owner must not be described as an
implementation of this functional-router contract.

HIA support for this router, a native exponential/normalization kernel,
a production functional-version owner, learned feature certificates, semantic
training gains, distributed coverage, online Cell birth and reward adoption
remain separate work. No new native router or foundation model is established
by this note.
