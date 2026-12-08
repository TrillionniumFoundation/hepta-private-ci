# Repair the two-world NDU retention counterexamples with 11 Q-word changes

This archive records a completed, deliberately narrow repair experiment. The preceding combined B/Q edit improved the two exposed root states but failed clipped cost-only NDU retention in 10 counterfactual contexts belonging to OOD states 46 and 67. They are retained as negative controls, even though four evaluated policies did not reach them from the initial root.

The new guarded backward construction retains a proposed action only when its advantage is certified nonnegative for both linear value and every cumulative-cost NDU context at that state. Otherwise it selects the B49 baseline action. It uses one action per native state, not a policy with access to an unavailable cumulative-cost input. An inductive proof establishes the finite action map's safety under the fixed input-law bands. A single affine Q-head LP then realizes that map in the existing checkpoint.

## Result

| Item | Observed result |
|---|---|
| Original states | 442 IID + 350 OOD; 792/792 linear noninferiority |
| Augmented cost contexts | 3,010 IID + 2,209 OOD; 5,219/5,219 NDU noninferiority |
| Proposal fallback | Exactly OOD states 46 and 67 |
| Existing negative controls | All 10 previous NDU failures retained and reproduced |
| Q words changed from preceding combined proposal | 11 |
| Exact L1 / infinity displacement | 0.08512871924524282 / 0.02741448866418693 |
| Final action margin | All 651 constraints pass at 2^-20 |
| Internal doubled margin | 19 small violations retained; no exact 2^-19 feasibility claim |
| LP / complete primary execution | 0.107357 s / 2.386944 s |
| Independent exact reconstruction | 2.347240 s; all records identical |
| Actual native qualification | 39 checks; 2 × 792 rows; 0.431567 s |
| Owner action | Candidate accepted, read back, then original 419,464 bytes restored |

The two root value intervals are exactly unchanged from the preceding proposal in the primary and independent rational calculations. Relative to B49, the linear root improvements are approximately +0.0092698380 IID and +0.4531950681 OOD; cost-only clipped NDU improvements are +0.0063831910 and +0.4874005907. Exact bounds remain in the result files.

There are 55 Q changes relative to B49 and 67 total changed network words relative to the historically derived d64 input. The d64 input is not the true training-final checkpoint; its lineage correction is documented in PR 8007. The old B/Q compilation and ablations are in PR 8010, the original cost-only NDU domain and native path audit in PR 8012.

## Why this does not establish general improvement

This is an exposed two-scenario repair, not held-out evaluation. The fixed reference-law study subsequently found that the original eight-model pool's combined edit regressed on 64 new schedules: paired mean differences against the true training-final model were approximately -0.190416 IID and -0.101013 OOD. Those observations are preserved separately; the 11-word successor was not added retrospectively to that pool. This archive makes no claim that its local repair resolves schedule generalization, learns better market representations, or outperforms matched gradient training on unseen data.

The native owner here certifies the existing linear fixed-cohort objective. The cost-only NDU result is a separately proved and independently checked certificate linked to actual native actions and unchanged native state/fee/posterior words. It is not a native general-NDU owner implementation. Unit discount, cost-only accumulation, per-edge round-to-nearest/ties-even Q32 conversion and clipping to [-1,1] define this research contract. No production market-law, monetary compute-cost, general-discount or global-optimality claim is made. Declared edit cost zero is not a claim that compute is free.

## Independent checks and native evidence

The independent auditor imports neither the primary repair, prior NDU evaluator, Q compiler nor NumPy/SciPy/Torch. It bit-decodes F64 into rational values, independently rounds Q32 fees, reconstructs the complete legal-context closure, and optimizes branch expectations by enumerating all simplex-box vertices. This differs from the producer's greedy probability allocation. Every decision, failure reason, value and difference interval matches exactly. The actual serialized Q words, all 651 action inequalities, 295 budget/epigraph rows, protected words and both displacement norms are separately checked.

The original native launch failed before a model or owner call because its old reader path no longer existed. The failure is included. A locked, offline release rebuild from the same pinned 11 source files, lockfile and Rust toolchain produced the byte-identical 736,784-byte binary with SHA-256 `449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751`. The successor plan changes only the reader location and explicitly records the failed attempt and rebuild. Its model and target bytes are unchanged.

The native archive contains complete requests and responses, owner receipt and transcript, exact source/candidate/inverse safetensors, plans, failure, rebuild receipt and logs. `NDU_NATIVE_BINDING.json` records all 792 graph, fee and posterior comparisons and repaired action matches. The unchanged graph identity permits reuse of the previous native audit of all 2,661 legal path signatures, 12,996 Q32 words and 10,332 fee conversions. This reuse is explicit; those native paths were not counted as newly executed work.

## Archive use

Run `python verify_archive.py` for byte integrity, retained claim checks and full native archive integrity. It does not rerun the private-input scientific experiment. The primary and independent replay sources, complete target/constraint artifacts, original plans and execution receipts are included. Their pinned upstream inputs remain in the preceding private qualification evidence; hashes alone do not reproduce those inputs.

Candidate SHA-256: `78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695`.

Primary result SHA-256: `a81af0324574ec1e7eef6977903f5413074cbe3c67d0dd9d1ac0f850a972ba97`.

Independent result SHA-256: `a8596e88b31dd369be36264ed407c9dfd4b9911725dcec26909aa4e9837e05a5`.

Native result SHA-256: `fa32a29d367fecabb9f91e0e7ec4a6b7c47421c16f832710e8cb6015483a2f4b`.

Full native archive SHA-256: `6c9f2d29f085e7f00918271f00a62feb7d6431fd7ee6ff0f9bd664a755e9adb0`.

No serving pointer, live trainer, broker order, or risk hold was changed. Repository CI remains a separate gate.
