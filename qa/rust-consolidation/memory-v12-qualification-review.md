# Restore the Memory V12 cross-runner qualification dependency closure

## Outcome and ancestry

This normal merge brings in `6aa1b9e9f8d8d82ff4c07fcf521818ca9f530393` from its real common ancestor `e747efb9ab24334d3c429475f415c281ec20bacd`. The incoming branch changes one workflow. The current candidate had deleted that workflow and its entire qualification directory, so accepting only Git ancestry would leave the experiment unavailable.

The path still existed at `31880a58db10fbaed9a9e4077c1f81640fe02c97` and disappeared at the old 13-parent history-only merge `10b8e5953ab559c012cffe0a637199494169d885`. That history does not document a reviewed retirement. The complete current tracked-tree scan found no matching paths or exact copies of the five required source/data blobs. Opaque compressed payloads were not exhaustively unpacked; an inactive archive does not provide this workflow's executable inputs.

The restore consists of the exact incoming workflow, three standard-library Python files, and the original `model.json` and `probes.json`. All six files retain their original Git blob identities. The five dependencies are also byte-identical at the last surviving parent. No unrelated historical experiment, training dependency or evidence pack is activated.

## Relationship to current Rust federation

The existing `memory-federation-v2-final-verify.yml` qualifies registered Rust contracts and product composition. It does not invoke this Python artifact relay. The restored experiment independently decodes a committed learned checkpoint on replicas, transfers controller snapshots between jobs, kills the controller at transaction boundaries, and fences stale or revoked computed results at the sole release authority.

These are separate qualification scopes. The original Python experiment explicitly excludes native Rust owner authority integration, live peer transport, hardware attestation, physical-host failure, consensus, model-quality acceptance and production activation. The current Rust workflow and implementation are unchanged.

## Incoming artifact-name delta

The original donor uses exact artifact names containing both the workflow run ID and run attempt. Every download selects a named producer from the same attempt, at the directory expected by the reader. No token, foreign repository, other run ID, pattern fallback or broad artifact search is added.

The pinned `actions/download-artifact` source was read and its blob identity verified. Its destination expression selects the requested path for either a named download or `merge-multiple=true`. Therefore this review does not claim to have reproduced a nesting failure in the previous artifact-ID form. It preserves the incoming explicit-name delta and verifies its configuration against the actual pinned source:

- [Pinned download implementation](https://github.com/actions/download-artifact/blob/d3f86a106a0bac45b974a628896c90dbdf5c8093/src/download-artifact.ts)
- [Pinned action documentation](https://github.com/actions/download-artifact/blob/d3f86a106a0bac45b974a628896c90dbdf5c8093/README.md)

The original source/attempt binding remains independent of the file layout. Mixing successful jobs from an earlier attempt with a later partial rerun still fails the binding or artifact lookup. The workflow continues to require a full rerun after failure.

## Checks actually executed

All **10 original protocol tests passed**, without changing their bodies or assertions. This includes actual SIGKILL before the transaction commits and after the ownership migration commits but before acknowledgment, projection/history disagreement, consumed-grant resurrection, revoked results, replay, wrong-owner writes and checkpoint tampering.

The restored committed checkpoint contains **17,098 parameter values**. Its real decoder executed all **8 frozen probes**, each with **10 output values**, and observed a maximum absolute error of **0.0** against the original probe data. The original absolute and relative tolerances remain `1e-5`. The historical training receipt was checked for consistency; the model was not retrained.

The workflow parses as five job templates expanding to seven jobs, with seven distinct artifact producers and eleven downloads. Every expanded download name matches its producer's run/attempt name. The source dependencies and inputs exist, every original ten-minute job budget remains, contents permission remains read-only, and artifact retention remains thirty days. No automatic main-branch trigger is added.

The GitHub-only experiment entry point rejected the actual local environment. No GitHub Actions variables or runner identities were fabricated. The local tests and checkpoint decoding are not evidence of successful execution on seven hosted runners. Full test names, exact bytes, source identities, log digest and configuration checks are recorded in `memory-v12-qualification-review.json`.

## Remaining qualification

The restored workflow still needs a real GitHub Actions execution at the actual published candidate. Its original independent runner identity, same-attempt, checkpoint, authority-snapshot, release and revocation checks must all pass there. That result would qualify this bounded research experiment; it would not activate Rust product authority or waive the original transport and deployment exclusions.
