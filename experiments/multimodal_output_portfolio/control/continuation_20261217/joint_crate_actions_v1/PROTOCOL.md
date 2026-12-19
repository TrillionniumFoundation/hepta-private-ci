# Fixed joint-crate Actions engineering gate

This is a new, independent engineering check. It does not replay either Mac job or any scientific experiment. Preparation and static review do not establish compilation, test, or formatting success.

## Exact source and normal entry points

The engineering checkout is the real push event SHA. The separate source checkout is fixed at `e8732f21ade84a250128a8cf9a8cb3cf168d1da7`, tree `baf1251583cd220da0e597e4580f5a049231a74e`. Its real format base is `b451a9adf7e1eebbb81626a421815dee7c0ad61d`, exactly three ancestor edges earlier. Both Actions checkouts use depth 64; a missing ancestor fails without automatic deepening.

The source checkout contains complete `codex-rs`, `scripts`, root `.cargo`, and cone-included root files. This retains the genuine workspace, all workspace manifests, local `third_party` patches and normal dependency declarations. It never synthesizes a smaller workspace. Cargo network dependency retrieval remains ordinary locked Cargo behavior and may fail.

`RUN_ACTIONS.json` preserves the original 24 source pins and exact five changed Rust paths from ROOT's final e873 binding. Every pin verifies bytes, Git object identity, and any supplied SHA256; the original Cargo.lock pin has exact bytes and Git identity, and the actual SHA256 is additionally recorded. The helper and workflow have separate event-source pins. The manifest's own actual bytes and event-tree identity are recorded without a circular self-hash.

Real HEAD/tree/ancestry, complete NUL-delimited tree and diff records, the exact five Rust changes, and conservative formatter ownership are checked before execution. Additional formatter-owned changes fail. The event commit is recorded separately from the frozen source commit, so later research commits are not claimed as tested.

With the working directory `source/codex-rs`, the only requested engineering commands are:

```text
just test --locked -p codex-hepta-bellman-operator
just fmt --base b451a9adf7e1eebbb81626a421815dee7c0ad61d
```

The format command is admitted only after tests exit zero and source status remains clean. The repository's original just-shell, run-nextest, local nextest profile and formatter are used unchanged. There is no direct `cargo test`, workspace-wide test, all-features expansion, new test filter, fixture stub, scientific module call or post-format retest. Repository nextest retry policy remains intact; this helper does not replay the top-level commands.

## Tools, resources and lifecycle

Ubuntu 24.04 / x86_64, CPython 3.12.16, just 1.51.0, cargo-nextest 0.9.143 and Rust 1.96.0 are explicit admission identities. Fixed checkout/setup-python/install/upload action SHAs match previously used workflows; this does not inherit a successful Rust build from those workflows. The ordinary rustup step explicitly installs Rust 1.96.0 plus rustfmt on the fresh Actions runner. Nextest 0.9.143 supports the frozen local profile inherits key, introduced in 0.9.115 according to the official changelog (https://nexte.st/changelog/#09115---2025-12-14); the old 0.9.103 proposal was not executed and is superseded. The repository nextest configuration is unchanged.

One original push attempt is admitted. The workflow job limit is 30 minutes, helper step limit 24 minutes, and helper command admission/wait deadline 1,380 seconds from helper entry. Each test command is at most 1,200 seconds, format 120 seconds, ordinary observation 30 seconds and owned-group cleanup 2 seconds, additionally limited by the shared command deadline. Python hashing and final publication are not claimed to have a separate strict 1,380-second wall bound. The outer workflow may terminate earlier because setup time also belongs to its 30-minute limit.

`CARGO_BUILD_JOBS=1`, `NEXTEST_TEST_THREADS=1` and `RUST_TEST_THREADS=1` constrain normal build/test concurrency. They are not single-CPU affinity or aggregate CPU limits. No cgroup, RSS, address-space, or file-size limit is claimed. The 8 GiB free-space check is one observation, not a reservation or quota. A fresh target, Cargo home and temporary directory are isolated under this run's evidence work directory; no existing checkout or target is modified.

Git's command-scope `core.preloadIndex=false` and `index.threads=1` are inherited by just and formatter Git. They do not alter repository configuration or suppress status/diff. Only process groups created by this helper are observed/cleaned. Permission errors or unconfirmed group disappearance are preserved and prevent subsequent helper commands; there is no permission escalation or signaling of either Mac PID.

## Original evidence and acceptance

Every admitted command retains argv, cwd, PID/PGID, raw stdout/stderr, observed exit, timeout/cleanup facts, timing and hashes. Final diff and status are collected only if the prior owned group is confirmed absent. Pinned source originals, complete source-tree identities, original JUnit when present, parent and reaped-child CPU, and separate Linux peak RSS observations accompany the receipt. Peak RSS values are not added.

Acceptance requires actual test exit zero, actual format exit zero, clean final source, successful diff exit check, and no helper/cleanup/final-observation error. Artifact retention also contains original workflow step outcomes and event identity. Setup action output remains in the original GitHub Actions logs; rustup stdout/stderr are additionally captured as raw files. The helper manifest covers helper evidence, not its own hash, outer platform metadata or the excluded build/cache directory.

Ordinary failures reach `if: always()` retention. Host loss, hard job cancellation, storage failure or artifact-service failure can prevent complete publication; incomplete evidence is not a successful gate. ROOT must fetch and validate the actual run and artifact originals before asserting engineering completion.

## Publication

Publish `run_joint_crate_ci.py`, `RUN_ACTIONS.json` and this protocol under `experiments/multimodal_output_portfolio/control/continuation_20261217/joint_crate_actions_v1/`; publish the YAML as `.github/workflows/ndu-joint-crate-engineering.yml`. ROOT alone writes the final Git commit/ref. A single push changing the RUN path triggers the new independent gate. No rerun, schedule, new Mac build, source change or science execution is part of this preparation.
