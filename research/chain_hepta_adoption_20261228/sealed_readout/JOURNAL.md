# A local journal around the sealed readout

Build using the adjacent README. This additional experiment uses a fresh output directory on a Linux host. The example embeds the exact Cargo.toml and Cargo.lock bytes, so preserve LF endings and the lockfile. The bundled runtime description consists only of these two pieces of build metadata. The execution identity pins the two Rust sources in this experiment. Dynamic libraries, hardware state and production authority are outside the fixture.

```sh
out=$(mktemp -d /dev/shm/cell-adoption.XXXXXXXX)
python3 -ISB journal.py target/debug/cell-readout-trial "$HEPTA/$fixtures" "$out/run"
python3 -ISB journal.py "$out/run" "$HEPTA/$fixtures"
```

A single local catalog process prepares the fixed old and successor versions. Each candidate has the same five logical file names. Only the adapter contents vary. Every read checks both the original pinned source name and its deterministic logical name. The direct parent for the new version is the complete old model root. The runtime closure and the other three model files remain fixed.

Each of five fresh receiver processes opens the two TCV1 records with predeclared commitments, verifies all seven files in each version, then applies one explicit local decision. The first process fetches the metadata and both readout closures from an isolated loopback provider. Following processes use the receiver cache. Each reopens the journal using a previously saved floor. It repeats all prior requests by the exact original key and bytes and checks the returned receipt against the saved snapshots. A new read guard checks the selected version and execution boundary, covers both sets of sealed descriptors and the eight-row native owner call, then releases. No network transfer occurs inside this guard.

| Step | Local decision | Selected | Replays | Output rows |
| --- | --- | --- | ---: | ---: |
| 1 | Adopt old | old | 1 | 8 |
| 2 | Defer successor | old | 2 | 8 |
| 3 | Adopt successor | new | 3 | 8 |
| 4 | Retain successor | new | 4 | 8 |
| 5 | Roll back to old | old | 5 | 8 |

The independent Python check reconstructs the exact TAD1 decision and TAS1 snapshot at every revision. It checks a set containing one observation per candidate. The observation has no evaluation, reproduction, consensus or payment references. The local exercise records a test review only. Its numerical readout does not establish model improvement. The recovery floor is a fixture file and has no independent custodian.

## Finite model

Let the state consist of a current selection, a set of previously selected versions and the sequence of decisions. Initially the selection is empty and the history is empty. Adopt requires the target's declared parent to equal the selection. Retain and Defer preserve the selection. Rollback requires a different target in the retained history. Every fresh decision increments the revision and adds any selected version to history. Returning a saved receipt for identical input leaves the entire state unchanged.

Induction on the sequence length gives three properties. Every nonempty selection is in history, every new selection without an earlier occurrence is either the origin or a child of its predecessor, and a previously selected version cannot be introduced by a rollback until after its first selection. A deferred candidate alone cannot alter selection. There are 3, 9, 27, 82 and 254 possible legal prefixes of lengths one through five for this fixed pair, as counted by the independent model. The example above runs one trace with 15 exact replays and 40 row checks. The model is local. It makes no claims about distributed agreement, crash recovery outside this journal, resource grants, final use, economics or a live deployment.
