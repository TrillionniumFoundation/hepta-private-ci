# Local deadline protocol: independent input/representation review

## Scope and identities

Read-only review of prepare_tasks.py, PROTOCOL.md, TASK_INPUTS.json and RUBRIC_AND_FEATURES_NOT_TEACHER_INPUT.json. Independent integer arithmetic parsed the existing sixteen requests and compared all expected fourteen-coordinate vectors; it did not import or run prepare_tasks.py, execute Rust/native preparation, generate a teacher response, fit, or run a network. Native admission and the original frozen learner remain separate gates.

Reviewed SHA256 identities:

- prepare_tasks.py: cecc7ccd78795dad79ad018454837d6e81b8d382b01a1c5bcab36ebde9a04b86
- PROTOCOL.md: 98345b5e1c70d50966b7c408361fbc3b9b4df8702589cfcb8daff9323e3e4320
- TASK_INPUTS.json: 546eed1673fbe5db2114c7dcea96dd6a890dc1c7186421a3df8dec262932bf98
- RUBRIC_AND_FEATURES_NOT_TEACHER_INPUT.json: 9d019c1f51614cf245823291b7e154ab573615134198ee28b98c93a0260062cf

Actual encoder reference: calibrated_cell_activation.rs Git blob a14577cddc62166f09b4909166c545629edf9761, SHA256 5cae6b9e4d9f59471d5a01f0ccfe814c2e42d208b30fe675b89640b35a4f0a7c.
Wire reference: predecision_input_wire.rs Git blob 2b424488ff7cc27403d6728b64eae1ad532824cc.
Preparation reference: operator_runtime_config.rs Git blob ab6b572a607f33f696c6978c880a384c5ee414c8.

## Exact numeric projection

Let Q=2^24 and d=deadline_tick−1000. Stored utilities are exact signed Q32 values d·2^28 and −d·2^28; the admitted normalization interval is [−4,4]. The encoder's nearest/ties-up integer formula therefore gives exactly

x_allow,utility = Q/2 + d·Q/128,
x_refuse,utility = Q/2 − d·Q/128.

Q/128=131072 is an integer. Hence none of these sixteen utility coordinates incurs Q24 rounding error. The fixed probabilities 0, 1/2 and 1 also convert exactly. All fourteen coordinates are in [0,Q]; the nonconstant utility coordinates are in [6422528,10354688] for |d|≤15.

All sixteen stored expected projections matched the independent application of the actual Rust formulas. The sixteen projected vectors are distinct; splits are eight/eight with four positive and four negative d each. Request/context hashes, canonical compact JSON, candidate ordering and candidate-set/order commitments were internally consistent. Profile/policy/objective/OOD fields agree, assignment is deterministic, completeness is exactly two/no omissions, and the declared sequence interval covers 1 through 16.

This is static stored-input consistency, not a claim that a native parser, live owner, lease or provider already accepted the batch.

## The effective learning problem has one changing coordinate

Twelve coordinates are constant and the two utilities sum to Q. Consequently every input is x(d)=a+d·b. The affine variation has dimension one, and the augmented linear design has rank exactly two for these distinct d values. No numerical SVD or fit is required to prove this rank.

A simple representability witness in real Q24 units is

p_allow = 1/2 + 2(x_allow,utility/Q − x_refuse,utility/Q)
        = 1/2 + d/32,
p_refuse = 1 − p_allow.

For the complete frozen support |d|≤15, both scores lie in [1/32,31/32], and their strict argmax equals the authored rule exactly because d is nonzero. The nonzero utility coefficients are ±2, with bias 1/2; all dyadic calculations here have exact integer Q24 representations. This is a mathematical witness that the available feature class can express the rule. It was not written to an artifact, supplied to the learner, used to replace a teacher label, or substituted for the original ridge/retention procedure. It does not establish that the actual single fit will yield these weights or be accepted.

The witness also explains the experiment's scope. The host already computes the signed sufficient statistic whose sign determines the authored answer. A direct comparison solves the rule. Even perfect teacher and Cell accuracy cannot distinguish the teacher reading the deadline text from the teacher following the explicitly supplied utility ordering.

## What this encoder can and cannot learn

For a fixed admitted profile, the deployed Cell receives the fourteen numeric coordinates. It does not receive task_context, the original text, tokens, tool arguments, semantic embeddings or the request digest as additional learned input. The digest preserves identity/provenance; it does not supply semantic coordinates to this head.

If two task contexts have the same admitted numeric vector but require opposite actions, every deterministic deployed function of that vector makes the same prediction for both. Equal mass on that pair gives at least 1/2 conditional classification error; if the pair occupies probability mass m, its global risk contribution is at least m/2. More data or a closed-form optimizer cannot remove missing information. Existing Q32→Q24 alias counterexamples remain valid outside this deliberately separated finite support.

This batch can qualify actual private teacher choice → immediate Memory reception → original strict feature learner → candidate readback, conditional on the separately tested host/provider path and its authority gates. It cannot prove general text-agent imitation, arbitrary decision equivalence, cross-provider transfer, nontrivial utility, a new foundation model or spontaneous circuit emergence.

## Protocol assessment

No blocking numeric or split inconsistency was found. The protocol accurately declares engineered sufficient statistics, separates authored rubric from actual teacher labels, retains errors/refusals, and treats retention as an acceptance set rather than unseen future generalization. Its uncalibrated confidence/OOD fields and worst-bound support fields are explicit authored descriptions, not empirical measurements.

Keep the exact frozen batch, original single fit, constraints and failures. Do not use this review's symbolic witness to alter the solver or candidate. Provider lifecycle compatibility, precise local output limits, sixteen native preparation/readback comparisons, actual costs, teacher labels and fit/retention outcomes still require their originally declared qualification. No new generation or fit was performed by this review.
