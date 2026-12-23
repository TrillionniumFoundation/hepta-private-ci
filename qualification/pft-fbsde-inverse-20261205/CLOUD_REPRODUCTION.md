# Kaggle reproduction of the PFT boundary-inverse qualification

This is a completed CPU reproduction through hepta-runtime, not a long-running unattended task or a claim of 20 hours of research.

## Provenance

- Router request: `pft-fbsde-inverse-20261205-v1`.
- Provider request: `hc-d377095628e22e5770d0a6ffee4ef2c8ee73bddf`.
- Private notebook: `alexqipku/hepta-hc-d377095628e22e5-b4171adb7ee36e1aacbf6d00`.
- Kernel ID 149743793, version 1, CPU, network disabled.
- Planned 2026-12-05 08:06:49 UTC; submission acknowledgement 08:07:48 UTC; COMPLETE observed 08:14:02 UTC; outputs verified and retained 08:15:47 UTC.
- Final router state COLLECTED, compute_succeeded true, no missing outputs.
- Python 3.13.18. Endpoint, analytic, and peer-ring subprocesses each exited 0 with empty stderr.
- Wrapper execution time 9.280791905 seconds; provider lifecycle and cold start are separate.
- Colab readiness inspection returned no ready allocation; the selected Kaggle CPU provider was used once. No account rotation or duplicate submission.

## Source identity

| Script | SHA-256 |
| --- | --- |
| endpoint_inverse.py | b13cedb38fa6866bedeb7d70417ca855083d83a41429dcbb75b2921f6ecc602c |
| analytic_boundary_inverse.py | 6a4a1a0c445c415f397c418521c2c9c7468a638235df6e7c0f0c10b50c5d95dd |
| peer_stats_ring.py | 5656dcddaf4ad859d85256ee09b58cb073cd972f4b41938e9435ec0d940ec21e |

The wrapper embeds these exact source bytes and runs each in an isolated temporary directory. Its original SHA-256 is c4a2d37b8a3c6806400c434518189e3d829c86d4736183bf70747e7695fb6141; the runtime-generated execution script has a distinct hash recorded in the router receipt.

## Comparison

The comparison lists 149 scientific summary values. All matched with absolute tolerance 1e-7 plus relative tolerance 1e-5. This is a numerical portability check, not 149 independent hypothesis tests, a preregistered benchmark, or a claim that every diagnostic field is equal. Timings, PIDs and solver iteration counts are not matching criteria.

The largest listed absolute discrepancy was 1.12470591e-6 in a near-boundary nonlinear-solver parameter-error summary, within the specified relative tolerance. The ill-conditioning and negative outcomes remain present on Kaggle.

## Artifact representation

The files under `cloud_results` in this Git commit are compact JSON serializations of the recovered provider artifacts. They retain all parsed fields but are not byte-identical to the provider's pretty-printed files. Original byte counts and SHA-256 values are in `router_receipt.json`. The original raw files were independently reconstructed and verified against all five expected hashes before compaction for Git. `comparison.json` and `router_receipt.json` are locally produced evidence records.

Local execution-server reconnection temporarily removed the scratch directory. Source files were restored byte-for-byte from session-held copies; cloud artifacts were restored chunk-by-chunk with per-chunk and whole-file hashes. Audit prose was reconstructed and explicitly marked where original prose byte identity could not be verified. No cloud job was resubmitted during recovery.

## Scope

The peer test uses four independent local worker processes and neighbor-only ring transport. It is not a WAN deployment, secure aggregation, Byzantine-robust protocol, or an integration into the production Hepta neuron runtime.

The analytic test identifies declared coefficients of an idealized constant-drift Brownian first-passage model from its discounted hitting responses. Existing mainline runtime readouts and trainability contracts need separate qualification; the cloud reproduction does not establish that adapter.

The repository formatting gate was attempted from an isolated worktree, but worktree creation failed with user disk quota exceeded. Therefore `just fmt` was not executed and is not reported as passed; see FORMAT_GATE.md.
