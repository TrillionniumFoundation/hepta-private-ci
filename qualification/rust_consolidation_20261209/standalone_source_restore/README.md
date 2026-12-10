# Standalone Rust source restoration and actual execution evidence

## Source identity and integration

The tests recorded here ran the restored source at commit
`0c8d346059a5ccbe5eb1a7b9d0d4c9bcbfa79306`.
Its tree is `24789063264823cf84bec39d768cb75e66079094`,
and its restoration baseline is
`93508b1a3681c97b6213fd0236f164b428e72e56`.

The source integration object is
`e4900ed9ccbce2d0b82f908c7b53eaa563cfd2fd`, with ordered parents
`f95c3c6e2b9f3f4dc49b6cfeb4bcbe3f390d62d1` and
`0c8d346059a5ccbe5eb1a7b9d0d4c9bcbfa79306`.
Its tree is `72f44ddd98e1eb36f3bd274bd2fa792c3e44bba2`.

The complete `tools` and `.github` subtrees of f95 are identical to
the corresponding subtrees of the 935 baseline. The executed restoration changes
only these two root entries, with `tools` changing only `hcsn`
and `.github` changing only its blob-size allowlist. The integration
therefore applies the exact tested restored subtrees while preserving the rest
of f95. The baseline, executed-source, current, and predicted new root trees
were independently serialized and checked against Git SHA1. This is an explicit
whole-subtree preimage proof; the API proof does not pretend a local
`git merge-tree` command was executed.

The exact delta contains 238 files: 237 additions, including 21 Rust sources,
and one allowlist modification. There are no deletions or changed HIA paths.
The original recovery audit identifies 234 files in five recovered research
directories. The tested candidate also adds the R15 law, R11 numerical kernel,
and R12 cell Python dependencies required by the recovered verifiers.
The R12 `PROTOCOL.json` differs from its original preserved blob only
by one trailing newline; parsed JSON and all nontrailing-whitespace bytes agree.

All pre-existing allowlist content is preserved byte for byte. Only these two
exact immutable archive paths were appended, with their actual SHA256 comments:

- `tools/hcsn/unified_cell_r12_20261031/evidence/NATIVE_EVIDENCE.tar.gz`
  (671870 bytes; SHA256
  `dfa3b7c4bd8bbf32f5c4e339217bb8e6191a589571186a0697eebe51151f781c`).
- `tools/hcsn/unified_cell_r12_20261031/evidence/TRAINING_ARTIFACTS.tar.gz`
  (904750 bytes; SHA256
  `c78a2991a82534478587c90486017e149e919f8e400202d6fcd062d080354af7`).

The existing 512000-byte policy threshold is unchanged. No broad glob was added.
This package's physical files are each below that threshold.

## What actually ran

`RUN_RESULT.json` records successful direct Rust compilation of the
financial R20, kernel R19, owner R18, owner R19, and runtime R20 executables using
Rust 1.96.0, edition 2024, and `-D warnings`.
It also records the R12 native build and the kernel closed-form probe.
`BEHAVIOR_RUN_RESULT.json` records all seven original owner R19 cases,
the pinned numerical environment setup, and the R12 native numerical contract
and event replay tests. The original individual command outputs and result
files are preserved in the raw payload.

The numerical behavior tests used the newly created virtual environment with
NumPy 2.3.5, SciPy 1.17.0, and mpmath 1.3.0, as recorded by the command receipt
and installation output. `ENVIRONMENT.json` describes the initial
global Python environment (NumPy 1.26.4 with SciPy/mpmath absent); it must not be
presented as the environment used by the subsequent numerical tests.

The R20 executions are separate evidence:

1. **First full attempt failed.** `R20_RUN_RESULT.json` records exit 1
   after 20.332 seconds in namespace 20261209, with 16 generic worlds and
   4 financial worlds. The wrapper assertion failure, complete failed case
   output directory, and underlying runtime logs are retained. The parent
   diagnosis identified the 02_02 owner-restart read timeout/EAGAIN; any matching
   raw witness is indexed in `RESULT_SUMMARIES.json`. This failure is
   not erased by later successful runs, and no source fix is claimed for it.
2. **Controlled repetition of the failed case passed three times.** The
   recorded repetitions used the same binary, inputs, and assertions.
   Their `RESULT.json` reports three results, each with 3 effects,
   fee 120, and the same owner/provider journal hashes. This is three repeats
   of one case, not three complete campaigns.
3. **A fresh complete run passed.** `R20_RERUN_RESULT.json` records
   exit 0 after 105.436 seconds with the same source, binary, namespace,
   world counts, and assertions, using a fresh output directory. The full
   `RESULT.json` reports 180 recovery cases, 15 negative/intervention
   cases, 605 native processes (581 owner/provider and 24 identification
   processes), 20 total worlds, and `passed: true`.

The R20 binary SHA256 is
`297835e191bf70e30a0231c8d9c0da731c0e7f64237dc105564f991b883fae95`.
Raw output and executable hashes bind the receipts to the tested artifacts.

These are actual engineering validation runs on the stated restored source.
The historical source and archives retain their original scientific claims
and limits. This work does not claim to have rerun historical scientific
campaigns, establish production admission, cover hostile writers, paired
rollback, power loss, or prove behaviors outside the recorded local
Linux IPv4/fsync process-death profile.

## Evidence layout and verification

`MANIFEST.json` binds all compressed chunks, member-index shards,
excluded-artifact indexes, readable receipts, and supporting files.
`payload/` contains consecutive chunks of one deterministic gzip tar
stream. Member indexes record the exact path, length, and SHA256 of every
retained raw file. The raw stream includes only the known validation output
directories, original top-level test logs, fresh R12 build receipts, original
source/archive audits, and the explicit integration preimage proof.

Generated executable contents, the virtual environment, and negative-control
`alternate_artifact` / `identical_artifact` contents are not
archived. Generated executables and excluded control artifacts are inventoried
with their actual sizes and SHA256. Other negative-control output remains
retained. The broad checked-out source directory is excluded because its exact
Git objects are restored by the source commit; only the exact fresh R12 build
output directory is inspected for execution receipts and binary hashes.
Any nonregular runtime objects are recorded separately and never extracted.

Run this read-only verifier from any checkout containing this package:

```sh
python3 qualification/rust_consolidation_20261209/standalone_source_restore/verify_evidence.py
```

The verifier hashes every physical chunk and index, checks every raw tar member
without extracting or executing it, rejects duplicate or unsafe paths, checks
all readable receipts, and reports the verified counts. It does not rerun
compilation or scientific experiments. The sealing procedure itself is retained
as `BUILD_PACKAGE.py` for review; it is not needed for verification.
