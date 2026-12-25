# WSP continuation V88: actual results and reproducible analysis

This increment preserves the fresh GPT E3 candidate's original evaluation, compares it with the already completed matched-budget Adam endpoint, reanalyses an upstream paper's released records, and develops finite exact checks for joint Reset and pooled-NDU planning. It also includes the current Pocket4 read-only observations, the fixed-main research audit, the completed eight-slot proposal result, and the HIA build/identity findings. It does not adopt a candidate into production.

## Evidence map

| Directory | Contents and scope |
| --- | --- |
| `B_fresh_gpt` | 32 original scientific artifacts, evaluated program/configuration, saved-row audit, full scoring diagnostics and figures |
| `comparison_recovery_v2` | Original comparator result reconstructed to its retained bytes, separate fresh rerun and timings, paired scores and costs |
| `C82_endpoint_projection` | Exact nine-file projection from the previously published Adam archive, with original member identities |
| `diagnosis_primary_v88` | Fixed upstream source, Apache 2.0 license, released records, schema failure and corrected record-only reanalysis |
| `math` | Joint-state Reset identities, truncation bounds, completion-constrained pooled NDU, exact finite qualification and independent review |
| `main_a464` | Fixed-main audit, complete changed-path inventory and primary source identities |
| `pocket4_readonly_v88` | Current public control/evaluation summaries; no model forward or production modification |
| `neuron_fkeep_v85_local_v89` | Completed single-LP eight-slot proposal, actual resource origin, no-candidate result and schema erratum |
| `HIA_build` | Exact V3/V4 build source bundles, Git-to-overlay maps, finite-test output and failures |
| `HIA_reuse` | Audit of the existing scalar/page owner implementation; historical export and canonical Core identities remain distinct |

The complete current Chinese report is in `qualification/wsp_current_checkpoint_study_20261218_6016`. It separates demonstrated results, upper bounds, numerical solver returns, software qualification, and unclosed end-to-end claims.

## Reproduce the endpoint comparison from saved outputs

From the repository root, use a new output directory. These commands consume saved generations without loading or running a model.

```bash
mkdir -p /tmp/wsp-v88-reader-reproduction/c82
python -m zipfile -e qualification/wsp_research_continuation_20261220_v88_6016/C82_endpoint_projection/C82_ENDPOINT_PROJECTION.zip /tmp/wsp-v88-reader-reproduction/c82
python qualification/wsp_research_continuation_20261220_v86_6016/endpoint_comparison/compare_saved_endpoints.py --direct qualification/wsp_research_continuation_20261220_v88_6016/B_fresh_gpt/raw --trained /tmp/wsp-v88-reader-reproduction/c82 --output /tmp/wsp-v88-reader-reproduction/comparison.json
```

The unchanged comparator's SHA256 is `d86492731d21ecb5bf8458407299749f9b7deab5a7667b26bf15bb6f107f8ef0`; its scoring module is `c78aec623a7952ed1a2dfa14ad156489a157a706a03445346d01a80eebf12247`. Verify the projection manifest before consumption. Scientific fields are deterministic; newly measured runtime fields are new measurements. `RECOVERED_ORIGINAL_RESULT.json` and `FRESH_RECOMPARISON_RESULT.json` retain separate identities.

The full C82 archive remains at `qualification/wsp_research_continuation_20261220_v85_6016/matched_budget_adam_C82/C82_COMPLETE_EVIDENCE.zip`, SHA256 `604289be365bdf64373d878c4a9e5d5f54b09b652881080dc417ecd15c92e6ee`. This increment does not create another full duplicate.

The upstream `diagnosis_primary_v88/source` directory is a byte-preserved selection used for this record reanalysis, not a complete upstream checkout. Its original README retains links to additional upstream files. The complete fixed source is available at [FabSchmeiss/FromDiagnosisToRepair, commit 76a4b00513e4d1abb55794efd6617ce3dbd22168](https://github.com/FabSchmeiss/FromDiagnosisToRepair/tree/76a4b00513e4d1abb55794efd6617ce3dbd22168).

## Interpret the results

E3 and Adam improve different output formats. E3 fails the original combined acceptance gate; Adam passes it, while both retain format-specific limitations. The 114 examples are exposed development evidence, not a new independent test set. Cost comparison includes E3 observation and evaluation; assignment time alone is not end-to-end speed.

The eight-slot proposal returned no finite endpoint. No dependent Actor/DP evaluation was dispatched. A numerical infeasibility return alone is not an exact impossibility proof for the weight family. The NDU qualification uses small finite rational models and does not establish improved HeptaTrader returns.

HIA's actual canonical Core is 2,338 bytes / `31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d`; the exported file adds one LF, giving `54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d`. V4 stopped before patching because these identities were confused. The existing page mechanism is reusable, but this snapshot does not claim an end-to-end native editing success.

## Provenance and publication

`PUBLICATION_MANIFEST.json` lists exact bytes and Git blob identities. Original measurements and failures are preserved; derivative summaries are labelled. No private Neuron row table, full runtime configuration, credential, production checkpoint, or large compiled binary is included. Formatting evidence records actual `just fmt` and its scope; a no-op formatter does not mean that every research-language file was formatted.
