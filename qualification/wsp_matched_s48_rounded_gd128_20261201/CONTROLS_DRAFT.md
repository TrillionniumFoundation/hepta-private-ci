# Planned new controls; not executed or qualified

Exactly two public control methods are proposed. No original control is
rerun, and no original A, p, c, lambda or model is used. This file schedules
nothing; test implementation and a once-only owner require review.

1. Use row [1,0], parent(1,0), anchor(0,1/8), INNER RHS1/4. All these
   supplied values are finite binary64. Hand arithmetic gives Lbar=1,
   eta=1, c=1/4+7*2^-54+2^-1075. Every iterate from1 through128 is
   exactly(1/4+7*2^-54,1/8); its selected residual is -2^-1075 and final
   exact selected loss is2^-2151. Final Q is(5/4+2*2^-52,1/8).
   This checks exact target retention, iterate versus final rounding,
   the unchanged null-space coordinate and128 recorded updates.
   Adding omitted row [0,1] with INNER RHS1/8+2^-55 rejects that same
   selected endpoint by exact slack -2^-55; this is not infeasibility.

2. A public diagonal selected matrix diag(1,2) has Lbar=5. Its downward
   binary64 rate must be0x3fc9999999999999, not the nearest word ending...9a.
   A cooperative failure after the first complete step must retain that
   whole step, the attempted/current phase and work prefix, and return
   no successful component. The same fixture can exercise a lowered
   arithmetic limit without changing the original5M ceiling. No new
   schedule, convergence threshold, alternate rate or quality test is added.

These controls do not prove convergence of the original128-step run,
source-envelope validity, private workload timing, or neural-model benefit.
