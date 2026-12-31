# Read-only adapter independent synthetic qualification

Before execution freeze all adapter code, this plan, the actual metadata-only
expected input/context JSON, and the existing ledger source dependencies.
Hashing the expected profile JSON does not follow its actual NPZ paths.
The qualifier creates all numerical fixtures under qualification_v1 and uses
only those synthetic paths. Actual archives must not be opened.

One bounded qualification process, seventeen named cases:

1. A complete six-by-three synthetic C/D fixture executes six batch summaries
   and three genuine local CLI subprocesses, twelve operations, eleven exact
   comparisons, one NPZ decode and two qualified array loads.
2. A wrong file SHA fails before archive decode.
3–7. Wrong input chain, parent identity, basis/head record, physical row order,
   and frozen context fail before decode.
8. Six separate array/archive refusals: wrong shape, dtype, nonfinite C,
   nonfinite D, array SHA, or extra archive member. Partial attempts remain.
9. Two late missing bound files are both reported and final checks continue;
   the experiment stage is mocked to create this failure.
10. Same-path aliases hash once; contradictory aliases fail before reading.
11–13. Mocked CLI launch, exit, and output-identity failures preserve process
   attempt/start/terminal distinctions and finally cost/log records.
14. An executed unequal exact comparison is marked completed but false.
15. Existing output directory/sentinel is preserved without source/data read.
16. Wrong source-freeze identity and a synthetic profile passed to the actual
   bootstrap gate are rejected without following any archive paths.
17. Duplicate JSON object keys are rejected by the new adapter parser.

The declarative context oracle is implemented independently in the fixture
module; it does not call metadata_context. All archive arrays are synthetic.
Mocked process rows are explicitly labeled and not counted as real CLI runs.
No actual main/operator run, model forward, candidate, optimizer, basis/gauge
recomputation, network distributed experiment, or actual C/D access occurs.

One CPU/thread, nice15, per-process address-space512MiB, rootCPU180s and
process-group wall180s, per-written-file8MiB. Whole child-tree CPU/wall and
waited-process RSS are recorded externally; internal timings are nested.
The qualifier is invoked once. A failed result is preserved; no automatic
retries or mutation of frozen source to relabel an execution are allowed.

After qualification, create a separate actual source/input/context freeze
that binds the qualification result and operator receipt. Root reviews that
freeze and decides the sole actual invocation. The qualifier itself cannot
grant or schedule actual execution.
