# Agentd context lease — fixed-source whole-crate engineering gate

## Fixed source and purpose

- Product commit: 3605d2eb725526f64bc37e239706df2ba449bcfa; root tree: e0aa9073aac4ec02148263eb6816891c100863c5.
- Actual application parent and format base: 529bfacebcf1f6e5f4027675cf5a700294184c20.
- New gate directory: experiments/multimodal_output_portfolio/control/continuation_20261217/agentd_context_lease_actions_v1.
- This gate validates the applied defensive return-time lease repair. It does not execute an old-version demonstration, replay a scientific experiment, or change an owner/permission mechanism.
- Production source and tests are the two previously reviewed Rust blobs 1b5ca292b7725d4f08edda8ac59fdd3f3ac078ed and a4be9ba63351396590a31532ad67edad029da762.
- Final patch scope contract dfb6a4b6453f078391e600046f2db2cdeeefc545 and peer a5ec55911227e04aa304cf5cd291138e77bf12c0 apply: both checks consult the CURRENT registry entry under the same binding key. Concurrent same-key registration can replace it; no original-expiry atomicity or rollback is claimed.

## Existing normal engineering entry

- Reuse four-crate v2 helper beba26dc41672bd220a040e0f8a0dc13fd28248d, workflow 307761ae7ff4776b429587f37868295ef0cba7ea and RUN 3dcaa4cc2b1abe2164907006bbed801602178455. Existing owner-three-crate workflow 7b004811015e30c88765152ac2ea18c3d3504268 was also read as the original entry reference.
- Exact adaptation: 22 helper replacements, 9 workflow replacements, 25 RUN field changes. All reconstruct in both directions to the complete original bytes.
- All 15 non-main helper definitions remain byte-identical, including command lifecycle, cleanup, source snapshots, complete JUnit retention and required-leaf matching.
- New workflow is a normal push event scoped to this new RUN path on the existing research branch; cancel-in-progress=false, run_attempt=1, no workflow_dispatch, rerun, ref write or PR behavior is added here.
- ROOT remains the sole event publisher and launcher. All new sources are static preparation; no AST, compilation, test, H process or candidate run was performed.

## Actual source coverage and formatting

- Normal compare reports ahead=1, behind=0 and exactly 75 changed paths: two live Agentd Rust files and 73 evidence/data paths. No changed Cargo/configuration input or archived Rust exists in this diff.
- Entire Agentd tree: 192 files, 2,834,462 B. Same 18 infrastructure/CLI inputs: 591,229 B. All 210 current blobs were freshly fetched in full and checked against their actual Git tree identities; total 3,425,691 B.
- Eight complete normal Git tree objects were independently rehashed. This is exact byte and path coverage, not an assertion that every Agentd file was semantically audited.
- Entire codex-rs workspace, .cargo, docs and scripts remain in the sparse checkout. Full source Git metadata is captured. The 210 explicit source pins do not enumerate every transitive workspace dependency.
- Real scripts/format.py changed_paths(base) selects the two committed Rust edits plus local changes. Its Rust commands use the owning crate and skip_children=true. No root/other configuration changed; no invented formatter interface is used.
- Source admission rejects unlisted formatter owners. Postprocessing allows only tracked Agentd src/tests .rs; Cargo, lockfiles, untracked and other crates reject.

## Fixed normal sequence and tests

1. Build the actual same-source CLI once: cargo build --locked -p codex-cli --bin codex.
2. Record the full executable identity and --version, bind both CARGO_BIN_EXE_codex and HEPTA_COGNITIVE_TEST_CODEX_EXE, and require the same executable identity at final capture.
3. Run just test --locked -p codex-hepta-agentd --success-output immediate, with complete source byte identity checked before and after.
4. Run just fix -p codex-hepta-agentd.
5. Run just fmt --base 529bfacebcf1f6e5f4027675cf5a700294184c20; capture all resulting patches and postimages.
- Actual Agentd tests/support/native_capture_driver_host.rs prefers HEPTA_COGNITIVE_TEST_CODEX_EXE and requires a real absolute executable. The inherited same-source CLI build is therefore retained.
- Keep all 28 former Agentd required leaves, including the durable-history integration binary, and add only the two new return-boundary leaves. Total 30 required; whole-crate testcase count is null until actual JUnit exists.
- New leaves: final_use_rejects_lease_expired_during_awaited_core_read and final_use_preserves_success_while_original_lease_is_current.
- Required matching still demands one actual passing, unskipped JUnit testcase per exact binary and unique leaf suffix. Whole-crate execution is not replaced by a leaf filter. Original XML is preserved on failure.
- Repository nextest policy is unchanged. Configuration skips outside XML and retries must be reported from actual outputs; no inferred whole count or all-attempt success claim.
- Fix/fmt postimages may differ from tested bytes. postprocessed_content_tested remains false; a successful stage alone does not retrospectively test its edits.

## Resources and complete evidence

- Preserve job 90 min, gate step 79 min, command window 4,500 s; CLI build 1,800 s, test 1,800 s, fix 600 s, fmt 120 s, short command 30 s, cleanup 2 s, final capture 90 s.
- Preserve CARGO_BUILD_JOBS=NEXTEST_TEST_THREADS=RUST_TEST_THREADS=1, installed tools and action pins. Source fetch depth 128 and engineering depth 64 remain unchanged.
- Preserve private /tmp/ht-* allocator, own uid and 0700 mode, path at most 24 bytes; no fixed shared temporary directory.
- Preserve snapshot cap 384 paths, 8 MiB each source/JUnit acceptance bound and 64 MiB per full source snapshot. No new allowance increase.
- Initial source plus six unchanged snapshots already total 23,979,837 B, before logs, setup, workflow metadata and JUnit. Actual archive size, members and expanded bytes must be observed; the old 16 MiB receiver is unsuitable.
- There is no new aggregate artifact cap, hard physical-memory reservation or aggregate CPU claim. Observed 8 GiB free disk is not a reservation.
- All prior source, failed runs and original engineering bundles remain immutable. Their test results do not cover this new source.
