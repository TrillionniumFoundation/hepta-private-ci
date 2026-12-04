# Original priority failures and bounded offline diagnosis

The original Chain head is `0952922ecb156c402fcbe12b502f814e95596b95`.
The [retained run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47285912190)
failed both long-history completion and the four-second pressure confirmation target.

[The diagnosis](READONLY_DIAGNOSIS.zh-CN.md) distinguishes successful prefix
imports from the uncompleted 4,105-page requirement and later recovery checks.
[The hotpath supplement](HOTPATH_SUPPLEMENT.zh-CN.md) proves the limited
same-thread CPU comparison, identifies the first unentered arithmetic stage,
and retains the unsuccessful operating-system capability probe. Neither document
reports a new native acceptance pass or training speedup.

The sealed packages retain the exact original logs, selected artifact members,
19 source blobs, numerical projections, probe inputs/results and failed SQLite
reader attempts. The root reviewer checked all 25 + 37 manifest entries against
the separate retained local files, then reproduced the diagnostic JSON byte for
byte and verified the hotpath package in 0.641 wall seconds. See
[ROOT_VERIFICATION.json](ROOT_VERIFICATION.json), including the initial local-path
lookup mistake before the correct retained job-log locations were used.

For the complete diagnostic replay, extract `PRIORITY_READONLY_EVIDENCE.zip`
into its own directory and run its `project_diagnostics.py`; the convenient
script copy here alone does not contain all required original JSON members.
For the hotpath verification no extraction or native execution is needed:

```bash
python3 verify_hotpath_supplement.py --supplement PRIORITY_HOTPATH_SUPPLEMENT.zip --base PRIORITY_READONLY_EVIDENCE.zip
```

The optional SQL/probe commands in `HOTPATH_REPRODUCIBILITY.md` are explicitly
separate from this completed offline verification. They have not been repeated
by the root reviewer, and the 53-minute original native matrix has not been rerun.
