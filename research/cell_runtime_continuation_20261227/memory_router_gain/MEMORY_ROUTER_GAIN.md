# Memory drive to the frozen HCSN router: a uniform two-input bound

## Status and source identity

This is a read-only derivation and an implementable interface specification.
It does not add a memory adapter, run a native experiment, authorize a model,
or report a learned router. The HCSN owner confirmed that the two router source
files are frozen and that its existing bias edits are manual.

The exact source bytes, their repository heads, and symbol locations are retained
in `source-bindings.json` and `source/`. The source heads can include unrelated
work; every claim below is bound to the recorded file hashes.

| Source | SHA-256 |
|---|---|
| hcsn/tools/hcsn/direct_stem_20261227/hia_renewal/state_router.py | 41560befd20a0248a0c94d095b2cc0dd13899b39029bd6d5576505f1cacede2c |
| hcsn/tools/hcsn/direct_stem_20261227/hia_renewal/state_router_session.py | 89ebb3c949698609e4daf16f998203f8b72c4181e494e6f3e30f031c18d985bb |
| hcsn/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py | 43355c46a635dce0973c44000d853f2c19cd19ac0340e17600bb2866aade3963 |
| hcsn/research/cell_federation/hcsn_state_router/NATIVE_TRACKING.md | bed98b5b4397d716bd9a5b094e2c104902d177eb465074b5d0446a78b93a96c7 |
| runtime/codex-rs/hepta-neuron/src/memory_model.rs | 60f6a7be5f80ff60fa04e8433b29a395be4220f3cd3eebb8429a856690c8cc65 |

The established tracking argument is in
`research/cell_federation/hcsn_state_router/NATIVE_TRACKING.md`, especially its
two-input map and completed-transition version semantics. This note strengthens
the gain statement to compare arbitrary pairs of independent aged vectors and
adds an external memory-drive argument.

## A concrete existing output and a proposed adapter

HMCELL3 already exposes the unthresholded integer vector
`MemoryCellReadoutV1.logits_q24`. Both
`MemoryCellArtifactV1::predict_q12` and the immutable admitted
`MemoryCellModelPortV1::predict_q12` return that readout. The latter still relies
on its caller for current authority and source revocation. A decoded bit value
is unsuitable for the continuous bound: its threshold can change at zero.

Use exactly four declared, distinct head indices, initially 0, 1, 2, 3, and
require their existence in the original raw readout. For Q = 2^24, define

\[
 z_i=\operatorname{clip}(\ell_i,-Q,Q), \qquad
 u_i=z_i/Q \in [-1,1],\quad i=0,\ldots,3 .
\]

All clipping is integer arithmetic. The conversion to a rational has no new
rounding. A candidate keeps the prepared feature weights, the fixed two-port
supports, temperature 1, and every local coefficient, but sets each row's biases

\[
 (b_{i0},b_{i1})=(u_i/8,-u_i/8).
\]

Their normalized logit-gap contribution is \(u_i/4\). Both fractions have
denominators dividing \(8Q=2^{27}\), well inside the current Row numerator and
denominator limits. These are exact host fractions; this does not establish a
new native router ABI.

A production route may instead use the current `NeuronModelPort::execute`
output, which binds a runtime receipt and output digest and clips raw logits
to [-8Q,8Q]. A subsequent clip to [-Q,Q] is identical to the raw-logit rule.
There is an important coverage check: `output_width()` is
`output_bits.max(5)` and `execute` pads `drive_q24` with zeros.
Consequently, `drive_q24.len() >= 4` is NOT evidence of four learned outputs.
The bound artifact must declare at least four real output bits, or the adapter
must validate the original raw readout length. Missing heads must return
unavailable; padded values cannot stand in for learned memory logits.
The existing zero `prediction_q24` forecasting vector is not used here.

The available source path is therefore concrete:

- An already admitted immutable MemoryCellModelPortV1 obtains real integer logits.
- An owner checks original head coverage and binds the model, input and output.
- A pure adapter constructs four exact bias pairs in a complete immutable Version.
- The existing HybridSession.stage compares that complete candidate with active.
- A successful completed transition atomically activates the staged whole version.

Only the endpoints already exist. The adapter, its provenance record, and the
production call-site connection remain implementation work.

## Fixed domain

Write \(C=[0,1]^8\). The value and feature vectors \(v,f\in C\) are independent.
They may each assemble coordinates from different completed-history positions.
The comparison vectors \(v',f'\in C\) are independently chosen as well.
The result does not assume \(v=f\), \(v'=f'\), a shared age, or the current state.

There are four two-component local cells with supports

\[
 (1,2),\quad(2,3),\quad(3,0),\quad(0,1).
\]

Each row keeps its prepared feature pair: \(+1/4\) and \(-1/4\) on coordinate
\(2i+1\), zero elsewhere. Features are centered by 1/2. Thus the normalized
feature-difference row has l1 norm 1/2. Temperature is exactly 1.

The current Q24 local coefficients are nonnegative and obey the source checks:
\(d_b+g+r_b\le1\), \(d_a+r_a\le1\),
\(d_b+g\le3/4\), and \(d_a\le3/4\). Each local affine map \(T_i\)
therefore maps its input square into itself and has infinity-norm gain
\(a_i=\max(d_b+g,d_a)\le3/4\).
The current HybridSession additionally freezes these coefficients to its base.

For every \(f\in C\) and every \(u\in[-1,1]^4\), the absolute gap is at most

\[
 \tfrac12\cdot\tfrac12+\tfrac14=\tfrac12<8.
\]

Thus this entire proposed family meets the current normalized logit-domain
limit. This does not rely on a favorable point or a sampled trajectory.

## Uniform proof on independent aged vectors

Let \(p_i(f,u)=\sigma(s_i(f,u))\) be the first support probability, with the
second exactly \(1-p_i\). For every real \(a,b\),

\[
 |\sigma(a)-\sigma(b)|\le\tfrac14|a-b|.
\]

The fixed feature weights and proposed biases give, for all the independent
arguments above,

\[
 |s_i(f,u)-s_i(f',u')|
 \le\tfrac12\|f-f'\|_\infty+\tfrac14\|u-u'\|_\infty.
\]

For either coordinate of a supported cell pair, put
\(m(v,p)=p\,v_j+(1-p)v_k\). Since supported values lie in [0,1],

\[
 \begin{aligned}
 |m(v,p)-m(v',p')|
 &\le |m(v,p)-m(v',p)|+|m(v',p)-m(v',p')|\\
 &\le\|v-v'\|_\infty+|p-p'|\;|v'_j-v'_k|\\
 &\le\|v-v'\|_\infty+|p-p'|.
 \end{aligned}
\]

Applying \(T_i\) and then taking the maximum over all rows proves

\[
 \boxed{
 \|G_u(v,f)-G_{u'}(v',f')\|_\infty
 \le \tfrac34\|v-v'\|_\infty
      +\tfrac3{32}\|f-f'\|_\infty
      +\tfrac3{64}\|u-u'\|_\infty .}
\]

The memory-drive gain is therefore the uniform upper bound
\(\boxed{\kappa=3/64}\). No tightness claim is needed.

For a drive frozen within one version, the joint two-input fast-state gain
remains \(3/4+3/32=27/32\), using the maximum of the value and feature norms.
This is the registered fast contraction constant. For a norm that also allows
the drive to change as an additional fast variable, the bound is instead
\(3/4+3/32+3/64=57/64\). One must not reuse 27/32 for that different map.

If drive is dynamically recomputed from fast state, a separate memory input
gain \(L_M\) is required. The sufficient composite condition would be

\[
 27/32+(3/64)L_M<1,\qquad L_M<10/3.
\]

A frozen-head EDIT bound compares parameters at the SAME input and does not
supply \(L_M\). This note consequently makes no endogenous-feedback claim.

For other declared bias-gap factors \(\eta_i\) and temperatures \(\tau_i\),
the memory contribution is at most
\(\max_i a_i|\eta_i|/(4\tau_i)\) on the same value box.
A lower temperature bound is necessary for a uniform constant, and the fast
feature-gain contract must also be checked again. Merely requiring
\(\tau_i>0\) is insufficient. The concrete interface above fixes
\(\eta_i=1/4\), \(\tau_i=1\).

## Relation to the existing functional_drift check

Holding features, supports, temperatures and local coefficients fixed,
the current `functional_drift` uses

\[
 \mathrm{pair\_range}_i=|\Delta u_i|/4,\qquad
 \mathrm{probability\_l1}_i
 \le\min(2,|\Delta u_i|/8).
\]

Its local-times-centered-value factor is
\((3/4)(1/2)\). Since \(|\Delta u_i|\le2\), the result is at most
\(3|\Delta u_i|/64\), exactly the sufficient bound above. The conclusion
holds uniformly over all \(v,f\in C\), not only the diagonal \(G_u(x,x)\).

The infinity norm takes the maximum over complete output rows. The two bias
coordinates within a row affect the same gap and must be combined. If other
features, temperatures or coefficients change, the full existing
`functional_drift(active,candidate)` is required. Per-bias or per-component
admissions do not replace admission of the complete functional version.

## Coupling an integer frozen-head edit certificate

Suppose the frozen-first-layer head certificate supplies, for each selected
head and every legal common Q12 input \(x\),

\[
 |\ell_i^{new}(x)-\ell_i^{active}(x)|\le B_i.
\]

Let \(B=\max_i B_i\), measured in raw integer Q24 logit units, not floating
real units. Integer clipping is nonexpansive, so

\[
 \|u^{new}(x)-u^{active}(x)\|_\infty\le\min(2,B/Q),
 \qquad
 \sup_{v,f,x}\|G_{u^{new}(x)}(v,f)-G_{u^{active}(x)}(v,f)\|_\infty
 \le \kappa\min(2,B/Q).
\]

Here the same \(x\) is used for old and new memory heads, while \(v,f\) remain
independent. A change to the encoder, preprocessing, memory query or first
layer is outside that same-input frozen-head certificate.

For the current exact integer head dot product, a conservative certificate is

\[
 B_i=4096\sum_{h=0}^{H}|\Delta W_{hi}|,
\]

where the final row is the bias row and its activation is exactly 4096;
every other frozen hidden activation has absolute value at most 4096.
This formula explains the units and is an independent sufficient bound.
A tighter root-owned head-bound implementation may be substituted only with
its actual checked preconditions and source identity; this note does not
invent an API name or claim that separate implementation was tested here.

If the memory query changes, the owner may still compare the actual two
fixed drive vectors directly and apply the \(3/64\) bound. That is a
particular frozen-drive version certificate, not a uniform head-edit
certificate over query changes.

## Existing completed-transition budgets

For the existing \(\alpha=27/32\), \(\epsilon=5/(4Q)\), \(D=P=2\),
target \(1/16\), and completed-transition coverage \(H\), the source uses

\[
 \nu_{\max,H}
 =\frac{(1-\alpha)^2/16-(1-\alpha)\epsilon}
        {H+2\alpha+2(1-\alpha)}.
\]

| Contract | H | Full-map drift budget | Sufficient drive difference | Sufficient integer raw-logit B |
|---|---:|---|---|---:|
| serial | 4 | 3276775/12884901888 | 3276775/603979776 | 91021 |
| atomic batch | 2 | 3276775/8589934592 | 3276775/402653184 | 136532 |

The raw B limits use \(\kappa B/Q\le\nu_{\max,H}\), before any benefit from
clipping. If the conservative head certificate is \(4096\) times an integer
column l1 edit, sufficient limits are 22 for serial and 33 for atomic batch.
These are sufficient worst-case limits, not necessary acceptance thresholds.

The serial `state_router.BUDGET` is not the atomic-batch budget. An adapter
must use its selected HybridContract.nu_max and its completed-transition
coverage. A large initial memory drive may be refused. Repeatedly staging
small edits without completing transitions cannot reset the active budget.

## Quantization and execution limits

For current Q24 value/feature inputs, the implementation certifies one
probability word with finite rational exponential intervals, sets its partner
to the exact complement, rounds the mixture and calls the integer local map.
Its existing one-call physical error bound is
\(\epsilon=5/(4Q)\). Comparing two successful physical calls gives

\[
 \|\widehat G_u(v,f)-\widehat G_{u'}(v',f')\|_\infty
 \le \tfrac34\delta_v+\tfrac3{32}\delta_f+\tfrac3{64}\delta_u+2\epsilon.
\]

A pure Lipschitz claim for the rounded map is not justified by the ideal-map
proof. The global ideal bound applies to the full continuous domain; the
physical bound applies to legal Q24 input words when both certification
calls succeed. Finite `probability_rounding_unresolved` refusal remains a
real execution failure. No Float64 fallback or new native run was used.

The proposed raw-logit clip and rational bias construction introduce no
additional quantization. A future implementation that rounds the biases
to Q24, uses a different native softmax, changes input quantization, or feeds
thresholded bits must account for the new error and recheck its contract.
The present host can represent Q27-denominator biases exactly; the existing
HIA ELF continues to implement only the local renewal map.

## Owner binding and active anchor requirements

A reviewable future adapter must bind:

- The original admitted memory artifact, manifest, head and quantization profile,
  dimensions, selected generation/configuration, encoder and preprocessing IDs,
  source-set identity, and current authority/revocation decision.
- The exact memory input or its canonical digest and Q12 conversion rule, the
  original real output-head count and selected head indices, and the output
  digest or original raw logits.
- The clipping rule, Q, gain factor, exact bias pair convention, base features,
  temperature, supports, and frozen local coefficient bytes.
- The complete active FunctionalVersion identity, the complete candidate
  identity, the owner snapshot used for compare-and-swap, and any claimed
  head-edit certificate bound to those same endpoints.

Current FunctionalVersion identity binds contract, generation, parent and
complete router parameters; it does not by itself bind the origin of a memory
output. A separate owner-validated provenance record or an explicit version
schema extension is required.

Construct candidate biases absolutely from the declared fixed baseline and
drive. For the drive-difference shortcut, both endpoints must belong to that
same bound interface family. Otherwise use the full functional_drift check.

HybridSession.stage already rejects a stale expected snapshot and measures
drift against active, not against the last staged edit. Preserve that rule.
A second stage must not replace the active anchor with the earlier proposal.
Stage does not activate. Activation occurs only after a complete successful
transition publishes the whole state/version snapshot. Failure poisons the
owner and retains the previous active/staged/history endpoints.

The logical active version after a completed transition can differ from the
aged version physically executed on that transition. The registered P=2
history and whole-version age semantics cover that case. Binding must name
the active logical endpoint and actual executed endpoint separately; it must
not falsely state that the newest logical version has already run.

Finally, source or authority refusal, unavailable real heads, incompatible
profiles, stale owner state, excessive full-map drift, and unresolved numeric
certification remain explicit failures. The mathematical bound does not
establish semantic memory usefulness, online-training quality, a governed
positive parameter adoption, or a production foundation-model circuit.

## Verification scope

The accompanying calculation uses Python Fraction only to check the displayed
rational identities and integer thresholds. It neither imports the router,
loads an ELF, builds Rust, runs model predictions, nor executes a native test.
Source files are copied read-only and rehashed after capture. G4 frozen source
and receipts are untouched by this derivation.
