# First real two-process HCSN circuit run: main passed, suite failed

## Outcome

The first registered process suite ran once from source
`7ffa72b513ad05dc38b872f08d0aab4eba1fbf08`. Its outer job exited 1.
The main child exited 0 and passed its numerical, full semantic, native-prefix,
and natural-overlap gates. The missing, duplicate, and timeout probes were
**not attempted**. The original `SUITE_FAILURE.json` remains unchanged.

The outer inspector incorrectly treated the second return of `read_trace`
as canonical logical bytes. For a sharded trace that return is the 1,170-byte
index; the complete canonical object is 631,847 bytes. Their distinct hashes
are retained. The main child's comparison already used the complete object.
This evidence does not relabel the failed suite as successful.

## Actual finite work

| Item | Actual result |
| --- | --- |
| Fixed circuit | 4 cells, 8 state coordinates, B=2 |
| Atomic owner publications | 128 |
| Existing native scalar returns | 512, 256 per independent worker |
| Independent host integer checks | 256 |
| New reference backend / Picard evaluations | 0 / 0 |
| Complete semantic entries compared | 388 |
| Explicit function identity correspondence | 65 realized versions plus 2 probe candidates |
| Positive worker-work overlap batches | 128 of 128 |
| Sum / minimum / maximum intersection | 95,846,168 / 297,999 / 1,778,183 ns |
| Missing / duplicate / timeout main-suite probes | 0 / 0 / 0 |

Both worker processes read the same frozen prestate and complete parameter
version. Each batch was published once after both slots had been checked.
The 64 scheduled nonzero bias edits were manually prescribed function
version edits. They were not learned model weights.

The work intervals surround `NativeRenewal.step` and include native-prefix
retention. They establish naturally overlapping process work on this host.
They do not establish overlap of native instructions, CPU parallel speedup,
or training speedup. Router probabilities and peer mixing remain host Python.
The existing renewal ELF was reused; this run did not compile a new HIA kernel.

## Complete retained artifacts

`PROCESS_FIRST_RUN_EVIDENCE.zip` contains all source/development/control
directories, their exact commands and original durable tool output, the
frozen source package, transfer/preparation records, and the complete Linux
execution archive. `MANIFEST.json` binds every member by byte count and SHA256.

Inside the outer archive, the Linux bundle is
`session/state-router-process-v1/linux/PROCESS_FIRST_RUN_EXECUTION.zip`.
Its 102 members include all 64 source files and the frozen manifest,
the old reference archive, the untouched failed suite, successful main child,
five semantic shards and index, 1,734 main events, 2,063 IPC events, both
workers' commands/stdout/stderr/final reports, and both 514-record native
prefixes. All prefixes and 128 two-slot response pairs were read in full.
The data-only audit reconstructed the complete semantics, checked the typed
identity mapping and raw arguments/returns, and created no new Cell calls.

The Linux bundle SHA256 is
`80d0ac9b72d037727f2d6e2d994dc60a2f9d52d5cbbea59fad2e4f064e55bcaf`
(9,046,140 bytes). The canonical complete semantic SHA256 is
`9ed7d5cc28f154024560bf0cf46f4efed16878431584c8b2ce0acd6656185f61`;
the separate index SHA256 is
`8f9e3a2cca05657f1531d7c8efb99039cb53aef943af19f10aa0ff7295985e86`.

## Costs and failures retained

The outer suite reached its failed publication after 6,571,489,580 ns.
The successful main child plus its log publication took 6,429,334,683 ns.
The receipt includes per-phase wall/CPU measurements, worker group CPU,
IPC retention costs, and artifact transfer/audit costs. Nested scopes are
overlapping measurements and must not be added as independent costs.

Development executed 41 focused test methods: 38 passed, and 3 expected old
deadline controls failed before the deadline fix. It used 18 real reference
worker processes and 12 reference pair evaluations, plus 2 ordinary process
cleanup controls. No development native calls occurred. The original
qualifier wrapper's trailing-EOF diff-check failure is retained with its AST
equivalence record and no test rerun. An oversized rejected tool request is
also retained. A later read-only inventory helper failed on a wrong IPC path;
that helper's partial output and traceback remain, and the complete archival
audit succeeded against the actual `workers/ipc/EVENTS.jsonl`.

The next change is a narrow inspector correction and data-only readback of
this actual main. Any continuation of the three unattempted probes must have
a separate prospective source/plan and a six-scalar-call budget. This main
trajectory is not to be rerun or retroactively attributed to the new source.
