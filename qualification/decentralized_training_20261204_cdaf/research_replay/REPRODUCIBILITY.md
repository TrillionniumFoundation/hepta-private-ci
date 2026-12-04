# Offline reproducibility of the frozen PEN/UJI evidence

One new, isolated, offline replay succeeded using the retained original scalar
library. This is a **post-exposure reproducibility check**, not new training,
model selection, or a fresh independent evaluation. No sealed runner, plan,
lock, result, or original evidence ZIP was modified.

## What was independently checked

The original evidence ZIP contains 32 manifest-listed evidence files and two
packaging files, for 34 ZIP members. Every stored SHA256, original/decompressed
SHA256, byte count, and exact member set was verified. Inner experiment
manifests, the training-provenance receipt, and the UJI pre-execution lock were
also checked against the supplied bytes.

| Comparison | Observed result |
|---|---|
| Historical PEN source mapping, all 7,494 train and 3,498 test rows | Exact match |
| Historical PEN complete retained metrics and paired group statistics | Exact match |
| Original PEN full-test prediction/event/logit packet | Exact SHA256 match |
| UJI labels and all 11 writer IDs | Exact byte match |
| Both UJI transformed input arrays | Exact byte match |
| All eight UJI F32 logit arrays, 17,600 words total | Exact byte match |
| All retained UJI metrics and paired writer statistics | Exact match |

The historical source-group experiment did not retain its three edited heads'
old per-row logit arrays. Their full stored summaries were reproduced exactly;
that is not a bitwise comparison with absent historical arrays. This replay
now retains its own complete PEN logit arrays under an explicitly later
identity. The original PEN full-test packet does have a retained reference:
`cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb`.

The one replay used 3.394475442 process CPU seconds, 0.035241 child CPU seconds,
and 3.467649876 measured wall seconds for imports, archive extraction, bindings,
16 complete forward batches, all comparisons and output-array writes. It used
zero training steps, teacher calls or downloads. A 20-second CPU hard limit
was set. Interpreter startup and the final receipt write are outside the
timer. There was no failed model replay or retry.

`offline_run_01/REPLAY_RECEIPT.json` SHA256:
`08c9a7845c618c4966fe8603b765741d8c13a7f59a669cb30c5779354a6a5a06`.

## Minimal offline command

Keep the original `RESEARCH_EVIDENCE_PACKAGE.zip` and this supplement. On the
recorded Linux x86_64 environment, Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and
the `gzip` executable were available. PyTorch, scikit-learn and a Git checkout
are not needed for this replay. The original library was qualified with the
recorded glibc 2.41 runtime; other platforms were not tested by this check.

From a directory containing the original ZIP and the extracted `research_replay`
supplement, run:

```bash
python3 research_replay/offline_replay.py \
  --evidence-package RESEARCH_EVIDENCE_PACKAGE.zip \
  --inputs-package research_replay/REPLAY_INPUTS.zip \
  --output /tmp/hepta-pen-replay-20261204-01
```

The output path must not exist. The adapter creates it exclusively and writes
replay outputs there. It checks both input-archive digests before extracting
them, checks all relevant nested pins, blocks Python network connections, and
does not execute the frozen runners' original download entry points.

The original scripts hardcode the former scratch source directory. The UJI
lock also contains an absolute scalar-library path. The adapter resolves that
pin to the identical retained library in the new input directory, recording
the relocation. It compiles the original function definitions from their
unchanged ASTs; module-level paths, timers, acquisition and `main()` are not
executed. Selected-function source hashes appear in the replay receipt.
The four checkpoint byte identities, data, transformations and metric
functions remain unchanged.

The optional `--rebuild-scalar` flag builds the pinned C source with
`gcc -shared -fPIC -O2 -ffp-contract=off ... -lm`. A rebuilt library gets its
own SHA256 and an explicit `locally_rebuilt` designation. It is not accepted
as the retained binary by name: the receipt separately records whether its
bytes coincide, and all output-parity requirements remain strict. **That
optional build mode was not run in this audit.** A compiler or libm difference
that changes the sealed outputs causes failure and leaves its diagnostic
directory; there is no automatic tolerance relaxation.

## Input origin and exact identities

The dependency ZIP supplies four checkpoints, both unchanged public datasets,
the scalar C source, its retained original ELF, and repository LICENSE/NOTICE.
It is 2,008,631 bytes, SHA256:
`d4fff5a020fd4bff1784f5a7b5cf11ab32be17dc786422cda827fccbcea18a45`.

Repository: `TrillionniumFoundation/hepta-private-ci`.

| Input | Fixed source commit and path | SHA256 |
|---|---|---|
| Original | `494689d10dde0883f9140b9ed6c42f1c97833fac`, `codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin` | `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74` |
| Ridge | `8e801bc4ba4eff8f18f28f8f2f70e8f765cf762e`, `qualification/wsp_pen_readout_audit_20261204/candidates/ridge_17.bin` | `3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411` |
| CE | Same `8e801bc4ba4eff8f18f28f8f2f70e8f765cf762e`, `qualification/wsp_pen_readout_audit_20261204/candidates/ce_lbfgs_17.bin` | `62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335` |
| LDA | `3923bd6925ffe74e63c16544f7bc9811ef031919`, `qualification/wsp_pen_lda_followup_20261204/run/candidates/lda_17.bin` | `50a6a076fd5fe97d628f04cae6d4979fb476fdac711bc3888f6a0ddfc887cfa3` |
| Scalar C | `8e801bc4ba4eff8f18f28f8f2f70e8f765cf762e`, `qualification/wsp_pen_readout_audit_20261204/pen_scalar.c` | `2cf7cc25cff22673d27d08a1995d3c940b67ed6535b7e28a0eb3518edf5d0d57` |
| Retained ELF | Existing build of the preceding C source; Linux x86_64, `.comment` records GCC 14.2.0 | `2fc830df9729cc480093d7517493cb7861326e6ca7f1d79aa9e8ef19f7e30cc2` |

The original, Ridge, CE and C-source files were compared directly with the
fixed Git objects. The LDA local Git-blob hash
`59061970660d06d33c7e83024bb9a336db2e7864` matches the fixed GitHub directory
entry at the stated commit. Complete source URLs, Git blob identities and byte
counts are in the input manifest. The retained ELF's source/build metadata is
distinct from a fresh reproducible-build claim.

PEN archive SHA256:
`1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`.
UJI archive SHA256:
`06e484103d21ead80ec7675059d3ffe66f39f51bfcb9c77a00fbbfb1c85546dc`.

PEN attribution: E. Alpaydin and F. Alimoglu (1996),
[Pen-Based Recognition of Handwritten Digits](https://doi.org/10.24432/C5MG6K),
UCI Machine Learning Repository, CC BY 4.0.

UJI attribution: D. Llorens, F. Prat, A. Marzal and J. Vilar (2007),
[UJI Pen Characters](https://doi.org/10.24432/C5731G),
UCI Machine Learning Repository, CC BY 4.0.

Both distributed archives are unchanged. Digit filtering and coordinate
conversion are the documented experimental adaptations. The data licenses do
not relicense repository code; the repository's original LICENSE and NOTICE
are supplied separately in the input archive.

## Seals, packaging and scope

The adapter SHA256 is
`7a398b5cd45cb832a86c1b87f57a80e4db64e737d546939d4d106a459f7426c6`.
`PRE_REPLAY_LOCK.json` was written before the replay; its SHA256 is
`e635dd8dca1860fa11f4fc0cc59f4c8a659cfc6bbcad36cb368e11bb9cd761d4`.
An earlier preparation lock is retained: before any model execution the
dependency archive was amended to include LICENSE/NOTICE, with no changes to
candidates, preprocessing or the experiment. It is not a failed model run.

Large replay JSON files in this supplement are gzip-compressed. Its manifest
retains both original and stored digests; decompress to the original filename
when verifying the generated-file identities in the receipt. The extracted
evidence/input copies from the run are omitted to avoid duplication: their
original archives and exact digest checks are supplied.

The original evidence ZIP remains SHA256
`79d0a5ae0e1a88274212ef6db13d732de490122b31c476b3808e14a48a374886`.
This replay establishes reproducibility at the comparison granularity above
on the recorded runtime. It does not resolve PEN's coordinate semantics,
change either UJI arm's status, demonstrate external-user retention, or provide
another independent statistical trial.
