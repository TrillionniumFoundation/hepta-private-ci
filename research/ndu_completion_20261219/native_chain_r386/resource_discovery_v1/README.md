# Rust build-chain resource discovery

The original ROG restore failed before creating its destination or reading the
V8 archive. Its complete failure package is Git blob
`e0171b085dd772ba9d259b0fdbd1ecf8cc2e5f9e`, 229359 bytes,
SHA256 `17be175611af04fd9af02f320ad526701d47c386ae44e597b39a1c0d7d138348`.
The frozen 16 GiB free-space requirement remains unchanged. No old restore,
fetch, qualification, U8, or archive-push request was replayed.

## Findings

ROG had 9263063040 available bytes at the failed restore; later observations
were about 9.16 GB. The four explicitly scoped directories total only
272556032 allocated bytes, mostly source or retained evidence. Nothing was
deleted. The process-reference observation hit its PermissionError cap and is
incomplete; an empty reference list is not proof that files are unused.

Configured hosts ai395, desktop, pocket4, and x230 passed authenticated health
checks. Only ai395 received the additional capacity/toolchain observations.
It showed x86_64 Linux, 32 CPUs in the affinity set, 127340478464 available
memory bytes, 110574264320 available home-filesystem bytes, and an executable
writable mount. The later SSH challenge observed 109061148672 free bytes.
These are samples, not reservations or proof that the host is idle.

The fresh path `/home/qq/ndu-patch-cancellation-6b737-282018-r386-migration-v1`
was absent. A migration must create and bind its own root and target
identities and recheck free space. ROG inode contracts cannot become ai395
identities merely by changing their paths.

The installed compiler reports Rust 1.96.0,
commit `ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`, LLVM 22.1.2.
Cargo reports 1.96.0 and cargo-nextest reports 0.9.151. Clang 20.1.8 is at
`/usr/lib/llvm-20/bin/clang`; the Rust toolchain includes rust-lld, rustfmt,
and clippy-driver. Tested ordinary paths do not contain just. ROG's existing
`/home/qian-qi/.cargo/bin/just` is a regular 6215008-byte file, SHA256
`5d485f1a76988050b71bcf9a3b285e41ad4fcecf7a0fb630892eb8135d1e1e04`.
It can be specified as a private tools copy without a package download;
that copy has not occurred.

The first compiler-version diagnostic could not map the 199533744-byte LLVM
library under its 256 MiB address-space limit and returned exit 127. Its full
result remains. A second diagnostic explicitly used 2 GiB address space,
512 MiB H memory, and short version-query deadlines; Rust and Clang queries
passed. This changed no build or scientific-run resource contract.

## Existing transport

ROG's existing SSH configuration includes ai395. One read-only challenge
passed with BatchMode, strict existing host-key checking, no host-key update,
and no control-master reuse. The returned hostname, uid 1000, `/home/qq`,
home inode 46006274, and device 66306 match the independent ai395 observation.
No credentials or SSH configuration changed. This establishes a route, not a
completed transfer.

## Cloud resources

The installed compute entry, bootstrap, current adoption/profile sources,
and runtime manifest were read. Relevant current base `accounts`, `probe`,
and `evaluate` definitions were read as source slices, not represented as a
full base-module read.

One ordinary CPU evaluate queried six configured accounts without creating a
plan, submitting work, or rotating accounts. Colab qiqian, sunfo, and tomas
returned authenticated/ready, zero active runtimes, and consistent paired
capacity observations. Allocation is not guaranteed, and original U8
uncertainty remains. Kaggle's same three accounts returned refresh HTTP 401,
UNAUTHENTICATED, with `remote_effect_unknown=true`. No retries or credential
changes followed.

The explicit private CPU600 profile allows 600 seconds and 4 MiB per work
file; owned-encoder allows 1560 seconds and 4 MiB per work file. Neither
covers the frozen 7200/14400-second Rust deadlines or the 191006744-byte V8
static library. Generic evaluate timeout is not private-profile admission.
Therefore ai395 is the concrete full-build migration candidate.

## Evidence and next stage

`DISCOVERY_VERIFICATION.json` passes 285 checks joining nine original H jobs,
exact requests, terminal states, full dual streams, saved originals, release
file pins, provider results, and host identities. The first local verifier
hit an envelope-shape KeyError; its source and complete observed failure
transcript remain with the narrow V2 difference and passing result.

The next stage is a new migration of base
`6b7376de271895a1e7273f4d6a1ad7b6f987e932`, tree
`c8d09f0b1b94318eda1cfbcf4e65e390246d9183`, four frozen overlays, the complete
matched V8 archive, and just. It needs complete source/member/hash joins,
bounded transport, new root/target identities, and retained failure prefixes.
No migration preparation, transfer, native build, or scientific run was
executed by this package. Later models-manager revisions are a separate,
still-unrun successor task and are not covered by this frozen base.

Provider/H timestamps remain exact original metadata and are not used as
the user-facing current date.
