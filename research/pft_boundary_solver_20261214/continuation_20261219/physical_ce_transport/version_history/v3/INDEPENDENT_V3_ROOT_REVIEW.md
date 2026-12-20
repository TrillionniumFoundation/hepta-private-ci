# Transport v3 independent root review

Reviewed against the preserved v2 sources, the actual installed wrapper and dispatcher readback, and the read-only selected-release plan. No remote computation was performed during this review.

The change keeps the original executable shell wrapper in every actual command. The wrapper, `/usr/bin/python3.14`, and dispatcher are separate regular-file identities. The verified dispatcher is imported only for `make_plan`; its release closure and interpreter checks remain active. Five reviewed release modules and the selected release path are pinned. The effective SDK command is evidence, not a replacement execution path. Post-command checks cover the bootstrap chain and admitted modules.

Only inspect-key, submit, run and fetch are admitted. Private-input flags are rejected, and ordinary submit/run replies must explicitly report null private inputs. This matches the audited schema-1 payload branch of the installed source. The prior v2 failure is admitted only by exact STOPPED and three-event ledger bytes, linked hashes, zero commands, zero keys and empty original identity. This evidence applies only to that known pre-dispatch stop and does not justify replay of any unknown job.

The v2 process-group lifetime and delayed signal handling remain unchanged. The new version preserves create-only output, one original execution per key, stop-on-unknown behavior, independent initial deployment accounting, and raw command receipts. The scientific six-source manifest remains unchanged.

Reviewed source pins: transport manifest `1e52423959fb605a44be305dddef285961a6907a1b941304f99fbb8776ea1ca5`; supervisor `ac31344f71e1df82aa8c2568d79cdb7e550f4f8c7e9e0f23ae4ddbd53cb52857`; protocol `17bd87926c51c811bf14c157f6af3337776de593746be11eb9cda52245c3b310`; verified entry `c13b1ae812e79a2056175389a3020f565dbc173ead711f733dd5034bddc9d9bb`.

The implementing agent reports 25 local transport checks and seven checks against actual installed adapter sources. Those checks are offline compatibility evidence. Root reviewed the changed source and contract; no duplicate test run is represented here. Physical-node completion still requires fresh original execution receipts and numerical results.
