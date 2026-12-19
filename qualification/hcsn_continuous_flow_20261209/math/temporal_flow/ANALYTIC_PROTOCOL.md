# Reusable constants and analytic history derivatives

Keep the streaming primal and complete event history. Batch the O(n) pure time and current-site coefficient derivatives using complex-step formulas. For the O(n^2) path-dependent part derive explicit heat-kernel derivatives and reflected free moment derivatives. Use the same initial law, switching-time correction and causal controller. Recompute local derivative rows from these cached one-dimensional arrays. No low-rank or historical truncation.

Check d=.16 and .166 with all 56 directional differences in each of the two evaluation modes at n=40 using the original history gates including exact causal prefixes. Compare each local derivative block to knot_v2 at n=40. Test combined JVP/VJP on arbitrary feedback trajectories for n=40,160,320 with both delays. Require 1e-8 scaled block and derivative agreements and 1e-8 tangent/adjoint pairing. Check one additional perturbed physical model at 80 steps with unequal positive initial masses. Record retained NumPy bytes and require a storage ratio under 5 for a 4x length increase.

For d=.16 benchmark the total initialization plus one complete reverse sweep on 40,160 and 320 steps for the stored-tape and analytic streaming versions. Measure three pairs in alternating order after a warmup, single-thread. Cap longer runs at 320 to limit the reference's memory footprint. Report medians and raw samples. There is no required speedup. These are scalar trajectory derivative timings, not end-to-end training or GPU timings.

