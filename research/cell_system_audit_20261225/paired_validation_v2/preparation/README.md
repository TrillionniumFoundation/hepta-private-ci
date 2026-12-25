# Existing-candidate paired validation V1

This is a new independent experiment over the actual BVLS candidate. It reuses the qualified actual A2 Reader/owner path and the original exact validation metric. It does not rerun training/BVLS, release E, close a fabricated StudyChain, renew the old profile lease or grant production adoption authority.

## Fixed work and decision

The parent and candidate each consume every original V1 input: 135 rows in three new owned_chunk invocations of 64, 64 and 7. There are six actual A2 invocations and 270 Reader calls. The previous 16-row parent observation is not reused.

Both complete prediction groups are independently rechecked through raw_projection.original_invocation and durably written to PREDICTIONS_COMPLETE.json before the evaluator may open the V1 label file, once. The unchanged exact_metrics.measure/numeric_selection use subject/class-balanced metrics. Admission requires Brier gain strictly greater than 1/512 and balanced-accuracy loss no greater than 1/50. There is one existing candidate and no threshold adjustment.

Only if admitted, one additional actual Reader call consumes the candidate from its last validation chunk's original owner selection. This uses the predeclared first V1 row; it is a legal next-use, not a held-out utility estimate. The upper bound is 271 Reader, zero native, zero solver and zero E calls. Rejection retains the parent with 270 Reader calls.

The actual slots/ordinals remain the original input schema:

| Stage | Slot | Ordinals | Reader capacities |
|---|---|---|---|
| validation_parent | parent | 0, 1, 2 | 64, 64, 7 |
| validation_candidate | candidate | 0, 1, 2 | 64, 64, 7 |
| next_use, conditional | selected_next_use | 1 | 1 |

## Complete source closure

Start a new source root from the actual 90-member manifest at /home/qian-qi/hepta-cell-fcf2-bvls-bounded-static-20261225-v1/SOURCE_MANIFEST.json, SHA256 9f1f53c1d7c5408509d208321768b1ba092a70b5371fb62872338f3b2169ae6e. All 90 members remain byte-identical. Add exactly source/bounded_validation_entry.py, source/bounded_validation_gate.py and source/bounded_validation_access.py from this frozen overlay.

The full manifest has 93 members, schema hepta.learn.har.a4-sources.v2 and the original scientific_protocol_sha256. The old integration entry/gate/native child, references/metrics, optimizer, Rust source/binary and profile are unchanged. The new explicit GO grants the new evaluation scope; the old GO is checked only as historical provenance.

## New EXECUTION_INPUTS

Schema: hepta.learn.bvls-paired-validation-inputs.v1.

Copy the following fields exactly from the original bounded EXECUTION_INPUTS.json (SHA256 325bb15f95dcd418330e954f3c6b3a9780213679f38cce8eafe35644fe8f6be0): a2_binary, a2_capacity_admission, a2_parent_qualification, a2_qualification, a2_source_manifest, baseline_dependencies, curator_result, encoding_files, libraries, python, runtime_owner_contract, owner_valid_from_ms, owner_expires_ms and protocol_sha256.

Add full FilePins:

| Field | Actual original |
|---|---|
| original_execution_inputs | Original bounded EXECUTION_INPUTS.json |
| original_execution_go | Original bounded ROOT_GO.json |
| original_integration_result | 11080 B INTEGRATION_RESULT.json, SHA 135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe |
| original_exit | Old integration job exit.json, 495 B, SHA ca85e3e48f609194707057ec936d8e2b6a6c427a0cf702e37be68b100928e14d |
| original_exit_witness | Old integration job exit.witness.json, 208 B, SHA 43f68c22da118948ebf69994050e32bd87425ceb3404288a753024c3e1e265e4 |
| candidate | actual_fit.candidate.candidate from original INTEGRATION_CANDIDATE.json |
| parent | actual_fit.candidate.original_parent from the same original |
| profile | actual_fit.profile from the same original |
| cold_check_result | /home/qian-qi/hepta-cell-fcf2-bvls-cold-result-20261225-v2/COLD_CHECK_RESULT.json, 4686 B, SHA d59171a35d2644cd0f932fe797836cad185dacd0dee8efe55bcabf790bd69e74 |
| cold_request | Cold job request.json, 1372 B, SHA 7f1133018230ec6773ad8082390db914eb5999137871dff9265067774823668e |
| cold_exit | Cold job exit.json, 499 B, SHA df130b6af6fef489fdd45e3cb49a1f47fab91100bd4179a9b8464bfa2ddd2924 |
| cold_exit_witness | Cold job exit.witness.json, 208 B, SHA 404e3b07686d33e699f09119ad71031dfe4925522b0545c2ab24a8ce77049d33 |

The old integration root is /home/qian-qi/hepta-cell-fcf2-bvls-bounded-run-20261225-v1. Its outer job directory is /home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac0298f6-d253-24104. The cold job directory is /home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac128058-d253-242f9.

The gate binds the actual original candidate SHA 5d78e54b19decd7605aaf379aec4213d8ee75f6b3b4481c8969a36469b50fcf0, parent fad92aafab7e4726330bec835540e08aafc4b86f1969e6ffcba051243e68c253, both real durable outer completions, exact cold argv, and cold-source manifest cfaafd4daaac0d90ab53e3128058dddd2fc0028257485e5c0f8627050ee5d186.

Add a new study_id, source_root, complete source_manifest, output_directory and transport_root. Output and transport must be absent and outside every original source/data/control/result root. Use a short transport root such as /home/qian-qi/bvlsval25v1 to retain the original socket-length bound. Copy the exact SCOPE literal from bounded_validation_gate.py to config.scope.

New GO schema is hepta.learn.bvls-paired-validation-go.v1, with status GO, stage paired_v1_existing_bvls_candidate, exact execution_inputs_sha256, source_manifest_sha256 and scope.

## Execution and accounting

Root reviews the concrete new material and launches:

    /usr/bin/python3.14 -I -B /NEW-SOURCE/source/bounded_validation_entry.py \
      --inputs /NEW-PREPARATION/EXECUTION_INPUTS.json --inputs-sha256 ACTUAL_NEW_INPUT_SHA \
      --go /NEW-PREPARATION/ROOT_GO.json --go-sha256 ACTUAL_NEW_GO_SHA

Use a separate admitted HeptaRuntime invocation/cgroup. Its prospective clock is captured before input/source admission. All subsequent assembly, verification, Reader work, metrics, publication and retention share one absolute 1200-second deadline, 2 GiB memory and 512 MiB output bound.

The original owner lease must still cover the entire new interval. The profile is not reserialized or renewed. Expiry blocks this entry. Old dataset preparation, training and failed-study costs remain linked; they are not reset or inferred to be zero. The new independent cost ledger is not merged into the incomplete original formal study.

The access module restricts the controller itself: only the qualified A2 executable, fixed environment and exact original input schema are allowed; repeated operations and excess Reader reservations are rejected. NumPy/SciPy/autograd activation, ctypes native loading, unrelated process execution, E/training-role reads and original-file mutations are denied. V1 labels are admitted once only after both real prediction populations. No chmod/chown of originals occurs. Rust A2's existing qualified internal ownership operations remain in the child; this hook is not claimed as an OS sandbox for that child.

## Artifacts and limits of conclusions

VALIDATION_START binds the actual new runtime/input/GO. PAIRED_INPUTS fixes complete prelabel V1 order. PREDICTIONS_COMPLETE binds both groups and their six real original input/results. LABEL_OPEN_INTENT precedes label access. ORIGINAL_PAIR_METRICS preserves exact metrics, label pin and unchanged numerical gate.

SELECTED_RETAINED_RESULT reports CANDIDATE_REJECTED_PARENT_RETAINED or CANDIDATE_NEXT_USE_CONFIRMED with actual owner/head/result pins. VALIDATION_RESULT includes all completed phases and separate actual costs, and still awaits the new outer durable exit/witness. Root must verify that new terminal before claiming the run succeeded.

Failure retains VALIDATION_FAILURE and original phase/process reservations. No automatic retry, missing-result reconstruction, threshold tuning or cold resume is implemented.

Only source inspection, AST parsing and hashing occur during this preparation. The preparer does not execute this entry, access callback, scoring, Reader, native code, solver or tests. Root controls the first real bounded evaluation.
