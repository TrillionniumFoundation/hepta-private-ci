# Independent head width: implementation qualification

The candidate builds on the published population integration
`813f003360a43273308903438e70c10a6926978b` (PR #8292). Its numerical baseline is
the same original `3ade4c445f1994baae54ef4988320e32a5e3a98a` / `60f4d384…` code.
Four product files add an explicit head width while preserving the original
TemporalConfig, six-position constructors, default RNG/array semantics and
configuration digests. No recurrent, forward, BPTT, loss or Adam equations change.

The default source gate requires the existing 42 tests plus 12 new methods:

```sh
python3 qualification/cell_head_width_20261209_ef27/run_gate.py \
  --output /absolute/new/results
```

It uses provisioned Python >=3.10 and NumPy 2.3.5, keeps the original executor's
clean-checkout/CI lane requirements intact, and reuses only its generic bounded
execution function. A partial source projection reports no Git checkout commit.
This independent engineering record grants no CI approval, merge or adoption
authority; formal repository CI remains required.

The new methods create original constructors and trained checkpoints in a
separate interpreter from 15 exact original Git-identified source files. The
compressed fixture SHA256 is
`0873a938bb89bf00c805da7aa3eee908bbaa97e11d422251ca815c2ba61ad20e`.
They then exercise array-by-array bitwise compatibility, unequal-head finite
differences and real Adam, current save/load, fresh-interpreter timed restore,
unknown schema rejection, identity rejection and parameter budgets. NPZ
container byte equality across environments is not claimed.

For the **12 new methods only**, successful execution is expected to perform
11 physical Adam steps (five original-source fixture steps plus six candidate
steps), 14 full BPTT calls and 446 finite-difference loss forwards. The existing
42 methods additionally execute their original model work. No test count is a
scientific task-benefit sample. Both old-source and candidate checkpoint evidence
is retained outside the source tree when this gate supplies its evidence path.

The cloud launcher writes the full source projection and attempt into a unique
private directory under `/tmp`, then exports a tar with stable arcname. Original
stdout, checkpoints, source bytes and failures are preserved in that tar; the
working directory receives only the archive and small result/source artifacts.
This prevents a collector from separately processing every extracted test file.

## Actual independent Linux engineering result

The frozen source was executed once on HeptaRuntime Rog with provisioned Python
3.14.4 and NumPy 2.3.5: all 54 tests passed, with no skipped tests. The complete
source projection, original-source checkpoints, cold subprocess results and logs
are retained in `rog_fallback/rog-evidence.tar.gz` (614677 bytes, SHA256
`c56e485c3475973f71368877def6018e672a4f6630e4ac5404047d1e99a3a92b`).
See [the execution record](rog_fallback/README.zh-CN.md) and
[the copy manifest](ROG_EVIDENCE_COPY_MANIFEST.json).

The original independent verifier miscounted one successful test because nine
SQLite ResourceWarnings split its status line. Its first failure and complete
source remain in `rog_fallback/verifier_revision_v1/`. A method-boundary parser
revision, independently reviewed and checked against 14 pure log examples,
verified the same unchanged archive: 289 checks passed. The warnings remain in
the logs and are investigated separately in
[the SQLite review](rog_fallback/SQLITE_WARNING_REVIEW.zh-CN.md).
No model or behavioral test was repeated for this parser correction.

The earlier Kaggle submission remains of unknown execution status after its
official read-only `kernels.get` recovery returned 403. Rog uses a separate
execution identity; its result does not change that history. This result also
does not substitute for the repository CI's Python 3.12 environment or authorize
adoption. There are zero independent scientific task-benefit samples here.

The retained execution README describes its original directory layout. To use
its read-only verifier, extract the tar into a separate `collected` directory;
the curated tree does not duplicate the extracted 110 files or download chunks.

The standalone cloud launcher's explicit `isolated-numpy-pin` dependency policy
prepares NumPy 2.3.5 in its private `/tmp` target. The separate pip command has a
45-second limit and retains its raw output, return status and installation report.
It does not change the repository requirement or the host environment. A fresh
gate interpreter verifies both the imported version and its private target path;
that target precedes candidate scripts in the test and cold-restore interpreters'
`PYTHONPATH`. No test runs if preparation or this check fails. The dependency
target and all preparation records stay in the final archive. `--dependency-policy
provisioned` skips this preparation and requires the already provisioned pin.
The cloud default test deadline is 60 seconds; the original direct gate retains
its 90-second default. These are execution limits, not requested experiment lengths.
