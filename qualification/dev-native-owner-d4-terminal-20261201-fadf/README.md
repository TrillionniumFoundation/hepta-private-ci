# D4 complete-package failure: original evidence

The fixed D4 Linux qualification failed. Its seven complete packages ran 1,230 ordinary tests: 1,229 passed, one failed, and 18 original identities were ignored. Of 34 required cases, 33 passed and one failed. All four separate-owner parents, `just fix`, and final `just fmt` were not reached.

Run `46751094911`, job `143014114357`, artifact `15543908204` used qualifier `002ffead5afa110419d3e429c565112c8ceb5ab8` and product `9c9b6809f337415c0511d1b69ef7df42ce6d257b`. The original 2,866,073-byte ZIP has SHA-256 `e6dd1e4ba2e49a097c6aacf3f01b90d2e99d0c3c88ffce1ba5d09edd7ea9cea8`.

## Actual failure and source interpretation

The sole failed case is `native_app_server::tests::remote_memory_tests::native_dev_owner_accepts_actual_sealed_receipt_without_replay_authority` in the Worker-host unit binary. Its original JUnit reports `dev owner persistence outcome unknown; do not repeat this write`. It does not retain a more specific inner error.

Independent fixed-source review found that the shared mock successful response still reported spawn generation as Running lifecycle generation. The new production client correctly expects Running to be spawn plus one. This is a source-based explanation, not extra detail recovered from the generic JUnit error. The other receipt-rejection test passed, but its old invalid shared envelope can reject before inner receipt validation; that result alone does not prove its changed-field rejection paths. The subsequent one-file D5 fixture correction is a separate source epoch.

No explicit separate-owner parent ran in D4. This epoch establishes neither their Memory writes nor their ACK outcomes, and it does not resolve older D2 unknown writes or other platform failures.

## Independent byte readback

The artifact-only reader completed once with exit zero. It matched all 598 unique ZIP members and 595 inner manifest files, all 561 selected raw Git source paths, all 84 pins, the exact inventory/JUnit identity sets, the original failed summary, and all 49 frozen executable identities after the complete-package failure. The actual 510,480-byte issuer executable is retained; the other executable bytes are not archived.

The Git expectations are derived from the prior fixed selected-source input and independently checked complete product/qualifier Git-tree deltas. They are explicitly not a newly retrieved API response or a complete repository dependency closure. The fixed Git identities and derivation metadata remain in `SOURCE_GIT_INPUT.json.gz`.

`verify_saved.py` consumes only the fixed original ZIP and the decompressed fixed source-Git input. It executes no archived code, native test, model, or Memory write, and creates its output without overwriting. The saved readback remains `native_qualification_passed: false`.

The original raw job log, readback, Git expectations, API observations, and read-only receiver receipts are stored without byte changes in gzip containers. `CONTAINERS.json` binds compressed and raw identities. The network receipt bundle preserves original UTF-8 bytes as strings with per-file identities; the full original ZIP carries the transferred bytes, without duplicating its base64 transport chunks.

## Qualification preparation and limits

The preparation ZIP retains the original D4 qualifier source inputs, project-tooling baseline, 11 successful formatter commands, the separate Prettier checks, helper-import controls, and publication readbacks. It was packed after the native failure without rerunning any of those commands. That original project formatter selected zero language groups on seven new qualifier paths; it is not a whole-product or full-repository gate. Final integration formatting belongs to the owning audit branch.

Wrapper wall time and waited child CPU remain the original bounded observations. They do not establish full remote-provider, GPU, training, or billable useful-work cost. Records remain synthetic and provisional, without replay, training, reward, or natural-user-consent authority.
