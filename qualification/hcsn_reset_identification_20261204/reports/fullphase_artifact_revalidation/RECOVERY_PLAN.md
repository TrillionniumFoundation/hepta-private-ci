# Fullphase artifact-recovery revalidation plan

This is a recovery check after loss of the earlier local /tmp tree. It is not a new experiment, training run, seed, observation, blinded evaluation, or recreation of the previous report's exact bytes.

Read-only source of record: TrillionniumFoundation/hepta-private-ci at d25883906fbcf511d894ef7bcee8aac2ccb0e236. Restore the original 65003 and 65017 source, all four original result/predictions artifacts, and the frozen independent validators. Use 65003 v1 and 65017 order-only v2 without editing any scientific gate. The two original large validator output reports were not retained locally; new reports will carry new runtime versions, timestamps and paths.

Before validation, verify every original part's bytes/SHA256/Git blob SHA and every reconstructed whole artifact's bytes/SHA256/Git blob SHA against the published manifests. Verify the original source and validator/helper SHA256 identities. Do not execute the original training source: the validator only parses embedded input literals and independently recomputes forwards.

Run exactly the archived validator CLI once per recovered seed, using CPU NumPy/SciPy/threadpoolctl. No self-test expansion, new model tuning, gradient steps, threshold changes or new cloud task. Report all returned failures. Distinguish arithmetic/artifact pass from training completion, half-step numerical gates and target-quality censoring. The original short-flow arm remains a quality failure if reproduced.

ROG lacked threadpoolctl during an earlier preflight; no validator was run there. That failed preflight is retained separately by cloud_resources. Use the existing complete local CPU stack without installation. Do not claim recovery timing as training speed or count the 120 independent archived-checkpoint forwards as new training observations.

After the recovery check, persist the new reports and a manifest with original input identities and current execution environment; continue the separately assigned moving-boundary derivation.
