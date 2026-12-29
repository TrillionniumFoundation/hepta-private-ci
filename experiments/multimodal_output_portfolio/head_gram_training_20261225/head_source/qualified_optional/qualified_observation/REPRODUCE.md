# Reproduce the new synthetic observation/full400 qualification

The source is an isolated addition. Do not replace upstream files with current
branch HEAD, reuse a populated interpreter, or rerun any older qualification.
The four copied dependencies have exact SHA256 admission in
observation_dependencies.py. The child process admits the complete source and
environment before importing NumPy or model modules.

## Source-only preparation

Read THEORY_ZH.md, PROTOCOL.json and SOURCE_PROVENANCE.json. SOURCE_MANIFEST.json
binds every scientific source, four copied upstream files and the documents.
execution/EXECUTOR_MANIFEST.json separately binds the actual supervisor and its
plan, which names the scientific manifest. These are distinct identities.

The author used only source reads, hashing, AST/compile-without-import and
codespell before publication. A source review is not a numerical pass.

## One authorized first execution

After the root publisher supplies the complete immutable Git commit, run the
published supervisor once, with a new output directory:

```sh
PYTHONDONTWRITEBYTECODE=1 \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12 \
  /absolute/profile/execution/execute_once.py \
  --source /absolute/profile \
  --output /absolute/new/observation400_first \
  --published-commit COMPLETE_PUBLISHED_COMMIT
```

Replace only the three location/commit placeholders. Keep the fixed plan,
matrix, thresholds, source bytes and environment. The supervisor snapshots all
source bytes and itself, creates raw stdout/stderr, starts one child in a new
process group and never retries. There is no training or data argument.

The exact required local runtime is CPython 3.12.16 and NumPy 2.3.5. The binary
path, SHA256, implementation, package metadata and four thread variables are
admitted again by the child. This is a small local synthetic qualification;
it does not imply a new successful Colab/Kaggle resource admission.

## Limits and failure originals

The parent uses a 120-second monotonic admission/wait deadline. The child wait
is at most 90 seconds and bounded by the remaining parent deadline. The parent
rechecks immediately before Popen, after intent fsync and stream creation.
This is not a hard-real-time bound on parent I/O or scheduler delays, nor an
atomic clock-and-spawn guarantee. Termination has two separate 2-second grace
waits. Child native limits are CPU 85/90 seconds, address space 2 GiB, file size
4 MiB and 64 open files.

Each registered Ledger call reserves 128 KiB for a complete returned object,
4 KiB for intent and 4 KiB for return metadata before invoking the operation.
An admission or intent-write refusal is not counted as an actual invocation.
After return, completed increments and a data-only NPZ stores the entire
registered result and verifies its byte readback before any returned-call event
or caller diagnostic can check the cooperative quota. Nested arrays retain their dtype/shape/bytes;
Python float fields use explicit binary64 little-endian words in a typed JSON
tree within the NPZ. No pickle or executable object restoration is used.

The registered two-context results contain at most 8,288 array bytes; the codec
admits at most 32,768 array bytes and 64 arrays. The 128 KiB reservation is a
bounded layout/space-admission contract, not an operating-system allocation.
A serialization, filesystem, fsync or native-limit failure may still prevent
retention. That case explicitly records computation_completed and whether the
returned bytes reached fsync and byte readback; it is not called complete
retention. Later derived diagnostics may be absent after a quota failure, while an already
retained registered return remains intact. The first source's pre-retention
quota window is preserved in the separate unexecuted v1 archive.

Three additional fixed storage-only cases check preflight with zero calls,
retained bytes surviving a later diagnostic quota failure, and a completed
mock return followed by an injected write failure. They call no physical
operator and do not change the 37-forward/36-comparison scientific matrix.
An exception inside an operator may leave no returned internal intermediate;
the retained inputs, last complete state and counters are the valid prefix.

The store checks accumulated journal/array bytes after writes against a 64 MiB
cooperative guard. A final partially written file can remain after an I/O
failure; it is retained rather than silently repaired. Native FSIZE applies to
each file, including journal. The outer wrapper inventories all files even
after child failure and creates a complete original ZIP. A ZIP above 32 MiB is
kept intact and reported as transport failure, not resampled or truncated.
A hard kill of the outer process itself can prevent its final index; existing
raw prefix files must then be preserved, not called complete.

The output contains source, executor, CHILD_INTENT, raw logs, EXECUTION, the
child ADMISSION/PROCESS/FILE_MANIFEST, and data/RESULT or FAILURE plus all
returned arrays and journal. Transfer the complete original to the private or
public Library as appropriate; this new fixture has no private media/data.
Publish concise results only after the original identity is sealed.

## Interpretation

Successful completion would mean the frozen finite graph and derivative
qualification passed. It would not show better model quality, an independently
confirmed sensor benefit, native parity, codec correctness, an online
single-branch owner, a four-modality result, or global NDU/Merton optimality.
No baseline is selected and no old train/calibration/validation/test data is
read. Failure is a result and must be kept with the exact first source.
