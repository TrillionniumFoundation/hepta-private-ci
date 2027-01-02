# Native ledger / longitudinal evaluation time bridge

## Qualified result

The original complete 190-member workspace ran the scoped `codex-hepta-intelligence-eval --lib` gate: **162 passed, 0 failed, 0 skipped**, across one binary. Scoped `just fix` and final formatting returned zero. All six source files remained unchanged after testing.

The source API base is `b648eab6a6f50d3cd557733480c1595c17cb6bdb`. [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) identifies exact tested bytes; [QUALIFICATION.json](QUALIFICATION.json) records commands and boundaries. This is not a test of every workspace member.

## Concrete mismatch and fix

The live terminal runtime freezes datasets through its shared writer using Unix milliseconds. The existing `prepare_self_evolution_selection_v1` passed one scalar `now` both to dataset verification and to a longitudinal evaluator whose contract explicitly uses microseconds.

| Value | Domain |
| --- | --- |
| Native dataset producer authentication/expiry and outcome watermark | Unix milliseconds |
| Longitudinal Generator/Evaluator/Observer principals, signatures and scheduled revocations | Unix microseconds |
| Frozen plan time, observed-window start/end and minimum duration | Unix microseconds |
| Selector admission, cached selection and rollback follow-up | Unix microseconds |
| Memory grants, task ticks and model horizon | Separate existing contracts |

`SelfEvolutionUnixTimeV1::from_system_time` accepts one host-supplied sample and preserves its microsecond phase. Milliseconds are derived as `unix_micros / 1_000`; no second clock read occurs. Pre-epoch and overflow conversions fail.

`prepare_self_evolution_selection_from_millisecond_ledger_v1` verifies the unchanged dataset in milliseconds and independently configured evaluation evidence in microseconds. Dataset fields, signed payloads and their digests are never rescaled. The original same-domain API remains available. The existing cross-owner path already has a distinct microsecond evaluation ledger and is not reinterpreted.

## Checks and remaining work

Four new tests cover same-sample clock boundaries, complete mixed-unit admission with unchanged receipt/signature values, old single-clock rejection, dataset expiry, digest rejection after timestamp rewriting, and rejection of signed windows/Observer times in the wrong unit. They use synthetic keys and typed ledger facts; they establish verification mechanics rather than empirical improvement or real future observations.

This stage has no native shared-owner caller for the new entrypoint. That caller must obtain the dataset through the actual writer's Evaluator-signed freeze request and use separately activated microsecond evaluation trust. Provider credentials and caller-constructed receipts cannot replace those inputs. Selection, artifact adoption and next-task Model/Parameters consumption remain separate steps.
