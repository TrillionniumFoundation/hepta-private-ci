# Independent pre-execution review: direct controller and gain editing

The root reviewer read qp.py, oracle_qp.py, the full qualify.py, PROTOCOL.md and ROSTER.json. The independent HX theory reviewer checked THEORY.md, feedback.py, oracle_physical.py and the physical error checks. Both static reviews preceded any candidate/reference execution. No numerical model, fit or root was run during review.

## Decision

Approve the specified first qualification. No source repair or gate relaxation was required. This approval is not an experimental result.

## QP findings

Schur elimination includes both gain ridge terms and regularizes the bias column. One Cholesky factorization and shared triangular solves correctly recover w(u). The unconstrained point plus three closed-edge minima cover the triangle; endpoint duplicates remain. Full original objectives determine selection. Exact-rational feasibility and exact cap subtraction prevent tolerance-based admission of outside binary points. Finite raw logits and independent roundtrips are separately checked.

The 80/110-digit reference independently forms the full joint KKT systems from exact binary inputs. Empty, three single and three paired active sets are complete. Candidate feasibility, oracle primal/dual signs, stationarity, complementarity, parameters and objective are checked. Oracle duals used to inspect the candidate are independent. The seven geometry active sets follow from the registered diagonal gain Hessian with strict margins; positive ridge handles the eighth rank-deficient H. These are numerical comparisons, not interval proofs.

## Physical findings

Actual edited calls evaluate the frozen HX cell at the current K, never the target substitute. Final analytical bounds are independently checked on the padded domain. Actual binary gains and sigmoid constants determine outward q_safe; sampled slopes do not replace it. No contraction of the floating G_num is assumed.

For K_eff=K_MP(c_ret), the exact-model residual includes eps_ret+eps_forward+r_fp. The target term includes L_kappa*(|e_design|+|delta_e|), retaining inverse/pricing/logit/design/gain errors. K_eff has eps_ret coefficient one; the direct K_hat argument has coefficient q_safe, so common coefficient one is conservative. The physical error adds complete boundary materialization. Individual discrepancy gates prevent oversized budgets masking a bad solve. Independent true roots use the original padded bracket and actual binary constants, with their own residual/(1-q_safe); all target/returned/effective/reference states must satisfy domain and active-margin checks.

## Evidence and interpretation

All 8 geometry cases, 4 edits and 24 fixed points are mandatory. Exceptions are retained failed checks; results are create-only, numerical imports follow source checks, and every candidate/reference/error/timing remains. Zero backward is source/import based, not zero computation or a paired speed benchmark. Positive ridge may retain target error. Unique regularized optimality is not identifiability. Internal targets do not establish task-label learning, retention, full-physical editing, arbitrary temporal coupling or multimodal scaling.

## Source identities at approval

```json
{
  "approved_before_first_candidate_execution": true,
  "review_completed_utc": "2026-12-10T06:23:57.248243+00:00",
  "files": [
    {
      "path": "hx_direct_gain_edit/PROTOCOL.md",
      "bytes": 14045,
      "sha256": "2cab000ac365119b79a27828eb586a6724f8a62700a2e1ae7b3f586444a24024"
    },
    {
      "path": "hx_direct_gain_edit/README.md",
      "bytes": 1168,
      "sha256": "d1351193211c3cfc60512becfad220a358d520dbe0678c5539dfe59175018968"
    },
    {
      "path": "hx_direct_gain_edit/ROSTER.json",
      "bytes": 2675,
      "sha256": "a82f8a0f8f2fc01216cb93af81f8852e1707988b98b555120035c663832210b7"
    },
    {
      "path": "hx_direct_gain_edit/THEORY.md",
      "bytes": 5196,
      "sha256": "5228fe0fe2202140b4363dde785691f9b275edc7faacab13880b90e195187b15"
    },
    {
      "path": "hx_direct_gain_edit/qp.py",
      "bytes": 10314,
      "sha256": "16285780b766eefe00538310ef4685670ad3f82ac04b0df3677a5b1d3b4c9ac0"
    },
    {
      "path": "hx_direct_gain_edit/oracle_qp.py",
      "bytes": 5830,
      "sha256": "3cf9c2a0f2e965ec75c9702036e88b28cc0559b2c232493f48e1cee6ee857b07"
    },
    {
      "path": "hx_direct_gain_edit/feedback.py",
      "bytes": 12152,
      "sha256": "ac52f950a91630ba722a6770ea945c9adc9101e74d15569209b546445cc65800"
    },
    {
      "path": "hx_direct_gain_edit/oracle_physical.py",
      "bytes": 7341,
      "sha256": "abe833e68a7a00ff88214a851561bea79859dc50308c42a4fc46dbd4940ef780"
    },
    {
      "path": "hx_direct_gain_edit/qualify.py",
      "bytes": 33587,
      "sha256": "949add5447fd18ecb2a5765b9e91e1dc8f00810c2b6b1458781efce0cb22995b"
    },
    {
      "path": "hx_direct_gain_edit/__init__.py",
      "bytes": 77,
      "sha256": "d7442bc5e5b5ee98a89a07b4aac61fe8f6fc3926879c528f5a84dbfd02045e9b"
    }
  ],
  "new_numerical_evaluations": 0
}
```
