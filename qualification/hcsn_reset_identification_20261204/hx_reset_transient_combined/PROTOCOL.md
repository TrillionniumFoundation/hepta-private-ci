# One additional combined refinement after the preserved component checks

Date: 2026-12-04, America/New_York. Freeze this file and the source/input hashes before running. The earlier transient protocols, results, acceptance decisions, and learned weights remain unchanged.

Observed reason: the previous refinement had separate maximum count changes of .987407% in time and .676856% in space. Its simultaneous primary-to-reference change at the rare t=1 endpoint was 1.66985%. Passing the separate <1% checks therefore did not establish a <1% combined successive-mesh change.

This single additional run evaluates only that observed numerical question. It does not refit weights, generate new observations, rerun statistical model selection, or claim a continuous-solution error certificate.

## Fixed input and new mesh

Reuse every archived model parameter and all five weight vectors from `hx_reset_transient/refinement_arrays.npz`. The coarse side is its already computed reference:1040 points/top1.3, dt=.0003125. Do not recompute it or replace its numbers.

Run exactly one additional mesh:2080 points/top1.3, dt=.00015625. Deterministic h=.05 is exactly320 numerical steps. Use the same prior conservative banded operator and hard-delay queue, same x=.40 initialization, same active/refractory projection, and same four observation times1,3,6,12. The compact generator builder and original-price source remain unchanged.

## Frozen target and reporting

For each of the five weights, at t=1 compute

`abs(E[N]_1040 - E[N]_2080) / E[N]_2080`.

The single combined-refinement target is that the maximum over weights is <=.01. Record the analogous differences at the other three fixed times, projected joint-state TV, and instantaneous price differences. Retain both coarse and fine values, positivity, and total-mass errors. Main probability gates remain mass error <1e-9 and minimum mass>=-1e-13. No output normalization is allowed.

If the count target fails, keep the failure and stop optional refinement. If it passes, state only that this successive *combined* refinement difference passes. Do not retroactively pass the earlier primary run, claim a rigorous continuum error bound, or infer new learning/biological performance.

Archive the new checkpoints, small numerical report, code, and input/source hashes. The long event sequence is unnecessary for this focused comparison; earlier independent renewal checks already validated the unchanged propagation algorithm. No further mesh stage is authorized by this protocol.
