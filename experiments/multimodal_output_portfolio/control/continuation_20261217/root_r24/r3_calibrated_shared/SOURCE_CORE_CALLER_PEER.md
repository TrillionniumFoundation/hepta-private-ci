# R3 core and zero-argument caller: independent source peer

Decision: no blocking source or mathematical defect found in the reviewed final core/caller pair. This is a source gate, not an executed R3 result, an exact solution of the proposal problem, or a certificate of integer-media feasibility. No Python, native compiler, model, provider, H, or Git ref operation was performed.

## Reviewed immutable material

- Final R3 extension: 6ec84c2c6034bedfab759d6353d907f039f1559a, 29,391 bytes.
- Final combined core: 27a83e4f1de683f6315143cc554983ebfd31b722, 101,376 bytes.
- Final zero-argument caller: 8353e6e02519ed20360930ea549d5424b5757c9e, 25,328 bytes.
- Final explanatory design: a32791676042ac3a57db28e7684a08cfb2ac7715, 10,654 bytes.
- Caller source delta: 4370f442126d52549a334c4f749aea7d592209e1, 34 edit spans.
- Independent exact source-delta receipt: 382c41b411ffa7fc772cd16f586f26bad2c9f8a0, 2458 bytes, SHA256 ce71540bdd177a006fbf42b365359d1250ee75eaeb2960a2cd68dd93d025f198.

The complete new extension, complete caller and design were semantically read. The combined core equals the entire previously reviewed R2 core abb487def11865ce85d0bab604ab6531e1163ffd (71,983 bytes), two LF bytes, and the new extension. This preserves all old R1/R2 function bodies. The independent 165 checks reconstruct all 34 caller edits in both directions, verify complete before/after identities and unchanged gaps, and compare the complete need, check, sha, pin, canonical, stamp, load_support and hex64 function bodies. These are static checks, not 165 native tests. This current-family review adds no coverage to the fixed 15,206-file historical denominator.

## Proposal mathematics and its limits

For min_d .5||d||^2-u^T d subject to c+Ad >= 0 and ||d|| <= Delta, the Lagrangian with lambda >= 0 gives v=u+A^T lambda. The dual minimization is F(lambda)=f_star(v)+c^T lambda, with f_star(v)=.5||v||^2 inside the ball and Delta||v||-.5Delta^2 outside. Its gradient is c+A projection_ball(v). The implementation's signs, coordinate endpoint test, bracketed derivative and ball shrink agree with these equations.

All 24 quality rows remain in the finite solve and final residual calculation. Normalization retains and reports zero rows. The 64-sweep, 48-bisection, finite doubling and multiplier caps are explicit. A missing bracket, a finite residual, or the recorded estimated dual/primal quantities does not prove affine or actual infeasibility. The chosen iterate's maximum-violation/objective/earliest-iteration ranking is a deterministic finite proposal selection, not an exact constrained argmin.

The actual integer audio margin is reconstructed from rational quality using D=16000*65535^2, with integer-SSE checks and division by the 8,000 updatable coordinates. The detached offset anchors the proxy's value at that recorded margin. Its derivative remains the unrounded shared-head surrogate. Terminal proxy values likewise use recorded Q32 payoffs, frozen primary fine64 masses converted to float64 for autograd, and the recorded public grouping. The two original h-inverses are retained; eight distinct root histories are averaged with weight 1/8, without a third inverse. Both objective gradients use the same graph; the budget is eight mean, eight NDU and 24 quality reverse attempts, totaling 40.

Float64 conversion, frozen feedback/masses/grouping, nonlinear heads, integer codec branches and parameter quantization remain limitations of the proposal. No proxy derivative is labeled an unbiased derivative of the integer codec.

## Two corrected qualification boundaries

The final design now accurately states that A is normalized in place. The implementation evaluates normalized rows and rescales by saved positive norms; it does not independently recompute physical residuals from a second retained original A. This avoids claiming a nonexistent independent matrix check.

The radius at most 1/512 bounds the float64 proposed direction. The final F32 candidate is tested against the original exact whole-theta0 sphere; the implementation does not separately certify an exact F32 distance from the rejected expansion point. The final design and registration wording preserve that distinction. No widened ball or hidden whole-parameter repair is used.

## Actual state and data bindings

The expansion point is the rejected R2 probe-0 candidate with SHA256 ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0 at beta=1/64. It is not the admitted incumbent. The original theta7 SHA256 730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2 at beta=0 and its matching eligible family cohort remain the comparison point and the HOLD next state.

The caller binds four probes (two families by two objectives) at price 1, and at most four same-candidate counterfamily evaluations. Existing initial and expansion observations plus four returned candidates give at most six theta/beta points and twelve family reports; these counts do not imply eight completed native runs. A pool evaluation can retain a HOLD candidate without promoting it to an accepted training state.

R3_POINTS.json contains both complete original gzip byte strings, rather than only their summaries. The caller requires canonical base64, exact lengths and SHA256, a canonical wrapper, bounded decompression and the distinct original/expansion checkpoint and beta fields. The request, registration and point descriptors are checked together. Complete actual origin receipts, including the other-family same-expansion cohort, are ROOT's external admission responsibility; the caller explicitly reports that it has not independently authenticated external H receipts. The other-family source must be a complete qualified actual R2 pool result before its corresponding probe is admitted.

The update subspace is the common audio head's 136,000 words. All other parameter bytes must equal the expansion point, and all 827,123 words remain included in the original theta0-ball check. TRAIN targets are used for proxy loss and separate quality evaluation; the unchanged producer uses public input/history and cached embeddings. This is a restoration protocol with valid existing output anchors, not a solution for absent modalities or first generation.

## Actual admission and resource envelope

A returned candidate is written and whole-read back before subsequent evaluation. The complete actual tree is regenerated and assessed at all three registered prices. Acceptance still requires the 96 quality inequalities, domain and control checks, exact original sphere, the selected fine64 objective gain strictly greater than 2^-32 relative to the original admitted point, positive expected gross-quality gain, and actual changed integer coordinates. Proxy success alone cannot admit a candidate. HOLD returns the original theta7/beta0 cohort, not the rejected expansion cohort.

The original source/input postimage gates, 16-input/8 MiB envelope, 33 CPU/43 wall science and 38 CPU/48 wall publication checks remain. The caller declares the existing child 45/46 CPU, 60 wall, AS 1 GiB, FD64, 4 MiB file cap, one-CPU affinity and nice15 requirements, with the existing stricter outer aggregate 512 MiB and H120 envelope. These declarations must be enforced and observed by the final outer/provider; source review does not prove enforcement.

Complete failure reports retain partial audits, attempted calls and any already written candidate. Missing outputs, timeout, source mismatch, exceptions or incomplete observations cannot qualify an actual result. Full-media byte retention/independent decode, cold replay and locked EVAL remain separate pending gates.

The next necessary gate is review of the final outer/request against this exact pair and authentic source cohorts, followed by ROOT's single authorized execution and complete original-output reception. No extra model test or changed scientific setting is requested by this peer.
