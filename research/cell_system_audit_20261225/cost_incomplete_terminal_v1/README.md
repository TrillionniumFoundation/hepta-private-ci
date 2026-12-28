# Actual incomplete study-terminal path qualification

HeptaRuntime job `1a2ac3f9b3a-d253-248c4` executed the original `study_terminal.retain` against a real partial metadata-only study with one complete phase, one deliberately failed phase, one actual settled unit envelope, and the actual setup cost. The qualification wrapper succeeded because the original incomplete result and its costs were preserved.

The original scientific terminal returned **1** and retained **`INCOMPLETE`** / **`RETURNED_INCOMPLETE`**. The wrapper's exit zero means only **`INCOMPLETE_TERMINAL_PATH_QUALIFIED_ONLY`**. The original scientific return code was not normalized to zero, and a partial study was not relabelled complete.

## Retained evidence

- Both phase COST records remained in order as `COMPLETE`, then `FAILED`.
- The prefix agreed with the complete reference cost audit, and the original phase-file check passed.
- The actual setup interval and unit-close tail were included in the real EnvelopeBook path.
- The original terminal retained its failure text, both records, zero chain events and the same cost report.
- `gross_plus_shared_science_budget_within` remained false; `structural_report` remained null.
- Reader, native, model and selection counts were zero. No formal payload was read.
- Cold scientific restart remained unsupported, and physical write bytes remained unknown.

The 28-member source closure consists of all 26 unchanged S1-v2 members, the original `study_terminal.py`, and one new bounded qualification entry. The exact GO, result, evidence, scientific result and controller terminal are included with their original bytes and external exit/witness.

The observed internal interval was 0.073715134 seconds wall and 0.063855000 seconds complete-tree CPU, with a 36,532,224-byte cgroup peak. Startup and final result-write/exit remain outside that interval. The external original job exited zero with complete, durable output and zero automatic retries.

This covers the incomplete terminal branch. The full successful scientific terminal, `invocations.assemble`, actual scientific `study_driver`, prospective parameter adoption and RSI remain separate work. The fixture creates no fictional 56-unit study or completed learning chain.
