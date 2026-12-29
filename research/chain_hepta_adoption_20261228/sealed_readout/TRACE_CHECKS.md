# Positive path coverage for two local readout versions

## Scope and reproduction

[已验证] This extends the single five-process example in JOURNAL.md. Build as in README.md. The recorded run used Rust 1.96.0, Linux, a tmpfs work area and the same two recorded event fixtures. The execution identity now commits the three Rust sources, including adoption/traces.rs. A prior run's floor belongs to its own execution identity. Use fresh output directories.

```sh
out=$(mktemp -d /dev/shm/readout-history.XXXXXXXX)
python3 -ISB compare_traces.py target/debug/cell-readout-trial "$HEPTA/$fixtures" "$out/run" > "$out/model.json"
python3 -ISB compare_traces.py "$out/run" "$HEPTA/$fixtures" | cmp - "$out/model.json"
python3 -ISB counts.py "$out/run"
python3 -ISB journal.py target/debug/cell-readout-trial "$HEPTA/$fixtures" "$out/journal"
python3 -ISB check.py target/debug/cell-readout-trial "$HEPTA/$fixtures" "$out/check"
```

The first run prepares both versions and one shared environment locally. Each trace creates its own native journal. At each step it closes the owner, opens it against the newly observed floor, submits every prior identical request, checks exact receipts and rereads the floor. It then runs the selected eight-row readout inside a guard if a selection exists. The checker derives the decision and snapshot bytes from the initial policy, fixture IDs and input sequence. It checks the emitted digest of each selected output against an independent computation over the input fixtures. Receipt equality and the guard are checked inside the native runner. This sweep uses one process and cached material. The two original examples separately exercise process boundaries and loopback transfer.

## Counting the paths

[已验证] For the fixed origin and its one child, let U mean unselected, A mean only the origin has been selected, B mean currently on the child and C mean back on the origin after selecting both. The only first adoption can be the origin. All later adoptions follow the parent relation. A rollback uses an earlier selection distinct from the current one. History grows monotonically. By induction on the history length these four states are exhaustive for the selection and history projection. Request bytes, policy, revision, costs and history digests are outside this projection.

| From | Stay | Other transitions |
|---|---|---|
| U | defer either | adopt origin to A |
| A | retain origin or defer child | adopt child to B |
| B | retain child or defer origin | roll back to origin to C |
| C | retain origin or defer child | adopt child or roll back to child to B |

Counting distinct labelled decisions, the state counts after one more step are
`(2U, U + 2A, A + 2B + 2C, B + 2C)`. This follows by summing incoming labelled edges from each state, starting from (1,0,0,0). In particular the two ways from C to B both count. At depth five the counts are (32,80,100,42). A second checker classifies all 32,768 length-five words independently of the recursive generator. It checks the input list, output order and projected selection for every prefix.

## Observed coverage

[已验证] All 254 paths finished. Their distinct labelled prefix counts at lengths one through five are 3, 9, 27, 82 and 254. Counting repeated occurrences across full paths gives 1,270 fresh decisions, including 375 adoptions, 622 deferrals, 198 retentions and 75 rollbacks. The 254 × (1 + 2 + 3 + 4 + 5) prior-request submissions matched 3,810 receipts. There were 424 unselected states, 574 origin uses and 272 child uses, giving 6,768 row checks. The original five-process example and four readout cases also passed on this build.

The saved path list has SHA-256 `15ca71afeca166fa6dac1458918fecda51ba5deb500f55ef7608ada5f2cd0bdc`. The observed JSONL has SHA-256 `b5158da22a1405b148af7a47077548ad742ea019a9c56399f21240bc0f12e0ab`. The byte-for-byte replay report has SHA-256 `d23bbe20c3bd2d2fa0fff64919ba924fd29a90f73041fe681c615827b6e8b5eb`. These pins describe this build only.

[未解决 / 纯概念] This is bounded implementation evidence under a fixed local policy. The unbounded counting argument concerns the abstract projection only. The observations have no external evaluation, payment or consensus references. Distributed ordering, crash consistency, independent custody and live deployment require separate evidence.
