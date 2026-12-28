# Independent review of CIRCUIT_APOSTERIORI_STOPPING_V1

Reviewer: hcsn_circuit. Scope: complete independent text and algebra review,
with no new arithmetic program, model call, Cell call or native execution.

The actual root file was read in full (235 displayed lines) and independently
read as 18,375 raw bytes. Its whole-file SHA-256 is
943174db41f93dd2bb65720c2fe4e579797550b009e975d3f53010c3dffa0270.
The review also re-read the complete relevant prepared-version, gain,
mixed-read update and actual-return validation blocks of the frozen router
sources, including the independent value/feature histories and atomic publish.

## Result

The main fixed-map residual theorem, the simple Q24 integer gate, the
support-spread algebra, the conditional older-map extension and the OR with
the existing envelope are valid under the stated provenance and owner
conditions. Two narrow wording corrections should be retained in a new
revision before implementation; they do not invalidate the main theorem for
the actual Q=2^24 baseline.

### R1: restrict the five-coordinate cost statement to own-ready rows

Section 7's sentence beginning "For a fixed admitted two-port row" states that
the simple checker needs one own-ready feature per cell. An arbitrary admitted
two-port row can depend on other or multiple feature coordinates; admission
bounds its gain but does not require own-ready-only dependence.

Sections 3 and 5 already handle this correctly. Change this cost sentence to
"For the exact baseline +/-1/4 own-ready specialization" or equally explicit
wording. Its stated count then follows: two value ports times two coordinates,
plus the actual own-ready feature. The general admitted-row checker must retain
the actual complete feature dependence or the full eight-coordinate feature
norm. This matters for the future input validator, even though the currently
prepared Memory-bias-only profile is already the specialization.

### R2: make the strict range inequality exact

Section 6 gives N <= (27/4)Q^3+10Q^2. Q>=40 implies N<=7Q^3, whereas Q>40
implies the stated strict N<7Q^3. The actual Q=2^24 is strictly greater than
40, so the following 64N<2^81 and checked-i128 conclusion are unchanged.
Replace "Since Q>=40" with "For the actual Q=2^24>40", or use a non-strict
inequality at the general endpoint before specializing. Preserve the frozen
V1 text if a V2/addendum is issued.

## Detailed mathematical checks

Sections 1-3: each current pair must equal the latest actual committed return
under the same full map. With independent materialized v_i,f_i in C, inserting
Phi_i(v_i,f_i) gives rho_i <= (3/4)d_v,i+(3/32)d_f,i+epsilon. Value discrepancy
may be restricted to the true fixed support. Taking the cell maximum gives
the full residual; contraction of F on the invariant complete box gives
||x-p|| <= rho/(1-alpha). There is no requirement that the two mixed vectors
be a common historical snapshot, and no H/D premise is needed for this
pointwise implication itself.

Section 4: multiplication by 32Q gives 24D_v+3D_f+40. Dividing by the
contraction gap 5/32 gives L/(5Q). The target comparison is exactly
16L<=5Q, equivalently L<=5*2^20. L<=27Q+40<2^29 for the actual Q.
The two hand-written shortcut products and their threshold ordering agree.
All of these are algebraic identities; no additional numerical campaign was
run to obtain them.

Section 5: the actual prepared row has opposite coefficients +/-1/4 at own
ready, with fixed unit temperature; the Memory projection changes only the
opposite bias pair. Thus the feature term can use own-ready discrepancy.
For a general row, c_i must mean the normalized difference after division by
the actual fixed positive temperature. The bound
|delta pi| <= min(1,|c_i^T(x-f_i)|/4) follows from the global sigmoid derivative
bound. Fixed biases/common score shifts cancel.

Section 6: the mixer decomposition can use current weights on the value
differences and the actual old-port spread on the probability difference.
This gives m_a=d_a+q s_a. Nonnegative db,g,da then give the two coordinate
bounds without introducing an extra pairwise rounding factor.
For the prepared profile q=D/(8Q), the three numerator terms over 8Q^3
are 8Q(db A_b+g A_a), D(db S_b+g S_a), and 10Q^2.
Hence E<=4N/(5Q^3), with target 64N<=5Q^3. The independent local and
probability-spread bounds are each no larger than their corresponding
box/coefficient replacements. R2 only corrects strictness at an unused
general endpoint.

Section 7: equality of recorded output and live pair is substantive. Latest
record retention must survive pruning of the ordinary D=2 history: in the
serial H=4 schedule, a cell's latest supplied vector can be older than that
short history. An immutable per-cell materialized-input record is a simple
bounded solution. Its evidence must publish atomically with the batch and
must not be manufactured by initialization or a partial return. The listed
snapshot, source, risk and quiescence obligations are separate from the
numerical inequality.

Section 8: using the minimum of two independently justified upper bounds
means accepting either valid passing numerical test, subject to all common
authority/completion conditions. Requiring both would silently discard the
existing sufficient convergence schedule. The original 78/52 bounds use
context-local completed transitions, not global event counts or wall time.
Adaptive selection of a passing snapshot does not change this deterministic
implication; it supplies no independent utility sample or statistical claim.

Sections 9-10: an old-map return can be numerically consistent while being
inconsistent with the desired new map. The proposed older-map extension is
valid because it first inserts F_s,i(x). Therefore a diagonal-domain uniform
bound between the two complete ideal maps is sufficient for delta_i; the
mixed-read gain/error terms must be those of the actually executed old map.
A complete chain of actual functional drift bounds can be summed, but
proposed edits, raw weight distance and cross-query artifact identity cannot
replace it. Used-source lineage remains required even for a valid inequality.

Section 11: the proposed first checker is a future owner-derived diagnostic.
It must not expose a public arbitrary-record constructor as a capability.
No real trajectory, early-stop saving, native checker or semantic usefulness
has been measured by the note or this review.

## Frozen-work separation

The original first control suite remains failed. The separately prepared
thirteen-case continuation keeps its 57 project sources unchanged; this
review neither edits them nor starts any continuation, query or stopping run.
The first query owner should remain cold-only. A later warm initializer must
bound every copied history vector eligible for value/feature reads, or
explicitly discard old histories and use only the single copied state while
retaining that state's full source lineage.
