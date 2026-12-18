# Saved A3/BP4 first-divergence application

This change applies the existing exact first-divergence primitive to the actual, hash-bound Fit53 design161 evidence. It adds the raw-law adapter, input qualification, bounded runner and a separate one-step action/continuation diagnostic for the preselected `iid_45` failure. It performs no model training, checkpoint editing, new Actor execution, new world sampling or heldout evaluation.

See `RESULT_ZH.md` and `ONE_STEP_RESULT_ZH.md` for measured results and limits. The complete exact per-world outputs and original execution closure are preserved in the private archive identified by `DELIVERY_ARCHIVE.json`. `result/OUTPUT_MANIFEST.json` describes the archived output files. Private checkpoint and feature arrays are not included in this Git change.

## Reused upstream dependency

The executed `source/saved_policy_defect_decomposition.py` is a byte-identical copy of `qualification/wsp_saved_policy_first_divergence_20261218_2a7/saved_policy_defect_decomposition.py` at commit `c265a7b7df0ddc2a1b7ed45772d67ee973e8303d`, SHA256 `e444de19d09d255fcf36df5329de2ac3a2ab166b70a099318eb9801c5f93da94`. It is deliberately not duplicated in this Git change. Reconstruct the executed staging closure by placing that pinned upstream file beside the new source files; the runners check source hashes against the protocols.

For data-free qualification, add the existing upstream directory to `PYTHONPATH` and run `source/qualify_importer.py`. Run `source/one_step_attribution.py` for its two mathematical controls. Actual saved-evidence replay requires the original private science manifest. Completed output roots are create-only; do not rerun a frozen protocol over its existing output.

The one-step diagnostic fixes all other BP4 policy actions. A state-level action override does not show that shared neural weights can realize it without harming other states.

## Recorded validation

Importer controls passed exact normalization, edge fees, zero-mass and nine rejection cases. The actual161 execution completed 142,866 saved argmax checks and 285,732 Bellman substitutions. The separate one-step execution completed eight action backups and rechecked its206-state world. Both processes exited0 under frozen resource limits.

Repository `just fmt` was attempted in the isolated local checkout; `just`, Cargo and rustfmt are unavailable there. Only qualification Python, reports and evidence metadata changed, with no Rust source edits. Frozen Python sources were not reformatted after their identities were sealed.
