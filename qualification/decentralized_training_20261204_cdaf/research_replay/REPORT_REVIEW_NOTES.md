# Independent review of the audit report

Reviewed source: `hepta-audit/qualification/decentralized_training_20261204_cdaf/AUDIT.zh-CN.md`.
Review scope: mathematical assumptions, reported PEN/UJI statistics, exposure
status, and reproducibility wording. Other agents own the native-test and
Chain-source attestations. The main report was not edited here.

## Precise changes requested

1. Section 5.3, immediately before the feedback bound, explicitly require the
   elementwise nonnegative comparison matrix `L >= 0`. Define
   `||v||_w = max_i |v_i|/w_i` and `d = ||delta||_w`. The stated bound is then
   `||e_t||_w <= q^t ||e_0||_w + d (1-q^t)/(1-q)` for `0 <= q < 1`.
   The existing invariant-domain and common-input/schedule/routing qualifications
   should remain. A bound on separate cells is not a common comparison matrix
   for the composed system.

2. Section 6, qualify the displayed inverse/unique optimum by `lambda > 0`
   (or, more generally, positive definiteness of `S + lambda I`). With a
   singular unregularized Gram matrix the displayed inverse is undefined;
   minimizers require a pseudoinverse and possibly a nullspace term. This
   qualification does not change the implemented positive-ridge primitive.

3. Section 7's sequential rule needs the decision rule as well as the lower
   bound: **only declare positive conditional expected improvement when
   `L_k > 0`**. For a minimum gain `epsilon`, require `L_k > epsilon`.
   State that candidate `k` is measurable with respect to the previous
   history, and the `n_k` bounded paired observations are conditionally
   independent with the target mean, with sample count fixed before reading
   that block. Then the one-sided Hoeffding tail is at most `alpha_k` and
   the full-family union bound is at most `sum_k alpha_k = alpha`.
   No repeated-look or data-dependent stopping claim follows from this
   fixed-block formula; the report's separate time-uniform qualification is
   correct and should remain.

4. Section 6.2 and deliverable descriptions should distinguish the sealed
   evidence package from the separate replay supplement. The original ZIP has
   **32 manifest-listed evidence entries plus 2 packaging files**, hence
   **34 ZIP members**. It initially depended on four external checkpoints,
   the PEN archive and a local scalar library. The replay supplement supplies
   those pinned inputs and an explicit relocation adapter. Its offline
   post-exposure replay is a reproducibility check, not an additional blind
   evaluation.

5. State the comparison granularity accurately. UJI retained all eight full
   logit arrays and both transformed input arrays, so a replay can compare
   them bit-for-bit. The historical source-group probe retained all summary
   metrics, paired group counts, row mapping, and the original full-test
   scalar-output digest. It did not retain the three edited heads' historical
   per-row logit arrays. Reproducing all those summaries cannot be described
   as a bitwise comparison with absent original edited logit arrays.

## Numerical and attribution checks

The reported old PEN correct counts, the four-by-two UJI correct counts,
historical Ridge group regressions and worst-group fixes/breaks, and the
tenfold worst-group reweighting value agree with the retained results.
The feedback counterexample and unequal-source ridge fractions are correct.
The report already distinguishes historical PEN test exposure from the locked
external transfer, preserves the failed cross-split identity assumption, and
does not elevate raw group tokens to authenticated users. Those qualifications
are necessary and sufficient for the descriptive comparisons made here.

The PEN-coordinate supplement supports a usual UNIPEN upward-Y convention
but does not certify this PEN instance. Keep the two directions separate;
do not promote the favorable arm to a retrospectively preregistered primary
result. The current report respects this distinction.
