# HAR data-independent qualification: collected Colab result

The published qualification wrapper ran once on an official Colab Tesla T4. The original cloud request was collected, its owned runtime was released, and every downloaded artifact and log matched the provider manifest. No HAR data was downloaded and no label training occurred in this job.

## Identity and lifecycle

- Request: `hcsn-har-qualification-t4-20261218-v2`.
- Published wrapper commit: `7416cfb8078b1cac78b53f4aa8a196ca1a082138`; frozen science input commit: `f4dc8da7c75f6f8a6599ccf5e33953041f5b6863`.
- Wrapper: 21,898 bytes, SHA256 `02997ac87c0f14274eaff23fd38d9c758cb2c5a9905e4e7826a24f8908096b20`.
- Embedded payload SHA256: `3e459a194bc09e2c55e0830b72fdf493595d3a0174ada2e53d6e032e252bb519`.
- Science submissions: 1. Runtime allocations: 1. Release submissions: 1. No scientific retry or replay.
- Release confirmed at `2026-12-19T02:43:39.604889+00:00` (December 18, 21:43:39 Eastern time).
- Torch `2.14.1+cu130`, CUDA `13.0`, Tesla T4, device capability `[7,5]`. These identities must match later seed runs.

The original execute controller job is `1a28c2bbb7f-774e-7072`; collection is `1a28c2e982f-774e-70a2`. Several read-only host transfers encountered SSH connection closures. Reads were retried against the original immutable outputs; neither execution nor collection was replayed. The tar used version-pinned binary chunks and independent chunk hashes; a bounded complete UTF-8 batch retrieved the small receipt and stdout files.

## Retained numerical results

The frozen 203-point population panel reports all three value/Jacobian/domain cases passed. Its raw arrays are retained for independent review.

| Population case | Maximum absolute value error | Maximum absolute Jacobian error |
| --- | ---: | ---: |
| FP64 CPU | 4.440892098500626e-16 | 1.0658141036401503e-14 |
| FP32 CPU | 6.156868401774318e-7 | 1.0193943431602293e-5 |
| FP32 CUDA | 6.156868401774318e-7 | 1.0267581345146937e-5 |

Both classifier cases (FP32 CPU and CUDA) report finite outputs and all parameter gradients for HCSN, GELU, LIF, and Transformer. Shared flat-model initialization is confirmed. HCSN/GELU/LIF each have 102,174 parameters; the Transformer has 107,142. These are synthetic numerical and software qualification checks, not task-accuracy measurements or evidence that the architectures are equally expressive.

This HAR model uses the frozen restricted analytic population feature construction. It does not establish a task benchmark for the separate coupled moving-boundary density-state network. No qualification threshold or scientific source was changed after this result.

## Cost scopes

The qualification entry reports 7.668738645 seconds. The full wrapper reports 10.866552956 seconds, including 3.179428937 seconds for module import, 0.000952959 seconds for restoring and hashing sources, and 0.005288991 seconds for archive packaging. The scientific-entry wrapper span is 7.677800524 seconds.

The official lifecycle spans 229.864334 seconds from plan creation to release, or 208.381810 seconds from allocation intent to release; these elapsed spans include controller gaps and collection overhead. They are preserved separately and are not presented as neural compute time. The provider cap was 600 seconds. Qualification's 480-second value is a preparation guard; its scientific entry has no internal hard 480-second preemption. Later seed runners charge preparation against their common 480-second budget at the frozen checkpoints.

## Artifact integrity

The wrapper archive retains its scientific v1 name, `har_qualification_v1.tar.gz`, despite the v2 wrapper revision.

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| `har_qualification_v1.tar.gz` | 87,149 | `21baad840b95174e50c4c0b6ab53cae69af4e513e7ad574c236a9da30b937101` |
| `har_wrapper_receipt.json` | 2,986 | `3824093d320b4aaf74049e265bf58e7989837658be6e8e306224571f476c8f56` |
| `results/qualification_arrays.npz` | 110,916 | `34ddda12af0c9e92a3c40f82c1d99c870c82ceaa7dd607d4a9ba2257b94fa697` |
| `results/summary.json` | 4,302 | `e87a4fa17f66fc1183bb1ddab5d5c2782de8377eceafab2b50d63fdc8aa99526` |

`har_artifacts.py` verified the archive identity against the frozen preparation record, all five restored source identities, exact member set, each member's byte count and SHA256, and safe regular-file paths before writing a new extraction directory. The optional outer source-file observation was available and matched the frozen wrapper SHA256; restored source identities also remained unchanged after execution. This integrity check is separate from numerical recomputation.

Raw artifacts are in `har_qualification_v2_artifacts/`; extracted scientific outputs are in `har_qualification_v2_outputs/`. Supporting evidence is in `har_qualification_freeze_v2.json`, `har_qualification_controller_evidence_v2.json`, `har_qualification_collected_record_v2.json`, `har_qualification_verified_collection_v2.json`, and `har_qualification_archive_integrity_v2.json`. Account aliases, account identity hashes, runtime endpoints, and session/kernel identifiers are excluded from the committed lifecycle projections.
