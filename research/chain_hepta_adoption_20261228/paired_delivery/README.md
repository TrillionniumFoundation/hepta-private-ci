# Delivering trained bodies and fold-specific heads into local adoption

[已验证] A local two-version integration experiment using the Chain data availability crate at `660e56ddb933c9a30740599d86ea932d07dc6f5e` and the Hepta task model from the adjacent transfer studies. The two catalogs contain actual model parameters and validation-selected heads. The HCSN body has width 64 and two layers. Each archive version covers three seeds. Each seed has four DSADS and five MHEALTH heads with fold-specific centering, scaling and temperature. All tasks and observations are internal research fixtures.

## Reproduce

Use an offline Rust 1.96 toolchain with dependencies cached, Linux with non-executable sealed memfd support, bubblewrap with private loopback, and the exact Python environment and frozen study roots from ../transfer. The application does not download participant records or model checkpoints. Set absolute exported paths for HEPTA, CHAIN, PYTHON, HAR_RUN, DSADS, MHEALTH and PAIR_OUT. Use a fresh private directory for PAIR_OUT on a filesystem that can service this workload. The recorded run used tmpfs. Keep byte-exact source files, including the adjacent sealed_readout lockfile.

```sh
set -eu
umask 077
pkg=research/chain_hepta_adoption_20261228
work=$(mktemp -d)
ln -s "$HEPTA" "$work/hepta"
ln -s "$CHAIN" "$work/chain"
cp -R "$HEPTA/$pkg/paired_delivery" "$work/experiment"
cd "$work/experiment"
cp "$HEPTA/$pkg/sealed_readout/Cargo.lock" .
cargo fmt -- --check
cargo clippy --frozen -j 2 --no-deps --config 'profile.dev.debug=0' --all-targets -- -Dwarnings
cargo build --frozen -j 2 --config 'profile.dev.debug=0'
sh replay.sh
```

[已验证] replay.sh passed a fresh run of the reuse candidate. An initial invocation under /dev/shm did not expose the staged input directory after the private device mount. The command now binds those exact inputs read-only and binds only the disposable output directory for writes. The original study also interposed a prior three-peer BEP 52 reassembly of seed 0 for both versions, copied the other members from stage.py and compared every member with its original before building the catalogs. For this reason the simplified command repeats the later transfer without redoing that separate prior step. It checks the same archive bytes. A new run's timing-bearing metadata will have its own identities. Keep a separate record of the plan and catalog pins.

## Observation

[已验证] Each candidate packages one five-file model closure and refers to the same two-file build-metadata closure. The base and adapter roles may change. Model, environment and software identities are separate. The first receiver fetches the two versions over a private local Chain peer, checks seven manifests per version and admits one model and its environment at a time. Its sealed reader compares every file's length and digest with the catalog. It sends five length-prefixed byte strings through a pipe to a trusted child. No model, optimizer or executable is loaded from a remote service. The study uses the existing local evaluator code, window inputs and saved reference outputs. Only NumPy arrays with pickling disabled are loaded from these checkpoint containers.

The first accounting assertion incorrectly treated logical bytes and distinct resident bytes as equal. For the initial version, the first three 16,384-byte chunks of each seed are identical across seeds. The corrected check counts byte equality over chunks and separately counts all logical lengths. The difference is 3 × 2 × 16,384 = 98,304 B. Logical totals with metadata are 946,697 and 1,173,698 B. Distinct resident bytes are 848,393 and 1,173,698 B. Cold prefetch reports 1,992,920 payload bytes in 129 chunks, 2,001,929 response bytes and 141 connections across all three closures. The response counter excludes requests. The 5,308 and 5,880 B version descriptors were supplied locally. Reopening uses only the cache. Counts cover application-level observations and exclude the earlier BEP 52 step.

[已验证] With the original batch size and CPU environment, all 54 feature and score pairs agree byte-for-byte with the transfer run. This accounts for 70,806 prediction rows, including repeats across stages and seeds. The predeclared per-task direction requirement is met for DSADS (+12.584 pp) and fails for MHEALTH (−7.074 pp). The local post-hoc replay uses both outcomes. It creates two observation records with references to the evaluation inputs and recomputation, then explicitly adopts the origin, defers the successor and retains the origin. It uses the original seed-0 body under a selection guard on the first test fold of both tasks, 2,833 rows in all. A second process opens the saved floor, replays all three receipts and repeats that read. The independent audit reconstructs evidence references, decision bytes, historical snapshots, task identities and paired scores. The recorded summary is in summary.json.

[未解决 / 纯概念] The replay requires this specific negative outcome. A different result cannot authorize an upgrade. The reproduction is a local rerun using the same implementation. Training data, scoring references, decision floor and receiver are under one operator. No independent attestations, chain observations, settlements, live deployment, crash guarantees or performance promises follow from these records.

## Sharing one fixed input within a fold

[已验证] The reader now identifies duplicate bodies by ordered state names, shapes, dtypes and all tensor bytes, after constructing one specific two-layer HCSN type in frozen evaluation mode. It shares features only for the same immutable input inside a fold of a single invocation. All readouts and score comparisons are independent. A group is evicted at its last use. The execution identity changes when the script changes. Do not reuse an old journal in this exercise.

The first version uses nine forward calls and reuses eighteen full batches of fold-level features across the 27 seed/fold operations. The successor requires all 27 forward calls. Maximum retained feature storage for reuse is 1,751,040 B on DSADS, 424,704 B on MHEALTH, and zero for the successor. This count concerns arrays held between calls. It excludes live tensors, identity comparisons, model state and Python memory. The complete paired summary was byte-identical to the earlier reference. Both trial records were also equal after removing the added per-fold call statistics. The names of the three heads and results remain separate.

[未解决 / 纯概念] This is specific to deterministic functions under a single fixed owner. It does not apply to cross-user caches, random bodies, mutable recurrent state between requests, different training modes, arbitrary framework modules or a change of implementation or numerical environment. PLAN_ZH.md records the comparison protocol. The number of avoided calls alone gives no speed guarantee.

## Static route and isolated grouping cost

[已验证] The receiver now restricts its equality search to the initial catalog. All three selected members run independently even if a future file happened to match another. Both versions still use their own immutable state and individual heads. The rerun covered cold delivery, all 54 head results, adoption, task reads and receipt reopen. The summary and both sets of measured readout records agree with the prior version. The Cargo checks used this exact receiver embedded at build time.

The earlier four pairs in TIMING.md included a grouping search on the selected catalog. To reproduce those timings, use the script and receiver together from d1a4af1bee37d9e812bd5029f91025954551d6c3. To time only grouping, use the current receiver. Place the staged files in a sibling directory named portable/payload. From the Hepta root run the following in the same Python environment, with the path to this directory in SOURCE.

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2 "$PYTHON" -B -s - "$SOURCE" < "$SOURCE/group_profile.py"
```

[已验证] Each version used twelve alternating pairs of 128 calls per arm on restored frozen models. On the selected catalog the median block-average wall cost of searching was 0.9301 ms per call, and direct indexing cost 0.00052 ms. There is one grouping call per review. The observed cost difference is much smaller than the earlier selected-only wall variation. The selected-only timing variation remains unexplained. No whole-run speed gain is credited to this change.
