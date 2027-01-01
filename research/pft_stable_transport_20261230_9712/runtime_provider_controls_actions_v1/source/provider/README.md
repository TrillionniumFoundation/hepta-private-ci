# Fixed Pythia field Runtime Provider — source candidate V1

This package contains the actual Python/Runtime integration candidate, not an execution plan alone. It extends the fixed public Runtime commit `9524d53c1e885dc73cfe247a4ec5753f4298582a` under the separate name `pythia14m_field_bool_v1`.

**Status: SOURCE_ONLY.** No Python import/AST/control, checkpoint decode, model forward, gate query, host request, provider installation, commit, or ref change has been performed for this package.

## Read in this order

1. `ADAPTER_CONTRACT_V1_ZH.md`: exact body/head/generation, state recovery, durable counter and cost contract.
2. `prepared/workers/weight/weight_runtime/pythia_field_contract.py`: fixed pins, bounded IO, token-position accounting, retained budget merge.
3. `pythia_field_engine.py`: one original body, hidden-only frozen boolean route, original 50,304-row head, all-76 state restore.
4. `pythia_field_loader.py` and `pythia_field.py`: real local checkpoint admission and actual TorchProvider implementation.
5. `INTEGRATION_LITERAL_REPLACEMENTS_V1.json`: fourteen ordered exact edits in four Runtime files, with original files preserved in `baseline/`.
6. `controls/test_pythia_field_boundaries.py` and `FIXED_CONTROL_PROTOCOL_V1_ZH.md`: eight fixed, not-yet-run synthetic groups.
7. `OWNER_PROFILE_TEMPLATE_V1.json`: structurally concrete profile/open/probe templates; actual host/path permissions are not installed.
8. `SOURCE_PROVENANCE_V1.json`, `WORKER_PACKAGE_MANIFEST_V1.json`, and `SOURCE_FREEZE_V1.json`: complete source and upstream identities.

The 18 Python files in prepared/ form one whole Runtime worker package. Nine original Runtime files and the frozen boolean router remain byte-identical; four original Runtime files carry a prominent modification notice. The supplied `LICENSE.runtime` preserves the upstream Apache-2.0 license.

## Concrete behavior

A normal admitted probe accepts a single predeclared token-id prefix. The official GPTNeoX model is invoked once. Its actual last-prefix hidden selects parent or the fixed shared W1 through the unchanged boolean gate; the original full Linear head then runs. Last logits (201,216 raw F32 bytes) and hidden (512 bytes), source identities, route, generation, and the real Session evidence link are retained in the existing ArtifactStore. The same process-local generation is held until evidence and final receipt persistence finish.

All 76 F32 state fields are pinned to an independently retained prior checkpoint/result manifest. They are checked before the request, after head selection, and after complete restoration. This intentionally incurs full-state hash/copy work; it is not a low-cost three-row-only accounting claim.

The candidate also persists attempted/admitted/invoked/returned/validated calls, reserved/invoked/returned/validated token positions, and poison in the existing durable done ledger. Recovery does not reset those budgets. Original pending/unknown and read-only completed replay behavior remains unchanged.

## Remaining real acceptance

The eight synthetic controls still need Root review and one bounded execution in the exact declared environment. The real fixed-checkpoint Provider success path and output comparison need separate authorization and original artifacts. Neither software version identity nor a full-head SHA proves a specific CPU summation graph or native quality. Rust raw-sidecar production adoption, cross-host CAS, outcome/utility evaluation, and persistent profile enablement are not claimed.

All operations performed while preparing this package were source reads/writes and byte/hash/JSON metadata work through normal Git APIs. Git objects are unreferenced pending Root publication. No private paper, trader, model cache, ledger, or NDU source is included.
