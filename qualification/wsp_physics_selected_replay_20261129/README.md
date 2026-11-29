# Fixed author patch replay: two distinct questions

This is a static preparation for arXiv 2611.27079, using the official source at `197604775ca7bc7b2474cf38025679bc38486c8d`. No checkpoint or edit binary has been downloaded by this preparation. No neural forward, backward pass, optimizer, or new cloud allocation has run.

## What is fixed

The comparison is the original small checkpoint and the author's selected `target_informed/small/run2/edit_large.npz`. The published run record gives the edit's complete size as 3,114,480 bytes and SHA-256 as `bca55e239d99e3ee0be1273ad49a15c2511215da40c5cb863980904eb9fba7fa`. Replaying that artifact does not repeat the agent's search or train an SAE.

The checkpoint filename is `best_model_pretrain_s.pt`. The recovered official record explicitly excludes pretrained checkpoints from its archives. Its full download size and SHA remain unknown until the record's 2,825-byte README is recovered. Multiplying a parameter count by four does not determine the checkpoint-container size.

## A. Recompute the complete original quality gates

Use all 20,480 published test jets and their original perturbations. Run the published score entry for the original state and the fixed edit. `--no-weff` removes the separate W-efficiency metric while retaining the clean, physical-response, remaining-error and requested generator-AUC computations.

Report the clean accuracy, per-class drop, NLL, physical response with `P_removal`, and generator-AUC change as separate quantities. The top-level paper selection gate excludes the generator. A missing generator field must not be treated as a measured pass.

The original AUC evaluation runs the generation ODE and trains auxiliary boosted classifiers. Although it never optimizes the edited neural checkpoint, it is not a zero-training evaluation. With a fresh result directory and only the edited command requesting generator evaluation, the declared three seeds require three original and three edited quality evaluations, hence twelve class-specific auxiliary classifier fits. Reusing a cache only because its filename matches is insufficient.

This question requires much more than a small patch download. Each full test variant has a source-declared float32 payload of 110,592,000 bytes before the NPY header. The complete published scalar scorer performs 66 classification contexts per command, including original references and summary drift; the two conditions require 2,637,824 jet evaluations before any generator sampling or optional W-efficiency calls. These are static counts, not measured execution time.

## B. Run a bounded paired mechanism check

The proposed classification subset is fixed to the first 64 original test rows of each of the ten classes: 640 jets. Preserve the original published perturbation row correspondence. The generator velocity check uses its own original row interval: the first 64 rows beginning at 60,000 for W and QCD. These two populations must not be silently interchanged.

Apply the same frozen patch to the same paired inputs. Run the original classification metric functions on the separately named subset and the original generator-update calculation at its three fixed times. Across the two conditions this yields 84,480 classification jet evaluations and 4,608 generator jet evaluations, before counting actual microbatches and any failed calls. It requires no generation ODE, auxiliary classifier fitting, SAE fitting, or agent search.

This can test the proposed soft-neutral suppression mechanism and its observed clean/physical/velocity side effects on that fixed subset. It cannot reproduce the 20,480-jet gate, establish the generator AUC limit, certify universal infrared safety, or demonstrate a Hepta improvement. A subset pass is labelled only as an observed subset result under inherited numerical thresholds.

No sampling replacement, edit-size selection, seed selection, or post-result reduction of the subset is allowed. Runtime limits are deliberately not yet frozen: public input identities, permitted materialization, installed dependencies and an appropriate authorized profile must first be known.

## Exact input distinction

The full scalar score needs `jet_sets/test` and `jet_sets/test_ir`; `INPUT_REQUIREMENTS.json` lists every required logical array. The unused practice set and all training sets can be omitted. The official link-restoration script handles both practice and test folders, so a minimal test-only staging adapter would restore only the explicitly declared test links and verify the same underlying bytes.

The separate W-efficiency and generator-update scripts read `JetClass_5.h5` and `JetClass_32.h5` directly. Their 60,000-row starting interval differs from the prepared test interval 50,000–52,048. The generator AUC uses the prepared test population and does not need these two raw files.

No small public subset file is assumed to exist. The selected row bytes must be authenticated against their original source before execution. The current transfer limits must be respected; splitting a large original file into control-channel fragments is excluded.

## Mechanism and relevance to Hepta

The author's published note describes a detector inserted into existing early units, a residual flag, attention-key suppression and closed-form compensation for displaced channel variation. This is a specific program compiled into a particular architecture. Its finite attention suppression and empirical query margins do not constitute a global proof of exact input removal.

For Hepta, the useful precedent is to bind a proposed weight edit to an explicit semantic contract and then evaluate every affected consumer. A frozen head-only family cannot acquire an upstream detector merely by renaming a head update. Shared-body edits can affect a generator even when all generator parameters remain byte-identical. The present Hepta fresh negative results remain unchanged by this public-paper preparation.

## Provenance and pending evidence

Primary paper: https://arxiv.org/abs/2611.27079

Official repository: https://github.com/rbonnetguerrini/WSP-mech-interp-for-model-editing-in-particle-physics/tree/197604775ca7bc7b2474cf38025679bc38486c8d

Pinned source paths, full UTF-8 hashes and the exact artifact record appear in `SOURCE_INDEX.json`. Full original score scopes and static count formulas are in `WORK_ACCOUNTING.json`. This directory contains source-derived requirements, not a completed download manifest or experiment.

The original public metadata request was subsequently recovered from the same terminal with exit code 0. It made exactly one HTTP request and returned the complete 7,231-byte record. The original failed readbacks remain in history. The record gives `jet_sets.zip` as 2,820,861,830 bytes and `edits_agents.zip` as 7,859,276,428 bytes. Their archive checksums are MD5; individual file SHA values are in a separate 82,583-byte text that has not yet been fetched. These archives have not been downloaded. The data record declares CC BY 4.0; this does not establish the code repository's license.
