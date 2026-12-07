# Frozen native sparse-memory experiment, version 1

## Target and scope

Use the new streaming sparse hold/message profile, existing CellHead SUM-ridge (lambda0.01, bias and action/value prior included), actual native Q24 evaluation, and frozen uncertainty/abstention. This is a new structured scalar-memory task with two query-routed heads, not a generic language model, HCSN PDE, trusted Evaluation service, or PoUW. All native observations remain DENY_ALL.

The source baseline is local commit aec41debd0e940cad7d0cd0ea55d83c1d7365a83 / codex-rs tree97921812e7b0c4b595ad429f4a0441500a7efc5b. Library stage A is9294690602fce1ea3c6105a898e5b4fe5130819d; plumbing1c99e959cb23e7a67be8ee74b184d214cb637359; complete native runner d620c55017bec4a4cab7cf6fc298f12bd2dedf94 / tree956c9144e989c8390a138671abc36100fbdd9fd3. Actual debug native binary SHA2567d2aa7f57e14c64a63501c7c97416247ba75f6e4c30496b0bb3bce88b321399c. No compiler optimisation speed claim.

## Data and selection fixed before generation

Copy original_policy.py unchanged (SHA bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e). Templates66231,66239,66247,66311,66319,66323; suffixes231,239,247,311,319,323. Roles are permutation(default_rng(912000+suffix)); five decoys use seeds3000000+17*task_seed+1000*(position+1). Base task seeds: train wide1017000/late1027000; valid1037000/1047000; fresh1057000/1067000, plus suffix. Qualification uses separate template66000/suffix0; training bases1077000/1087000, validation1097000/1107000 and prediction1117000/1127000.

Per law/template:256 train,128 valid,512 fresh. Each query branch has exactly256 training rows across the two laws, within the existing native bound. Total main experiment3,072 train,1,536 validation,6,144 unique fresh episodes. Qualification is a separate4-episode/law/role fixture and is not a quality sample.

All four scheduling policies and21 source pairs are enumerated:84 candidates/template,2 native fits/candidate,1,008 fits for six main templates. Qualification has another168 native fits. The new example unit regression has1 native fit; preexisting crate tests have their own uncounted internal work and are not included in this experiment total. There is no BP, teacher call or GPU. Each candidate uses actual packet encode/queue/decode for training and validation, not an offline wire-count model.

Source JSON has only schema/task/law plus episode_id/query/ticks. Labels and owner role/seed records are separate. Episode IDs hash fixed protocol namespace/template/phase/law/row index; they are not a function of future input bytes. Future-file SHA is only an external file pin, never placed in the transport header or numeric head input. Public deterministic synthetic seeds are not secrets; fixed-seed arrays do not prove a random-law information theorem.

A candidate fits on normal training, then scores wide/late×normal/drop-first-event validation. Eligible means all four MSE≤0.02. Select lowest mean sent application bytes among eligible, then worst MSE then lexical ID. If none eligible, retain the best worst MSE and label validation failure. Per-policy candidates are frozen too. Any native solver refusal aborts the phase and is retained; no implicit numerical fallback, retuning or fresh-guided candidate change.

## Prediction and grading

Freeze all six native model files before fresh generation. Predict in a new native process, passing only model/source paths and exact byte pins. A macOS sandbox-exec profile denies file-read-data for the entire fresh private directory and denies network; other default OS operations remain allowed. This is a specific private-file boundary, not a default-deny whole-machine sandbox or malicious-host protection. Each profile is actually probed with an isolated Python process: model/source reads succeed, label and owner reads must raise PermissionError. No label file descriptors are inherited by the worker.

The first default-deny OS probe aborted even an allowed cat; it is a failed exploratory boundary probe, retained separately. The second allow-default/deny-private-content profile admitted the intended file and refused the authored private label. Qualification must additionally run the actual native predictor and real private-file probes before the main experiment. Do not mark an aborted positive probe as success.

Predict all preselected distinct policy candidates under normal, drop-first-event, delay3. There are144 views /73,728 rows but only6,144 unique episodes. Primary24 groups are main×two laws×normal/drop, each passes iff MSE≤0.05 against original FP32 targets converted to f64. Stress12 groups add delay3; retain all failures. Grade only after the complete prediction closure and an immutable pre-grade commit. No retries under the same output directory.

Before scoring, independently verify every receiver coordinate using an offline last-visible-event calculation, every saved prediction using Python integer dot products and truncation toward zero, packet counts/bytes and every first-episode encoded packet using Python struct/HMAC. This reference reads model/source/prediction only, not private labels. It is an independent implementation check, not a formal compiler proof. Do not require all masks/faults to be independent statistical samples.

## Costs and limitations

Record exact native command, return code, full stdout/stderr, whole-process wall/user/system/RSS, original fit receipts, all actual wire counts and costs. Nested native times are not additive to outer process time. All debug build, qualification failures, OS probes and main experiment phases remain distinct. Compiler/hardware contention, energy, physical NIC traffic, all research authoring and infrastructure are not fully measured; full_cost_completeness=false.

116 bytes is actual application encoding. Selected inference uses two active source registers and one receiver; seven sources are candidate opportunities, not seven separate OS workers. HMAC keys are public synthetic fixture keys. Receiver ownership, consent, topology election, teacher rights, long-lived ParentUse, independent panel/label administration, semantic contribution deduplication and reward settlement remain outside this experiment.

The previous Python experiment remains immutable. This native task uses a different SUM-ridge objective and new templates, smaller training groups and different seeds; do not call it byte-identical to prior NumPy learning or a direct speed comparison. Native crate tests and example tests precede the experiment. Run scoped fix/fmt only after source/data qualification, and do not rerun tests after style.
