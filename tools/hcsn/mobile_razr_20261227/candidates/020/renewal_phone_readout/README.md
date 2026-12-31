# HCSN renewal stem: historical phone adapter and direct readout editing

This source set records two completed HOST experiments. It is a research candidate, with no change to the installed Android policy.

| Component | Executed scope | Result |
| --- | --- | --- |
| Typed adapter | Two whole historical episodes, 74 original files, 16 candidate vectors and 7 verified positive facts | 101 checks, including 61 refusal controls |
| Separate phone readout | Frozen F64 stem replay, 5 positive action coordinates, 618 explicitly protected coordinates and 21 unknown coordinates | Actual Java/F32 target residual 4.664244990237876e-9; protection delta 1.078050332684044e-8 |
| Readout qualification | Solver, original evidence joins, complete state/clock preservation and actual JVM refusal cases | 102 checks, including 39 refusal controls; 12 run the JVM consumer |

Counts are per component and are not added to earlier qualifications. The fixed target and protection tolerances were both 1e-4.

The original numerical stem contains 37,380 F32 parameters and 30 F64 memory parameters, with 316 F64 state values. Its original ACT outputs retain their receipt semantics. The new, separate 28-by-71 phone head has only CLICK, SET_TEXT and FINISH support rows trained; its other 25 rows stay exactly zero. These support scores are not calibrated probabilities. The phone head has not selected a live action.

## Experiment boundaries

The only successful training episode is the retained Notes018 task. The partial JD019 task is an explicit protection episode. At the r2 freeze, independent complete successful holdout count was zero. The later NPU020 Notes task is being evaluated separately and is not included in these frozen results.

The first masked-edit experiment failed its unchanged F32 tolerance. Its failure and the change from implicit zero protection to independent target/protection/unknown masks remain documented in the r2 derivation. Unknown candidates are not failed actions, and the same episode is never split into train and holdout.

## Source and reproduction inputs

- `typed-adapter-r1/` contains the original historical verifier, typed event contracts, exporter and tests.
- `masked-readout-r2/` contains the separate readout solver, full historical F64 replay, tests and frozen public summaries.
- `reference-source/` contains the exact F64 numerical consumer and exporter dependency.
- `SOURCE-MANIFEST.json` binds every published source file to its original byte count and SHA-256.

The original runners expect the recorded project layout on the authorized HOST. Their private corpus manifest, original UI/owner text, complete raw receipts and feature/state matrices are intentionally separate from this source publication. They are required to reproduce the recorded historical qualifications; missing or changed originals must cause refusal. No SDK, signing material or process lock file is included.

This work does not establish a language foundation model, all-app generalization, App/HIA adoption of the new stem, or a GPU/NPU replay of this new phone head. Those require separate actual validation.
