# Deterministic evidence recovery after storage interruption

The replay reconstructs the original scientific outputs exactly. It does not
recover the 21 lost original archive containers or their original timing reports,
and it contributes no additional independent confirmation samples. Source,
protocol, seeds, training and confirmation phases, budgets, criteria and exclusions
were unchanged. No additional seed selection or scientific tuning was performed.

## Preserved original evidence

The frozen protocol is `3467bd04764b03b64e6d7519b4f444cd2850c0ce`.
The original manifest SHA256 is
`71df0cc7fac3b2e2821bbf76455c278551b0c99a4c6533248f3961125b1c5095`.
Its immutable Git blob is `0285a41f24f84aeff60b8ef1f54bd60f8bc420c9`.
It records the hashes of every original condition member, including the files
inside archives that were subsequently lost. The original model-freeze SHA256 is
`3fe259006282c7a19410222774ed6dbea7a6ed18f4f66ebe83dcd67d8d415809`.

Before the executor restart, 39 evidence blobs had uploaded successfully. The
original 27 condition archives, freeze archive, development diagnostic, summaries
and logs survived as immutable blobs. Nine later hidden-mode archives and all
12 observed-switch archives did not. The corrected partial publication at
`a924e818da62ea8707220452db0f00a7c636c543` retains the storage notices and original
manifest. The historical report's immutable blob identity is preserved in
`evidence/local_run_01/STORAGE_INTERRUPTION.json`.

## Replay result and limits

Replay 002 used the same original kernel source pin, protocol source, 12 seeds,
four classes, phase 301 training and phase 302 confirmation. It received a new
model-freeze identity because it has new timing reports and a replay identity:
`ded5b54421f02801654bf83698f85d69b26ace619fa67bb0d5bb238333e12e03`.

The comparison verifies 48 conditions and all 720 deterministic scientific files:
624 NPZ files containing 18,912 arrays, plus 96 model/flat-control JSON files.
Every byte matches the original manifest. The additional protocol manifest also
matches. Raw actions and labels reproduce all 393,216 held-out rows; groups,
scores, flat-control equalities and qualification decisions are unchanged.
The checker verifies the original summary's bytes and hash against the original
manifest before using it, and binds the new summary's hash in its report.

| Recorded object | SHA256 |
| --- | --- |
| Original summary | `05ee3264dc5f07156cb7b9c9d9308af65b258562e9ebd9a6b78cff36d6b3c717` |
| Replay summary | `c06005ecc1deeeb8f522579b9b8ea61f1510cf109a703b2a3c8412536d75e388` |
| Full comparison | `ef2d3e333186fa0688434ee400c39eda2ecffcf5f9ff101bf323f34dd382faf1` |
| Independent root verification | `485bd4e194f4e6e167de4908073d2122500981e805b83f378d47f9106fdf2b14` |

The independent root verification separately recomputed 87,520,893 scientific
file bytes and reported zero mismatches. Replay 002's 144 timing-bearing condition
reports remain distinct from the original reports. This establishes byte recovery
of scientific outputs under the recorded environment; it does not convert replay
into external replication, new task diversity, or new statistical evidence.

## Both storage failures and measured costs

Replay 001 completed 14 training conditions, then failed while writing a checkpoint
because the shared volume filled. It produced no final freeze or confirmation.
All partial files and failure logs are retained in `FAILED_PREPARE_001.tar.gz`.
The completed conditions record 51.595843 seconds of training wall time and
50.372155 CPU seconds. Work in the unwritten failed condition has unknown cost;
the incomplete record must not be interpreted as zero additional work.

Replay 002 completed training, then its first confirmation attempt failed after
18 complete reports when the volume filled again. Its partial NPZ and empty
receipt file were quarantined, not accepted as complete evidence. The wrapper's
observed stdout receipt was recovered with explicit provenance after the receipt
write itself failed. These files are in `FAILED_CONFIRM_002.tar.gz`.
The unchanged confirmation routine subsequently resumed its completed reports.

| Replay 002 process | External wall seconds | Child CPU seconds | Outcome |
| --- | ---: | ---: | --- |
| Prepare | 238.349623 | 212.023833 | Complete; new freeze written |
| First confirmation | 17.081195 | 13.389555 | ENOSPC; partial output quarantined |
| Resumed confirmation | 65.408987 | 58.627688 | Complete; 96 total evaluations |

The resume wrapper monitored only its own process and reserved 16 MiB for receipts.
Its pause log is empty: no pauses actually occurred. Wall and CPU times are
reported separately. Original run timings remain in the retained original summary
and execution receipt; none was recreated or copied into the replay reports.

## Deduplicated publication and actual reconstruction

The local complete recovery package contains 51 archives. To avoid publishing
the same scientific arrays twice, the published reconstruction uses the 27 original
condition archives already committed at `a924e818`, 21 new replay condition
archives, and `TIMING_OVERLAY.tar.gz` containing all 144 new condition reports.
The 27 reused archives supply identical scientific files; their original reports
are explicitly replaced with the replay reports during reconstruction.

`RECONSTRUCTION.json.gz` maps every condition to its base archive, immutable
identity and expected replay member hashes. Its SHA256 is
`8d8bc8a1afaf2ca6a8f3175430d6ac011ac27263613132f61c7182ffba56be8f`.
The overlay SHA256 is
`dbfaefe1a537af4e42f8d105719674a7475767c7f6d18ca5d6fd7968aa63e3e9`.
The reconstruction checker actually wrote and reread each of the 48 condition
directories, overlaid the three new reports, and checked all 864 files against
the complete replay inventory: 89,932,956 bytes, zero differences. Temporary
verification directories were then removed. The complete unique replay archives
were retained; only their verified duplicate raw condition directories were removed.

From a checkout containing the evidence and the pinned original Git objects:

```sh
python qualification/cell-complementarity/mask_followup/recovery/reconstruct_evidence.py \
  --repo . \
  --manifest qualification/cell-complementarity/mask_followup/evidence/replay_002/RECONSTRUCTION.json.gz \
  --output /absolute/new/reconstruction-directory
```

Add `--verify-only` to materialize and verify one condition at a time, then remove
that temporary condition directory. The output directory must not already exist.
The checker disables lazy Git fetches; missing original Git objects must be fetched
explicitly from the pinned commit. The caller checks the manifest hash against
the external inventory; the checker verifies every base archive and materialized file.

`REPLAY_CONTROL_METADATA.tar.gz` preserves the replay freeze, full comparison,
original metadata, execution wrappers, logs and receipts. `RECOVERY_PROVENANCE.tar.gz`
preserves the complete package inventory, reconstruction check, root verification,
deduplication builder and raw-removal receipt. The two failure archives preserve
their own partial data. These are integrity and provenance artifacts, not additional
training lineages or evidence of RSI.
