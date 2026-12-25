# Functional KL floor solver v1

Independent complete fixed-feature solver for metric energy plus fixed
nonnegative forward KL, hard linear protection, and a whole-path probability
floor. The old V2 solver is neither imported nor modified.

    from joint_solver import solve_functional_kl_floor
    update, report = solve_functional_kl_floor(
        hidden=H, logits=Z_target, targets=y, writable=S,
        calibration_features=R, calibration_logits=Z_calibration,
        protection=P, metric=Q, kappa=1.0, rho=0.95,
    )

The update has original shape (H.shape[1], len(S)). Rejection returns None and
the complete report. Keyword options are SolverOptions fields; an options
object is also accepted, but cannot be mixed with overrides. Retained rejected
candidates are audit evidence and must never be installed.

MATHEMATICS.md and PROTOCOL.json specify the baseline, acceptance gates,
numerical qualifications, fixed tests and limits. functional_kl.py is an exact
copy of the independently reviewed kernel.

This source is submitted before the first synthetic execution. After root
publishes the freeze, execute once with the published commit and exact freeze:

    python execute_registered_synthetic.py \
      --output /absolute/new/output/directory \
      --source-commit PUBLISHED_COMMIT \
      --expected-freeze-sha256 FREEZE_SHA256

The wrapper creates the output directory exclusively, checks every bound source
and the exact runtime, and preserves outputs and failures. No actual model,
previous development arrays, cloud jobs, distributed owners or HIA are used.
