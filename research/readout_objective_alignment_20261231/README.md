# Frozen readout objective alignment — 2026-12-31

Fixed base: 6cfe32e45411b6d7b7e9c7492ea76f368d882252.

The preselected protected-margin edit scores 2524/3498 correct on the once-used official PenDigits test, versus 2520/3498 for the unchanged prior: 25 recoveries and 21 regressions. This passes only the frozen weak empirical count gate. It does not establish significance, unbiased gate-selected utility, production adoption, PoUW net benefit, or general replacement of BP.

Read [RESULTS_ZH.md](RESULTS_ZH.md) for all nine arms, failures, timing and limitations, and [THEORY_ZH.md](THEORY_ZH.md) for the projection and finite-anchor protection argument. Both protocol versions permitted descriptive test scoring of all predeclared arms; the primary was never replaced after test access.

## Artifacts

- PROTOCOL.json, protocol_history/ and PROTOCOL_REVIEW_REVISION.json preserve the frozen protocol and its prefit independent review clarification.
- run_001/ preserves every arm's fixed weights, candidate bytes, eligibility, solver traces, training metrics and process costs.
- confirmation_001/ retains official-test metrics, all per-row predictions, exact input-validation receipts, source identities and native-process costs.
- certificate_001/ contains a posthoc certificate for the unchanged primal. Original SLSQP multipliers were not individually saved; newly reconstructed nonnegative multipliers are explicitly labeled. The signed float64 dual gaps are retained, including tiny negative values.
- RAW_ARTIFACT_MANIFEST.json inventories every member of the earlier sealed original archive; COMPLETE_ARTIFACT_MANIFEST.json additionally inventories later reports/certificates. PUBLISHED_FILES.json identifies the exact selected Git payload.
- FORMAT_RECEIPT.json records the repository's just fmt invocation on this isolated publication checkout. Original experiment output/source bytes are checked again after formatting.

The complete original archive is readout_alignment_raw_001.tar.gz, **3,458,698 bytes**, SHA256:

    60cdab3f89908ec1072982919b196b4d19bf4a1bf9b53e3b4dcd024b05879fc5

It contains all 102 original new-run artifacts, including the archived native sources, compiled binary, complete features, encoded fixtures and raw UCI files. The root audit retains it separately in the delivery archive; the Git manifests bind it exactly. Later certificates and reports are separate additions, not retroactively claimed as members of raw_001.

Large repeated feature/fixture files and the compiled executable are omitted from the selected Git payload, with all identities retained in the manifests. Exact historical native .rs snapshots remain in the sealed raw archive as immutable experimental inputs. To reconstruct the original execution layout, verify the archive SHA256 and extract it into an empty directory; do not overwrite a later publication directory or reformat historical snapshots. No original dataset, body output, candidate or solver result was regenerated for publication.

## Read coordinates correctly

CSV native feature columns are sample,label,f0..f7,l0..l9. Append bias 1 after f0..f7. WEIGHTS.npz uses keys weights and original_prior, both shape 9×10. Candidate files contain 166 little-endian float64 values; the first 76 are frozen body parameters and the remaining 90 are the readout in C-order. The QP vectors and constraint columns use F-order.

The original 21,510,946-byte predecessor RAW_RESULTS.zip is a distinct input, SHA256 68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f. Its original 64 mathematical controls and 12-process optimizer comparison were not rerun.

No production files or Agentd files are changed. The numerical core of this follow-up is a CPU-only float64 research artifact; the original measurement wrapper is explicitly Linux-specific because its complete-child CPU/RSS receipts use wait4.

## Independent fixed-artifact recalculation

root_verification/ contains the independently written root projection/constraint and paired-prediction recalculation and original result. It performs zero candidate fits and zero new body forwards. Its stationarity normalization differs from the original solver summary, and its 0.061-second wall is script-internal, not a complete-process timing. Both quantities remain labeled separately. The archived initializer comes from trained absorbing-profile numeric values evaluated here by a frozen reflected operator; it is not a compatible absorbing checkpoint repair.
