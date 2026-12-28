# Predeclared autonomous orbit and phase sensitivity study

This file is written before any new ODE experiment. Old phase, pulse, moving,
contraction and training results remain frozen. There is no dataset, teacher,
task loss, parameter training, reset, runtime comparison or architecture claim.

## Fixed physical problem and source identity

Reuse `fixed_upper_phase_20261222.PhaseCell` without changing its Call/Risk
fields, extension, recovery or default physical constants. Read case 1 of the
old `fixed_upper_phase_pulse_20261222/PROBE.json`: epsilon=.1, xi=-.2,
risk weight B=Bc+.5, and its actual equilibrium-preserving input u. That old
record is only a starting-point source; its NPZ is not present here.
Reconstruct a seed from its recorded radius r as (xi+r, xi+.1*r), then
numerically find the upward x=b crossing. The new independent physical
parameters are p=(u,B,b). Boundary b is held, not a third dynamical state.

Frozen SHA256: `fixed_upper.py` 7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3;
`phase.py` 7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00;
old PROBE.json 77f85f2d8981d2200b26547143d2cbef81325aa5d780dacfd20f3f865f9f1350.

## Fixed numerical plan

1. Use physical section x=b, upward speed >1e-7. Resolve a downward crossing
   followed by the next upward crossing, so no arbitrary small-time event
   deletion can turn the initial event into a full period. DOP853, max step .1,
   full-return horizon 60, baseline rtol=3e-11/atol=1e-12, and two refinements
   3e-12/1e-13 and 3e-13/1e-14. Report all three; do not choose a best result.
2. Newton-correct the scalar return fixed point using its event-corrected
   derivative, at most 8 evaluations, residual <=1e-10, |1-P_q|>1e-5;
   reject unresolved orientation, conditioning, nonfinite quantities or return.
   Never claim a floating-point root or refinement proves an orbit exists.
3. At the tightest setting, check local return and period derivatives using
   central q differences of 1e-4 and 5e-5. Continue the fixed point in each
   independent u/B/b direction with the same two central differences, using
   its predicted section coordinate followed by the same Newton correction.
   Compare relative-to-max(1,|reference|) error against 2e-4. Preserve errors at
   both step sizes even if they are not monotone. Do not tune these steps.
4. Solve the bordered adjoint normalization Z.F=1. Independently integrate
   the adjoint and -Z.F_p over one full period. Compare its integral with the
   fixed-point period gradient and record phase periodicity/normalization.
   Refined analytic quantities and phase identities must agree within 2e-5.
5. For recovery-state kicks +/-1e-5 and +/-5e-6 at x=b, independently replay
   8 full returns. Compare finite-difference event-time derivatives at k=1,4,8
   with the exact conditional formula from the monodromy/phase covector;
   relative-to-max(1,|reference|) tolerance 2e-4. This is finite-k evidence,
   not a numerical construction of a global isochron or learned task.
6. Negative controls: omit event-time correction and compare to the same
   saved FD; reject a same-ODE grazing section state (x=b,F_x=0), a return
   horizon of 1, and nonfinite data. Report if any negative control does not
   discriminate. No parameter sweep or replacement favorable profile.

One prescribed qualification execution follows independent static review.
Save every prescribed attempt and failure, numerical tolerances, source
hashes, numerical arrays, callback/solver/root/linear-solve counters, and
wall time. Callback counts include failed calls and all seed/FD/phase/kick
replays. They are API work counts, not instruction/flop or SciPy internal
root-iteration counts. Failure leaves an aborted work record. No result
directory is overwritten; an implementation repair requires a separately
named execution and an explicit reason, with the previous attempt preserved.
