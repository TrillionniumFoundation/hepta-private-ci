# Independent Kaggle portability observation

Frozen before the Kaggle submission, 2026-12-09.

The original Colab job is `05814bf5-e10e-4dbf-a3c7-034c21194e22` with payload
SHA-256 `5ecfcd0e708e0eff342d9264dfffa0cd58cdb90bdc9e427b259c70d83eab1c0e`.
Its first dispatch returned `state=unknown`, `submit_attempts=1`, and `OSError`
while observing the original cloud receipt. This is not evidence of no execution.
Do not resubmit it, reset its ledger, adopt another kernel as its identity, or
erase the failure. Continue observations under the original identity.

Separately request one new private Kaggle script under the installed supported
`hepta-kaggle-account sunfo batch` channel, using stable request ID
`hepta-portability-0910-kaggle-v1`, requested accelerator `NvidiaTeslaT4`, internet
enabled only for the frozen public inputs and pinned public model, and the
existing 600-second bounded job option. This is a separately identified hardware
portability observation of old training data, not a replay disguised as recovery
of the Colab job. It creates no fresh semantic test samples and cannot change the
frozen four candidates or later test-selection policy.

Use exactly the already reviewed 12,007-byte wrapper, SHA-256
`d3493f9690a8fcfe83089a338ae213386b36dad9b9900418a00e144fb68e30ee`, and the same
174-file input archive and scientific protocol described in
`PORTABILITY_PROTOCOL.md`. The science runner's historical schema contains the
word `colab`; preserve those bytes and identify the actual Kaggle provider in the
outer execution record. Do not interpret the schema name as a provider claim.

All native byte-identity and numerical gates remain unchanged. If the requested
accelerator is absent or the Torch build differs, preserve that actual failure.
The wrapper does not install dependencies, override the accelerator, alter the
account configuration, loosen resource limits, or refit model parameters. No
provider allocation guarantee is inferred from an authorization-only readiness
check. Observe original notebook identity/version before collecting artifacts;
retain actual device evidence and failures rather than treating a GPU request
as proof of GPU execution.
