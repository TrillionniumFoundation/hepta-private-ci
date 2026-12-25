# Can a budget-sensitive NDU direction be distinguished in the entire encoder?

Follow [the fixed-risk training comparison](TOWER.md) on the **same initial**
fixed_update assets. The known all-coordinate training gain at 1/64 was
.00305992035. This is a mechanistic study on repeatedly used data. No
independent population test. No update or choice from evaluation subjects.

## Design

* Preserve the two-date 73-terminal physical feedback process. Keep root
  and subject aggregation entropic with risk 1. Under the dynamic criterion,
  at a child after refreshing head m set risk to 1+(8+price[m])/40, as
  in risk_value.py. Under the fixed criterion it remains 1. Include all
  eight training subjects in each gradient. Use the same initial logits,
  temperatures, learning support, costs and physical weights. Require
  exact replay of the original forward cut and derivative parity with
  the separately differentiated suffix under each objective.
* Compute both full gradients on the original E64 and Hepta parameters.
  Use double precision for norms, inner products and projections on the
  stored gradients. Compare their unit directions, not their raw scale.
  Report both shared and orthogonal contributions by parameter family.
  Check finite-step error by comparing the local prediction
  with actual revaluation. Do not interpret a small direction as evidence
  that a parameter never matters.
* Radius 1/64, all weights. Include zero, the earlier fixed direction F,
  the budget direction B and, when the perpendicular norm exceeds
  1e-10 of the full norm, the direction R maximizing first-order budget
  gain subject to **zero** first-order change of the fixed criterion.
  Single common projection on the complete model, never per tensor.
  Preserve the Hepta box. Record actual motion, clamps, slopes and bitwise
  agreement with the original fixed step. Keep all directions, including
  harmful ones. This is a first-order equality constraint. Do not assume
  the finite movement preserves the fixed value.
* Evaluate soft fixed, soft budget, integer fixed, integer budget and
  direct delivery. Use the same discrete law and hard numerical feedback
  as the old experiment. All scores include the original fees. Separate
  comparison at fixed weights from comparison at fixed scoring.
  Include a root-by-root paired omission range for the policy scores,
  and report mean and CE. Freeze training records before scoring the
  other eight people in a fresh process. Do not export tensors, per-case
  details, private sources or media. No provider receives model files.
  No model selection or change to the running system.
