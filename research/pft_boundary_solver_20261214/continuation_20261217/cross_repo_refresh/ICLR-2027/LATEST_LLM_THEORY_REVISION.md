# Current LLM Theory manuscript: revised JMLR source

Updated 18 November 2026.

[Manuscript PDF](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/manuscript.pdf) · [Canonical TeX](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/source/main.tex) · [Original JMLR entry](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/source/JMLR.tex) · [Point-by-point response](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/response.pdf) · [Cover letter](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/cover_letter.pdf) · [Complete source and experiments](https://github.com/TrillionniumFoundation/hepta-papers/tree/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory)

The canonical revision is hepta-papers commit `c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e` on `journal/jmlr`, audited from `2a8cc1813aa2e6c20a8adfb56ec39e028c3432fa`. It retains the original seven-section JMLR organization, principal notation, and forward-backward construction. The coupled global finite-horizon theory, sharp limit, recursive HJB inequalities, optimizer-derived field, value-transfer results, smooth onset laws, and joint-learning extension remain the main contributions.

## Conditional-law bounds and recorded-path analysis

The revision adds a two-sided time-uniform bound using the conditional cumulant-generating functions of the actual logarithmic growth increments. A fixed finite collection of exponential parameters yields boundaries valid simultaneously over optimizer steps, up to the stated predictable exit. For finite training panels, the conditional cumulants are explicit log-sum-exp expressions over contexts.

A retrospective analysis applies 17 fixed exponential parameters to all 20,197 recorded factor updates on 48 paths. At total error level 0.05 across the 48 paths, final two-sided widths are 2.77%–4.59% of the bounded-difference widths under the same error allocation, with median 3.63%. Every recorded fluctuation is inside the resulting band. The analysis takes 20.830 seconds; replay passes 101,081 checks, and an independent implementation passes 699 checks, including three complete finite trees with 2,085 terminal paths. These counts are numerical verification checks, not additional training samples.

[Protocol, raw bands and reproduction](https://github.com/TrillionniumFoundation/hepta-papers/tree/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/experiments/evolving_cgf) · [Analysis results](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/experiments/evolving_cgf/SUMMARY.json) · [Independent checks](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/experiments/evolving_cgf/VERIFICATION.json) · [Theory audit](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/THEORY_AUDIT.txt)

The retained joint-adapter study contains 24 independent context streams, 72 matched-rule trajectories, and 20,615 optimizer updates on fixed GPT-2 and Pythia-70M pretrained features. The current execution adds probability bounds and analysis of those recorded paths; it adds no neural-training runs. The complete earlier adapter, whole-backbone, objective, token-loss, and cost results remain available.

## Review coverage and final documents

All 16 Makefile verification commands pass. The 376 pre-existing scientific records retain their content hashes. Both original referee reports and the complete AE decision were reread, and all 15 concerns have specific responses, manuscript locations, and evidence. The final response contains 130 references to 79 distinct manuscript labels; all 15 rendered location paragraphs agree with the final manuscript.

The manuscript has 78 pages, the response 10 pages, and the cover letter one page. Every final page was visually reviewed. The PDFs use embedded fonts, with no Type 3 fonts, missing references, LaTeX warnings, or overflowing/underfull boxes. All 16 active references are formally published journal or main-conference papers.

[Final audit](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/FINAL_AUDIT.txt) · [Build and PDF hashes](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/BUILD_REVIEW.json) · [Response visual review](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/RESPONSE_VISUAL_REVIEW.json) · [15-item response matrix](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/matrix.json) · [Original-report coverage](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/original_report_coverage_20261118.json) · [Numerical execution record](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/NUMERICAL_RECHECK_20261118.json) · [Reproduction guide](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/REPRODUCE.md)

The original AE decision remains a rejection encouraging further development. Response coverage is recorded separately from the broader empirical questions of general representation and capability formation during whole-backbone learning, and sustained quality per complete computation across longer training and additional scales.

## Source lineage

- Original JMLR import: hepta-papers commit `dee656b7b4042edfcc254c541f87fe10a4248d2f`, `papers/LLM_theory/source/JMLR.tex`.
- Developed ICLR scientific source: commit `8291b2959b0be6080603a94bed96da5d677d1d01`, including R45–R48.
- This audit's baseline: hepta-papers commit `2a8cc1813aa2e6c20a8adfb56ec39e028c3432fa`.
- Canonical revision: hepta-papers commit `c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e`.
- [Integration map](https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/review/iclr_integration.json)

R45–R48 remain available in the development history.

---

# Archived R45 revision

- Branch: `paper-llm-theory`
- Current complete revision: `revision_2026-09-26-r45`
- Manuscript: `revision_2026-09-26-r45/main.pdf`
- Source: `revision_2026-09-26-r45/main.tex`
- Response: `revision_2026-09-26-r45/AUTHOR_RESPONSE_R43.md`
- Latest report addressed: `REFEREE_REPORT_ICLR2027_GPT56_SOL_R43.md`
- Complete parent: R44, `f9010d818b95590052eb91263137f8b8b637ad79`.
- Main text: 9 substantive submission-format pages; complete PDF: 132 pages.
- PDF SHA256: `6b5e6f94183e0e1f0b65b514baa2168e9815934a4e8d865455884608de580c9e`
- Scientific execution: 36236251589, all 48 cells; unchanged raw-evidence publication: 36237044019.
- Exact-source build input: `d74d9443580fc3bd186e4fb77f8990caf8a7cd53`.
- Complete build workflow: 36238435816.
- Build audit: `revision_2026-09-26-r45/validation/R45_BUILD_AUDIT.json`
- Review package: `revision_2026-09-26-r45/R45_REVIEW_DOCUMENTS.zip`

R45 adds exact full-vocabulary nonlinear module control on frozen GPT-2 and
Pythia-70M, three texts, and twelve trained adapters (only two pretrained checkpoints).
All 48 conditions are executed; complete-module stress objective gains over myopic
are 40.76--61.32%, not equal language-loss gains. Unseen-panel changes are mixed.
Primary/family one-future-path positive counts are 37/48 and 13/48. The registered
96 split executions contain 72 distinct RNG seeds; 24 cross-model reuses are
explicitly audited, without within-cell calibration/validation overlap or claims
of independent cross-cell replication. Independent reaggregation checks 9,984
scalar statistics and 2,496 arrays; full-vocabulary derivative checks cover 24
parameter points. Fixed-cache equality, expressivity, and perturbation proofs are
included. All R44 and earlier scalar/multidriver, monotonicity, affine-martingale,
HJB, switching, heterogeneous, nonconvex/AdamW and adverse records remain intact.
Full raw arrays are committed on this branch; the review ZIP includes exact
compact evidence and all manuscript sources. This is a repository re-review
revision, not an OpenReview upload, a universal backbone-control claim, or an
acceptance guarantee.
