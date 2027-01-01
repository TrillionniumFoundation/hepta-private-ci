# Original R18 finite-panel observation

The scientific calculation ran on a Google Colab CPU runtime. HeptaRuntime on the ROG orchestration host submitted the fixed source, observed the provider job, and collected its artifacts. The host field in RECEIPT.json identifies that orchestration host, not the machine that performed the numerical calculation.

The qualifier's `device: local_cpu`, when present, means the CPU local to its Python process. Here that process ran inside Colab. The provider receipt records the actual CPU allocation (`accelerator: NONE`, `shape: STANDARD`), exact request and adapter-job identities, source capsule digest, collected file digests, and release of the task-owned runtime.

This historical observation covers the original finite panel. Its source and protocol hashes differ from the revised implementation. It does not establish the later large-distance checks; use ../colab_v2 for those results.

`results.json`, `execution_manifest.json`, `stdout.log`, and any `results.npz` are the exact collected scientific bytes. Each transfer chunk and each complete artifact were hash-checked. RECEIPT.json is a public projection of the original operational receipt: account metadata, provider endpoints, private paths and authorization information are omitted. No numerical values or source hashes in the scientific files were rewritten.
