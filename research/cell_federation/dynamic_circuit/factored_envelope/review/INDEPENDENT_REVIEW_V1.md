# Independent review: factored row envelopes V1

Reviewer: chain_usefulwork. This is a static mathematical review; no model, numerical experiment, optimization solve, compiler or test was run.

## Exact reviewed source

- Path: /Users/qianqi/hepta-f83-continuation-20261227/factored-row-envelope-v1.md
- Bytes: 5,928
- SHA256: 7c39a21f0d6855c8377cb650ce6647ff820bdfe4419228dacaac563a9b3875c0
- Read scope: the entire document, including its native-implementation and asynchronous limits.

## Conclusion

The stated mathematical reduction is correct under its hypotheses. I found no blocking algebraic defect in sections 1–2. The current finite row sets must actually bound the complete maps, and the operational admission paragraph should explicitly separate a reused gain certificate from a reused additive-error/supersolution certificate.

This review does not certify any concrete row representation, replace the existing 16-vertex native profile, establish an optimal shared norm, or establish useful-work/production authority.

## Checked claims

1. **Sufficiency.** For an actual row a_i in conv(R_i), write a_i as a convex combination of represented rows. Linearity gives a_i dot w <= kappa w_i. Applying this independently to each row requires no independence of the allowed global configurations. Correlation can therefore be dropped for this sufficient rowwise check.

2. **Precisely scoped necessity.** If R_i contains exactly the attainable i-th rows, each represented row occurs in at least one allowed configuration. The global inequality for that configuration implies the row inequality. Thus necessity holds for the particular shared positive w and kappa, not for stability in an arbitrary norm and not for the tightness of an outer approximation. Extra unattainable rows may cause a conservative rejection.

3. **Sparse arithmetic count.** Once the represented rows and their valid indices are available, each nonzero coefficient needs a weighted multiply/add, plus one comparison per row. For mathematical sets there is at most one all-zero vector in each R_i; hence the row-comparison overhead is bounded by N + total nnz. The claimed arithmetic count is therefore valid. A serialized multiset with repeated empty rows would instead need an explicit representation-length term, or deduplication first. This is not a bit-complexity, data-transfer, model-envelope construction or distributed scheduling bound. Dense rows and a large local representation remain expensive.

4. **Fixed-kappa feasibility.** The inequalities in w are linear for a fixed kappa. A finite strictly positive solution can be scaled so min_i w_i >= 1 without changing them. Joint optimization of kappa and w is not the same linear program. Numerical feasibility still requires a verified residual/margin or exact/outward arithmetic; the document correctly declines to treat an arbitrary solver return as a certificate.

5. **Contraction of T.** For every coordinate,
   |max_r r dot e - max_r r dot f| <= max_r |r dot (e-f)|
   <= max_r (r dot w) ||e-f||_w
   <= kappa w_i ||e-f||_w.
   The finite nonempty row sets make the maxima defined. Nonnegative rows and b preserve the complete nonnegative orthant, so Banach applies on that closed complete metric space. The rowwise convex envelope also implies A(sigma_t)e_t+b <= T(e_t), and monotonicity gives e_t <= T^t(e_0).

6. **Supersolutions and the transient.** If T(U)<=U and d=||(e_0-U)_+||_w, then e_0<=U+dw. The translation inequality T(U+a w)<=U+kappa a w yields e_t<=U+kappa^t d w. Iterating T from U decreases to its unique fixed point, establishing e_star<=U. At t=0 the transient is simply d w; one may state that case separately if kappa=0 rather than relying on a 0^0 convention.

7. **Existence and direction of bounds.** For beta=max_i b_i/w_i, U=beta w/(1-kappa) satisfies every supersolution inequality. T^t(0) increases from below, whereas exact T^t(U) decreases from above. The distinction is essential. Outward-rounded computation alone does not promise monotonic upper iterates; every claimed floating supersolution must satisfy the separately verified upper inequalities, as the document requires.

8. **Switching and asynchronous scope.** A common w/kappa is required across the relevant switches. Varying per-version norms is insufficient without an additional switching argument. The synchronous recurrence is not an asynchronous theorem: bounded age/delay, fairness, moving target, full-map routing and same-unit additive-error hypotheses remain separate. The document states these limits correctly.

## One requested operational clarification

The unchanged-row reuse statement in section 3 is valid for the common gain certificate. It should not be read as permission to inherit an old componentwise error bound U when b has changed.

Suggested addition:

> Reusing the gain rows does not by itself preserve a supersolution. Any changed additive error component, its derivation domain, or its source assumptions requires rechecking the corresponding r dot U + b_i <= U_i inequalities. A prior U may be reused without that change-specific proof only when the retained b was already certified uniformly over all newly admitted versions. The dependency closure for error bounds includes both changed rows and changed additive-error components.

This addition does not alter the established algebra or the native source. It prevents an implementation from caching the wrong object when a head edit changes quantization, transport, drift or measurement error without changing a Lipschitz row.

## Execution and authority

Model calls: 0. Numerical/optimization runs: 0. Source edits to the reviewed note: 0. Existing native profile replaced: false. Independent real-source validation, distributed performance and reward authority: not established.
