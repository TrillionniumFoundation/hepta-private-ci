# Diagonal derivative traces across parameter updates

This research module distinguishes the objective of a derivative trace after an actual parameter-version change. It is not a production learner or an EVAL authority.

The single frozen Colab CPU campaign completed all 3 cases, 9 refusal checks and 360 finite-difference sign evaluations with exactly 2 source optimizer steps. Full-history replay agrees with the original source BPTT; retaining old eligibility after an encoder change does not. A real readout-only update whose encoder bytes remain unchanged permits exact reuse on the same recorded history.

See [RESULTS.zh-CN.md](RESULTS.zh-CN.md) for results and limitations and [THEORY.zh-CN.md](THEORY.zh-CN.md) for derivations and preselected controls.

## What is here

| File | Role |
| --- | --- |
| version_boundary.py | Three explicit research boundary modes; no implicit reset |
| diag_trace.py | Prior fixed-version trace; only its source SHA literal was adapted |
| experiment.py | The exact pre-execution campaign, source profiling and raw artifact retention |
| PLAN.json | Frozen cases, all tolerances, refusal codes, call and resource budget |
| PRE_EXECUTION_SOURCE_MANIFEST.json | All 15 frozen source/input hashes |
| frozen-source.tar.gz | Complete as-run source, fixtures and model snapshot |
| cloud-evidence.tar.gz | Untouched cloud output, all raw arrays/journals and original inputs |
| qa_readback.py / QA.json | Read-only byte/array/journal verification and result |
| root_review.py / ROOT_READONLY_REVIEW.json | Independent reviewer: closed-form bias and all FD sign journals |
| FROZEN_BUNDLE.json / COST.json / FORMAT.json | Freeze identity, measured cost and formatter scope |
| control-evidence.tar.gz | Exact wrapper, plan/execute/collect records, original errors and local QA/format logs |
| PUBLICATION_MANIFEST.json / CONTENT_SCAN.json | Publication byte roster and bounded credential/URL pattern scan |

The actual model SHA is `bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b`, the independently validated as-run norm repair. It is not silently replaced by any later formatting of that source. Earlier #8211/#8217 evidence remains unchanged.

## Inspecting without running a model

Extract the archives only into a new directory. The frozen archive holds source-relative names; cloud evidence holds `source/`, `bootstrap.json` and original stdout/stderr.

To reproduce the read-only QA, create a fresh review directory with this layout:

- `FROZEN_BUNDLE.json` copied from this publication.
- `source/` populated from `frozen-source.tar.gz`.
- `cloud/originals/` populated from `cloud-evidence.tar.gz`.

Then run `python3 qa_readback.py /absolute/path/to/new-review-directory`. It writes a new QA.json and never imports Model. The existing publication QA is already preserved; do not overwrite it.

Executing `experiment.py` would be a new scientific run, not read-only verification. The archived campaign has already executed once; no rerun was used to obtain these results.

## Contract and scope

REPLAY recomputes all committed observations with the new fixed checkpoint from an independent zero initial state. DETACH retains the old hidden state and explicitly sets its derivative with respect to the new checkpoint to zero. READOUT_ONLY additionally requires byte-identical actual recurrent parameters and source/config/layout before retaining both state and derivatives.

These modes describe different objectives. Current zero encoder gradients do not prove unchanged parameters when optimizer momentum exists; actual bytes are checked. A pending old teaching ticket remains owned by its old checkpoint.

The implementation is one cutover from an ordinary zero-origin trace with identical dimensions. It does not implement chained boundaries, cold restore of the new wrapper, trusted custody, global anti-rollback, parameter updates from its proposals, evaluation or adoption. External hashes are commitments to bytes, not evidence of an independent custodian.

This study has no new independent tasks and no claim of continual-learning advantage, improved agent performance or RSI. Full history retention/replay, source/parameter hashing and audit copying have real costs beyond the compact derivative state.


The independent root review also verifies every encoder stale-minus-detached bias against the saved teaching signal and alpha, with maximum error 2.7755575615628914e-17. It adds no model calls. Its script resolves archived cloud/originals next to itself; copy it into the fresh review directory before a read-only replay.
