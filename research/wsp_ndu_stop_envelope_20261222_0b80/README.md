# Exact NDU comparison with root STOP

The [Chinese report](publication/REPORT_ZH.md) explains a missing comparator in an earlier pairwise audit. Across six saved world/law groups, the fixed-C terminal candidate, E6 and R3 have empty possible-optimal regions for every nonnegative risk-aversion parameter. C together with root STOP strictly dominates each one within this finite research policy family.

This is not a new neural checkpoint. C is a structural checkpoint-table planner and the candidate is a terminal-control policy. Their planning and deployment costs are not priced by the saved task utility. No production model was changed.

## Files and execution history

- `source/envelope.py` implements exact outer/inner affine-utility regions and C/STOP witnesses; `source/qualification.py` provides an independent breakpoint/corner reference.
- `source/run_once_v1.py` is the preserved original runner. Its schema count check failed after completing qualification and before actual family evaluation.
- `source/run_once_v2.py` corrects 48 lower/upper loss envelopes versus 24 model records and reuses the completed qualification. Both exact frozen protocols and original execution results are retained under `history/v1` and `completed/v2`.
- `inputs/POOLED_BOUNDS.json` and `inputs/END.json` are the unchanged saved aggregate inputs. No model parameters, raw token inputs or per-state private arrays are included.
- `completed/v2/RESULT.json` retains all rational regions, inequalities and strict margins. `publication/REGIONS_30.csv` contains all 30 policy/group rows.
- The peer review binds root STOP to the original task source. Its zero reward applies at the zero-fee root, not to a later stopping action.

For functional reproduction, place the two core modules in the same new directory and call `qualification.qualify()` from that directory. This produces a new qualification run; it is not the original receipt. To reproduce the saved-bound analysis, assemble `envelope.py`, `qualification.py`, `MATHEMATICS_ZH.md` and the v2 runner renamed `run_once.py` in a fresh directory, copy the input files and the preserved 316-byte v1 qualification, then prepare a new protocol with their current absolute paths and byte identities. The original frozen protocol records its original workspace paths and must remain unchanged. Include the pinned original `joint_task.py` and peer review at the declared proof paths, or explicitly declare a different reviewed source contract. Do not reinterpret the absolute-path receipt as a portable executable manifest without this preparation.

The original mathematical core and 625/64/10 qualification are independent of any neural framework. The reported complete analysis has zero new model, PMF, DP, LP, gradient or world-generation calls. All worlds had already been exposed before this analysis.
