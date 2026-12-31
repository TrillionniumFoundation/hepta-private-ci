# High-hazard diagnosis V25

This directory records a structural analysis of the fixed R4 high-hazard task and its bounded exact arithmetic check. The full Chinese note is HCSN_High_Hazard_Structural_Diagnosis_20261229_a053_ZH.md.

The source law p=0.8, h=0.25 makes the last observation Bayes-optimal for the current hidden state. The proof covers arbitrary history length under the stated stochastic model. The finite check covers 24,570 binary prefixes across three profiles and retains a lower-hazard counterexample. Both original R4 task rejections remain unchanged.

The actual check exited 0 in 0.4532743580020906 seconds (program time). It generated no seeds, imported no repository module, called no neuron forward, edited no field and adopted no model. Its finite prefix enumeration is not a new Hepta quality panel.

For an independent rerun, use a fresh directory containing high_hazard_exact_check.py, SOURCE_PIN_RECONCILIATION.json and the ten files listed in that source pin document; then run the checker with Python on a Linux CPU. The checker deliberately refuses to overwrite an existing EXACT_CHECK_RESULT.json or EXACT_CHECK_FAILURE.json. The retained result here is the original execution, not the rerun destination. Only the checker is an execution entry; the prefixed R2/R4 source copies are read-only provenance inputs.

FROZEN_EXACT_CHECK_PLAN.json records the pre-execution plan. EXACT_CHECK_EXECUTION_RECEIPT.original.json and EXACT_CHECK_RESULT.json record the subsequent actual outcome. BUNDLE_MANIFEST.json pins the full original 20-member Library evidence bundle (including its own unlisted manifest); original ZIP SHA256 is bc378002adf64883b9442c4c48329a574b84adfbf4240964f912d0cd7b5d6703.

The accompanying current audit is in research/trillionnium_chain_audit_20261229_a053/v24_current_audit. Its 31 original closure conditions are unchanged. Publication does not complete production consensus, ordinary adoption/settlement, independent operators or sustained RSI.

