# FIT64 risk-oracle startup successor v2

This is a new, explicit source/root/request successor after the retained v1
pre-science observation failure. It does not replace that failure or report an
oracle result. Root alone publishes, approves, materializes and dispatches.

## Exact change

The only new execution statement is `import warnings` in risk_start.py, before
the existing source admission and runtime snapshots. ROOT changes from the v1
directory to /dev/shm/ndu-fit64-risk-oracle-run-282018167c22-v2. No warning is
emitted, no warning filter is changed, and there is no discovery loop or retry.

Root's original failure and two read-only diagnostic observations are referenced
in FIX_PROVENANCE.json. The first diagnostic found exactly warnings,
_py_warnings and built-in _contextvars added during observation. Root's second,
single-line-preload diagnostic retained the original snapshot and all three
scientific modules: 106 modules were unchanged, 79 files were read fully,
83 opens/closes balanced, and no adapter/flow ran. This supports the startup
fix; it is not a successful v2 oracle invocation.

risk_entry.py, risk_runtime.py, the adapter, oracle, clock, INPUTS.json and the
original scientific output manifest remain byte-identical. In particular the
snapshot still rejects module-set changes during its own observation and the
before/after whole-file, metadata, module, mapped-file comparison is unchanged.
There is no assumed reuse of the MiniLM numerical catalog.

## Source and create-only materialization

The new root has only source_v1 and transport_v1 after materialization. Source
contains exactly 10 files / 150024 bytes / 6 Python modules. The three old
scientific H sidecars total 53453 bytes and remain original strings. Together
with the new AUTH there are 14 payloads, each read back fully twice. A single
receipt is the fifteenth file. Six Python sources are compile-only checked
before any directory or payload write; no candidate is imported or executed.

The materializer uses the original O_EXCL/O_NOFOLLOW, mode700/mode600,
whole-input pins, duplicate-JSON rejection, first-error and late-close logic.
run_v1 must remain absent. No existing failed root, original input, model,
workspace or source directory is overwritten or deleted.

The materialization CONFIG contains the complete SOURCE_BUNDLE string,
four-slot AUTH template and three original H strings. Its current template is
236475 bytes, below the unchanged 1MiB stdin cap. Root changes only AUTH.approved,
source_publication, source_freeze and expires_at_ms, then serializes the actual
stdin and binds its whole SHA256 to materialization args[6]. It must not leave
the template CONFIG hash in an actual request after changing AUTH.

The source-freeze pin is carried exactly in the materializer and scientific
request. The materializer returns the whole UTF8 SHA of the canonical AUTH it
actually wrote. Root uses that actual SHA as scientific request args[9].
The source/publication and actual materialization approval remain Root gates.

## Independent keys and unchanged work bounds

Materialize key:
ndu-fit64-risk-oracle-materialize-282018167c22-v2

Science key:
ndu-fit64-risk-oracle-saved-282018167c22-v2

Both use /usr/bin/python3.14 and original -I -S -B flags, CPU100 and nice10.
Materialization retains H120/work90/final110, 256MiB RAM, 1MiB stdin,
8MiB explicit reads, 2MiB writes, 256 explicit opens, 128 fsyncs and a 64KiB
receipt. The original free floor plus materialization/science headroom applies.

Science retains H120/work90/final110, 512MiB RAM, 512MiB explicit reads,
32MiB writes, 8192 read/write calls, 4096 explicit opens, 68 fsyncs, 32 output
slots and a 2GiB sampled free floor with initial 32MiB write headroom.
Each of the two runtime snapshots still caps 512 module names, 256 files,
32MiB/file, 128MiB total file bytes and 1MiB maps bytes.

The additional standard-library import's internal I/O is not fully intercepted;
the inherited disclosure stays false. Its real time is inside the outer H cap.
Both warnings source files are included in the current snapshot if loaded, and
must satisfy the original origin, complete read, SHA and metadata gates.
The observed 79-file count is evidence for the diagnostic, not a hardcoded
assumption or a reservation for the new execution.

The one adapter call, one solver invocation, flow cap4096, exp terms196608,
two root error-mass caps(10,11), fixed graph/teacher/readout pins and all other
original budget fields are unchanged. No boundary compression, new teacher,
fit, neural rollout, CAL/TEST read, model call or qualification replay is added.

## Results and failure interpretation

The normal eight output names, manifest protocol and terminal acceptance are
unchanged. Only a newly completed Root-reviewed H0 with full result, streams,
manifest and original before/after checks can accept this new technical call.
An oracle WorkLimit may be a completed adapter return while remaining
nonexhaustive. Outer timeout or any observation/I/O failure is not an oracle
WorkLimit and must preserve the original failure prefix.

All new science H/result/acceptance fields remain null. The v1 H1 remains a
zero-adapter/zero-flow failure. The successful preload probe does not fill those
slots. The previously observed common-clock negative quality is unchanged.
