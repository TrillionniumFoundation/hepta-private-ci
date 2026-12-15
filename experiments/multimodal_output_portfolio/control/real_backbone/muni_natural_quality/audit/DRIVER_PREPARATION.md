# Independent natural-feature replay driver — prepared, not executed

replay_artifacts_draft.py is Git blob 5caedb0f4fd40f6cc067e3445f4a665e2a07a44e;
SHA256 965ff5706689ffb45fd3e3a1f1411e8185215b5a2f1a064e195829113d187395.
Its Python AST syntax check passed after the local executor recovered.
No Torch/import, full driver, neural forward or scientific result replay ran.

The driver requires authoritative full scientific-manifest, runner, protocol
and format-map SHA256 identities. It rejects incomplete science and manifests,
checks original files, and writes only to a fresh path outside the immutable
science directory. Its source budget is 120 seconds, intended outer supervisor
180 seconds, one CPU thread and 1.5 GiB RAM. No optimizer/model execution.

Implemented checks cover eight original image hashes/pixels and independently
specified resize/crop/normalization; original mean/std bytes; standardization;
posterior split; all six CPU-seeded noises and six generator end states;
saved mean/sampled contexts; all 36 generated feature plans and five baselines;
120 paired arrays and 30 image summaries; shared-input provenance; actual
CLIP/MUNI invocation/MAC ledgers; exact checkpoint file hashes and the stored
visual/MUNI binding inventory.

## The remaining format adapter is deliberately blocking

The exact frozen quality_metrics.py source identity is still unavailable:
only an earlier abbreviated SHA was recovered, which GitHub rejected.
Do not invent its identity or guess its fields. Once the authoritative file
is recovered, bind a JSON format map containing:

- schema: natural-feature-audit-fieldmap-v1;
- producer_result_schema, producer_metric_source_path,
  producer_metric_source_sha256;
- array_fields: canonical metric names to the producer's actual array field.
  Each entry has field and an optional identity/not transform. Rank entries
  may declare the producer's explicit invalid_sentinel;
- summary_fields: exact producer names to canonical metric and one of mean,
  finite_mean, sum, all or finite_count;
- additional_fields: an empty list. Full completion rejects unmapped arrays.

Core definitions and numeric tolerances are not configurable through the map.
Every reported metric-array field must be accounted for. If the actual format
needs another derived flag, implement/freeze that algebraic definition
explicitly before audit; do not relax a quality mismatch after observation.

The definition core passed six small fixtures before the executor outage.
Those fixtures do not execute this driver. Full static integration review,
format adapter binding and an actual retained audit receipt remain required.
Source preparation does not close the natural-quality or NDU-optimality
blockers.

Revision v2 moves the artifact-inferred natural-forward flag after both the
executed ledger and weight-binding/inventory verification. The earlier draft
is retained as an unexecuted source version; no scientific definition changed.
