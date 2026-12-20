# Promise event bridge v2: finite proof and interface obligations

Prepared-only derivation for fixed677d. No source/AST/model/compiler/replay/solver/exp/log/sampling was run. This does not prove a general shared-parameter Bellman implementation.

## 1. Probability and information

For one observed input c, a persistent preaction J selects one of its one or two fixed columns. The complete finite physical catalog, costs and original32 floors remain fixed; the eight-input prior is1/8.
F is the full legal public action/output-history filtration. It excludes targets, hidden sigma, source outcome/word and selected J until a declared reveal, if any. Private monitoring also conditions on J. A feature-based counts table does not coarsen F for promise purposes.
The completed error-to-A interface has q=epsilon+(1-epsilon)p64. This requires success-conditional uniformity and preservation of future action-ticket/chance kernels given the whole preaction source result and subsequent public history.
A finite saved-event replay does not establish those premises. Uncompleted exceptions or UNKNOWN are not automatically completed error-to-A results, and no payoff is invented for them.

## 2. Exact physical promises

Let Q∈[0,1]^4 be original terminal quality. On positive-reach public h define b_q(h)=E_q[Q|h]. Privately define b_j(h)=E[Q|h,J=j].
For child histories h', K_q(h,h')=P_q(h'|h), and
b_q(h)=Σ K_q(h,h') b_q(h').
Proof: descendant terminal atoms partition by the next edge; each quality numerator is Σ mass·Q. Child numerators sum to the parent numerator. Divide by parent reach. STOP and every complete terminal branch are included.
The same proof holds conditional on J. Quality uses the physical law and propagation coefficient1, never a risk tilt or utility contraction coefficient.
The compiler accumulates these numerators/reaches and checks all four equalities, outgoing mass and terminal support. Omitting failure mass and renormalizing would define a different law.

At the root the constraint is E_q[Q|c]≥κ_c. Set B0=κ_c and subsequent B_t=b_q(observed history). The first step is a submartingale inequality; later steps are equalities.
The J-conditional promises may be below κ_c: A quality1,B quality0,p=1/2,κ=1/2 satisfies the original floor although B's promise is0. An all-seed floor is a stronger new condition and is not inserted.
Both policy domains separately check the same original32 input×modality rows. Counts still ignore promise and recursive values; consulting them would define a new policy class.

## 3. Unknown probability: a parameterized envelope

For public h put l_A=P(h|A),l_B=P(h|B),m_A=E[Q|h,A],m_B=E[Q|h,B]. For D(q)=q l_A+(1−q)l_B>0,
b_q(h)=[q l_A m_A+(1−q)l_B m_B]/D(q),
posterior_A(q)=q l_A/D(q).
Each quality coordinate has derivative l_A l_B(m_A−m_B)/D(q)^2. Thus it is monotone or constant. The two endpoint values enclose its full range for q∈[p64,1]; posterior coordinates obey the same fractional-linear argument.
The compiler constructs complete p64/all-A laws. The same unknown q must hold for the whole input episode: endpoint values cannot be independently selected at successive states and called a new exact martingale.
After J=B is revealed, that event has zero reach at q=1. The envelope uses its q↑1 conditional limit, namely the B-column row. It does not claim the event occurs under all-A or that a null-event conditional law is unique.
In this positive-count shared physical catalog, unrevealed B-supported paths are also supported by A. A changed-support catalog needs a separately declared boundary treatment.
The private b_j(h) is independent of q only under the preserved future-kernel premise. Hidden correlation of source outcome with later tickets/chance can invalidate it.
Unknown mode exposes quality/posterior intervals, while point q, promise, posterior and recursive value are null. p64's catalog is not the unknown actual law.

## 4. Terminal information

Q need not be measurable in the deployed actor's terminal F_T. Public terminal commitment is E[Q|F_T], or its parameter interval, rather than observed Q.
Example: Q is an unobserved fair Bernoulli at termination. Public promise1/2 is correct, but1/2≤Q is false on Q=0. A post-last-action evaluation disclosure could support a different pointwise formulation but may alter nonlinear recursive information structure.
This package does not add such disclosure to the existing objective. public_view has terminal_truth_observed=false and no target, raw-Q or conditional-support field. Its value is a compiled conditional statistic, not fresh truth.
The private DONE-only audit can check caller-supplied quality/reward against saved support. It changes neither state/counts nor public information nor R, and it does not independently certify that caller's scorer.

## 5. Aliases and the actual consumer

Complete canonical public event bytes are lookup keys. Same actor h/remaining/mask can coexist with different public raw histories and different promises.
For example, two distinct observed histories share one compressed feature but lead to qualities0 and1. They can use equal counts while requiring different conditional commitments.
public_view is constructed from public rows by an explicit whitelist, not by deleting a few fields from private metadata. No selected J/private promise/source status/word/runtime object is exported before its declared reveal.
T's actual event function calls public_view and separately exports public_event_views. Its future model caller constructs this adapter, generates the complete physical tree, then scores targets and compares full original postimages.
The saved-only carrier never imports T/model/codec. Its replay uses the same adapter on all127 original events and checks byte-identical public exports for equal public information across different J.
Serialized hashes index the pinned original full frames; runtime lookup retains full bytes. Serialization also checks unequal full typed keys are not merged by the index.
These are trusted-caller functional data-flow guarantees, not a memory-isolation proof against arbitrary code running in the same Python process.

## 6. Economic recursion and reveal time

Use original net Q32 reward, including its original costs. Do not subtract a second fee at monitor phases.
Only BEGIN and the first physical OBSERVE are economic recursion nodes. ACTION, source completion, terminal settlement and DONE add no R operation.
The unchanged profiles are mean, mean−Var/4, and the fixed inverse h(y)=9y/8+y^3/64 applied to the same mean−Var/4 right side. The existing bounded Fraction routine uses80 bisections; no exp/log.
For mean, finite tower consistency equals the direct complete physical terminal mean. The compiler checks that equality.
A shared terminal marginal does not imply the same nonlinear recursive value. For root E, child E−Var/4 and terminal fair Bernoulli, revealing before child aggregation gives1/2, whereas revealing afterward gives1/2−(1/4)(1/4)=7/16.
This example is monotone on[0,1]: for coordinate probability p_i the derivative is p_i[1+2αm−2αx_i]≥p_i(1−2α)≥0 when α≤1/2.
Our two visibility profiles retain their declared reveal times. A private J or bookkeeping event is not automatically an economic disclosure.
The R domain must contain every reachable continuation value and its limits. The present profiles have the closed invariant[0,1] domain; any later R plugin must establish its own condition.
No arbitrary g, HJB/Bellman optimum, discrete-count derivative or new critic-error result follows. The current adjoint is not imported.
Unknown-q public views deliberately omit R continuation points; endpoint catalog values are only private evidence for two declared complete laws.

## 7. Counterexamples and failure boundaries

A=1,B=0,p64=1/2: changing epsilon changes the public root mean through[1/2,1]; publishing1/2 as the actual exact promise is wrong.
Same feature does not imply same full public history or promise, as the0/1 example above shows.
A successful source conditioned to be uniform may still correlate with future tickets; therefore that property alone does not establish the mixture of original column laws.
If an operation never returns a complete terminal payoff, deleting it and reporting only success-conditioned outcomes does not implement the unconditional promised law.
For a shared neural parameter class, branchwise optimal policies need not paste into one parameter vector. The fixed table monitor here changes neither that class nor its acceptance gate.

## 8. What the saved carrier can establish

One finite run compiles four endpoint catalogs and deterministically replays22 columns under two information profiles and two probability modes:88 replays and11,176 micro events.
Representative tickets choose fixed already-declared actions. They are not actual draws or entropy evidence.
Missing/mismatched bytes, failed tower/alias checks, resource limits and publication failure cannot become verified. UNKNOWN_PARTIAL can be a shorter prefix without a manifest.
Completion requires normalexit0, namespace_verified stdout and all20 manifest-bound files. A pre-final receipt alone is insufficient.
All model/critic/population/owner errors remain null; no new policy, parameter, threshold, target, count search or adoption is produced.
