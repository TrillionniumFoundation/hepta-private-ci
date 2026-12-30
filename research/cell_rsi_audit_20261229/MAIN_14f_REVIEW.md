# Second fixed main increment: 14f3088

The initial inventory remains frozen at `2b59076f64d65e5068fddbbae5590b07c517368f`.
After the separately recorded nine-commit increment to `07111fcb2be4c72dd75695acb45d32dd5958f318`,
main advanced 43 commits to `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4`.
The full local Git diff contains 308 changed paths, not the 300 paths returned
by the capped compare API. The resulting tree has 29,627 entries. Identities
and byte counts are recorded in `MAIN_INCREMENT_14f3088.json`.

None of the nine production/test files in the first repair commit changed
in this increment. Existing qualification records below were inspected, not
rerun or added to this audit's execution counts.

## Joint memory theory is now present

`research/hcsn_continuation_20261229_r2/MEMORY_FEEDBACK_ZH.md` and
`tools/hcsn/memory_feedback_20261229_r2/admission.py` now provide a finite-bank
joint readiness/memory condition. The gate consumes a proven influence matrix,
caller-selected decay rate and strictly positive shared memory-bank weights;
it distinguishes normalized lowpass from raw convolution. The four source
identities for the saved 5,040 checks match the fixed main.

`MEMORY_REGENERATION_ZH.md` also establishes a finite-state, finite positive
memory-bank regeneration coupling with bounded firing rates and positive
recovery. It proves a unique invariant law and a bounded Wasserstein forgetting
bound without requiring small gain. Its saved initial 130 checks belong to the
archived v1 sources. A subsequent raw-ratio precision correction has 19 targeted
checks, with the old 130 results retained; it is not a fresh 130-check run.

The argument does not establish total-variation mixing, a useful uniform rate
as the slowest mode approaches zero, or an infinite-spectrum limit. For the
actual 111/151-mode diagnostic banks, the explicit conservative rate is so small
that the reported finite-date bound remains the diameter bound. These are proof
constants, not measured mixing times. A raw model must also qualify the larger
memory domain, rather than reuse an HX derivative check limited to [0,1].

The new `JOINT_LOWPASS_COMMON_NORM_ZH.md` in this change is a narrow adaptation:
actual fixed HX parameters, lossless binary64 inputs, cell-specific mixtures
including zero entries, and one common norm for the entire admitted weight
class. It preserves the upstream general theory and adds one shared-bank
cross-check. Its protocol and actual execution evidence are recorded separately.

## Persistent content context has a real functional result

`research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/`
retains a unique historical ROG execution. Image and speech each use four
original training inputs and fixed context heads, with no optimizer update.
The persistent C coordinate feeds each actual HCSN event; the decoder receives
the original readout, with no direct input/C bypass.

Saved results contain 38 NDU forward episodes, 3,040 bisection iterations,
two implicit and two explicit-chain backward calls, 16 directional finite
differences, 45 fixed interface rejections and two terminal guards. All fixed
signal gates pass, with zero weak signals. The independent public audit records
63,669 checks; it did not deserialize the 48 private tensor files or rerun model,
root or backward computations. Public raw results and the qualification's
source freeze are retained upstream.

This establishes the declared fixed two-modality functional/gradient connection.
Training quality, semantic alignment, durable owner state, concurrency isolation
and native memory integration remain separate work. The earlier Initial54
weak-signal failure and unfavorable video/speech comparisons remain valid records.

## Native HIA has advanced within explicit small profiles

The new narrow scalar gates and weighted aggregation include actual native
execution records. The detailed identity review is in `RUNTIME_HIA_AUDIT.md`:
the n<=4 gate retains 10,439 native cases, 12 direction controls and two
quantization supplement calls; the n=2 gate retains 29 new and 42 prior-kernel
comparisons and five solver-result identities. The mac32 package contains 942
native calls and its object/ELF plus compressed measurement ledger in Git.

This audit rechecked the saved mac32 measurement and its 101 extracted inputs
without rerunning native computations. The first two packages reference separate
object/ELF attachments, so the public-tree review does not claim to reread those
binaries. Their 15/20-file publication manifests and the 62-file mac32 manifest
match the saved identities.

The installed catalog, backend, worker and helper identities are unchanged from
the mac32 evaluation. These small scalar profiles do not qualify the full
151-mode borrowed-memory loop or the full Temporal V2 workload.

## Initial PR checks remain accurately reported

For source commit `5f642fb41097c3b2eb5147a53e3eaa33b7f8d849`, the whole-repository
Codespell job reported 228 spelling-error lines, none in the nine changed files.
The blob-policy job failed during Fence runner initialization before checkout
and before any file-size test. These failures are retained in
`evidence/initial_pr_ci_observation.json`; no gate was disabled or reclassified
as passing. Later commits require their own CI result.
