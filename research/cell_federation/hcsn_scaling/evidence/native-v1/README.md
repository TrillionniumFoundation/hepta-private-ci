# Retained fixed-N convex-routing scale experiment

All eight registered native cases and their eight integer reference counterparts
completed. The complete main factor, proposal, read-state, block-return and exact
fixed-point records agree across hosts. Every actual native request and return
is additionally bound to its worker, Cell, batch, old state and operator version.

The native run contains **15,360 scalar calls**, **7,680 Cell updates** and
**4,864 global transitions**. Serial N=32 refused all 2,048 fixed 4,096-word
proposals, retained generation zero and still executed every planned state
transition. Its peer-influence witness counts are zero. Other cases accepted the
registered edits and have nonzero influence witnesses for every Cell.

## Actual native observations

| N | Scheduler | H | B | Transitions | Accepted | Refused | Native scalar calls | Native case wall s | Native case CPU s |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | serial | 4 | 1 | 256 | 256 | 0 | 512 | 3.749797 | 2.568046 |
| 4 | atomic_batch | 4 | 1 | 256 | 256 | 0 | 512 | 4.134015 | 2.845426 |
| 8 | serial | 8 | 1 | 512 | 512 | 0 | 1024 | 8.013453 | 5.895010 |
| 8 | atomic_batch | 4 | 2 | 256 | 256 | 0 | 1024 | 5.315046 | 3.713940 |
| 16 | serial | 16 | 1 | 1024 | 1024 | 0 | 2048 | 27.038973 | 19.383190 |
| 16 | atomic_batch | 4 | 4 | 256 | 256 | 0 | 2048 | 10.162524 | 7.089064 |
| 32 | serial | 32 | 1 | 2048 | 0 | 2048 | 4096 | 33.568908 | 25.519757 |
| 32 | atomic_batch | 4 | 8 | 256 | 256 | 0 | 4096 | 22.098598 | 15.413022 |

These are whole-case observations on the same x230 host, including preparation,
reference probes, host mixing, exact rational comparisons and journal readback.
The differing schedules have different admitted topology traces and evidence
work. This table is not a parallel speedup comparison. Atomic batches were
computed sequentially; every measured worker overlap count is zero. Mac integer
reference timings and all individual worker intervals remain in the archive.

## Complete deliverables

- SUMMARY.json contains exact budgets, physical errors, tracking errors, all
  per-case counts and the lossless artifact identity.
- SCALABLE_EVIDENCE.zip contains the full reference outputs, nested complete
  native outputs, every original per-worker native journal, all source files in
  the frozen source bundle, the comparison/assembly programs, and eleven durable
  tool-job commands, stdout, stderr, identities and terminal status receipts.
- MANIFEST.json inside each archive records every retained member's size and
  SHA256. All original scientific logs and in-run reference failure traces are
  retained without truncation.
- The archive retains a transient read-only copy-status connection error and its
  successful read-only retry. The copy mutation was not repeated and no
  scientific records were lost. It also records a local source-literal parser
  error before the assembly program was written or executed.

## Protocol and source boundary

The experimental source is commit 893f3d4474a55266ccace4a8692bd60db995a046.
NEXT_PROTOCOL and IMPLEMENTATION_PROTOCOL remained unchanged throughout these
runs. Published precursor commits and original source-writing commands remain
in the receipts. The structural owner had 11 substantive tests, the evidence
journal had 6 after its frozen-readback fix, and the qualifier had 4 integration
tests. Their actual logs and the earlier 5-test evidence result are retained.

The mathematical contraction constant is 3/4 for each frozen stochastic routing
matrix in the shared norm. Coverage H=N reduces the admitted edit budget with
serial scale; B=N/4 keeps logical H=4. This result does not remove the physical
work or wall-clock cost of computing B blocks.

Only the existing HIA renewal ELF was executed natively; peer mixing remained
host Q24 arithmetic. The native-return implementation used source SHA
48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf.
Any later native-return growth-bound repair was **not used in this experiment**.
Archive verification subsequently applies an explicitly bounded readback to
the retained, quiescent files; this is evidence verification, not a rerun.

Expected aggregate, malformed-input, stale-clock and partial-batch failure
probes used separate reference owners. They are labeled in every run and are
not counted as actual native exceptions. Actual native main runs had no missing
returns or pending requests.

These are independent fixed-N cases in one process. They do not establish
state-dependent routing stability, online Cell birth, distributed networking,
learned representations, semantic organization, dense foundation-model training
or useful-work rewards. Model and external orchestration costs remain unknown.
