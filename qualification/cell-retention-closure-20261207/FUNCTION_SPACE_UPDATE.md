# Private function update and canonical factor lift

For a scalar head, write its effective weight as \(w=Uv\), with bias handled
separately, and let \(g=\nabla_w L\). Simultaneous factor SGD gives

\[
U^+=U-\eta gv^T,\qquad v^+=v-\eta U^Tg,
\]

and hence the exact finite-step identity

\[
w^+=w-\eta\bigl(UU^T+\|v\|^2I\bigr)g
       +\eta^2 g(w^Tg).
\]

The first-order effective preconditioner depends on the arbitrary factor scale.
When the newly registered readout is zero, directions outside the column space
of U initially receive no first-order update. Copying an already learned factor
to an unrelated fresh task can therefore create poor optimization geometry even
though a private rank-1 scalar head can represent every linear weight vector.
The second-order cross term is present for finite simultaneous updates; dropping
it would incorrectly equate factor SGD to a fixed preconditioned linear update.

`RetentionBank.private_function_step` materializes w, applies the existing
direct `LocalHead.gradient_step` to w and the bias, and canonically stores
\(U^+=w-\eta g, v^+=1\). It requires exactly one task owning a rank-1 factor.
Shared owners and higher-rank factors are refused. Other task functions retain
their original arrays. This fixes a representation-induced optimizer defect; it
does not improve on the equivalent direct linear model's learning rule.

For d features and n training rows, the dense arithmetic is d MACs to materialize
w, nd for prediction and nd for its gradient: (2n+1)d total. Scalar bias, reduction,
weight-update, hashing, allocation and IO operations are outside this MAC count.
The receipt separately measures the new committed ndarray payload: 8(d+2) bytes
of FP64 factors/bias and 8 bytes of SGD step state. These are payload bytes, not a
claim about total memory traffic; immutable head copies and temporary arrays are
explicitly excluded. The direct matrix still avoids the extra materialization
and redundant scale parameter.

Tests verify bit-exact effective weights, biases and predictions against the
direct monolith after each of 24 interleaved updates, exact preservation of other
functions, paid conversion work, shared-owner refusal, and complete optimizer
geometry/state recovery before the next update. Software backtracking checkpoints
now use optimizer-state schema v2; the geometry is explicit in that state.

The development plan `DEVELOPMENT_FUNCTIONAL.json` repeats seeds 11 and 23 with
this optimizer correction on every isolated factor, including fixed experts and
the adaptive split candidate. Shared factors still use their declared shared
factor update; the direct monolith remains the strong baseline. Search allocation,
selection, retained alternatives, parameter cap and 1M MAC per-phase cap remain
unchanged. A repeated development run is a new algorithm comparison on existing
development seeds, not additional independent evidence. The original sufficient-
sample negative results are retained in the original run's evidence directory.
