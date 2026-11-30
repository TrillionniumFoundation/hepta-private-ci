# A dead fuel-return unit and one fixed bias edit

This derivation uses the original failing `wsp_step2.json` policy, fixed before the new candidate's whole-network verification. It is a separate assistant-derived candidate, not the author's later replacement policy and not a new measurement of the published action-dataset accuracy.

The eight relevant first-layer units are rectified ramps of x, y, fuel and passenger. On integer x in 0 through 4,

    ReLU(x) - 2 ReLU(x-1) + ReLU(x-2) = I[x=1].

On integer y in 0 through 4 and fuel in 0 through 10,

    -ReLU(y-1) + ReLU(y-2) = -I[y>=2],
     ReLU(fuel-8) - ReLU(fuel-7) = -I[fuel>=8].

For binary passenger, ReLU(1-passenger)=1-passenger. Substituting all nonzero incoming coefficients of second-hidden-layer unit 26 and its original bias -2 therefore gives

    z = I[x=1] - I[y>=2] - I[fuel>=8] - passenger - 1.

The largest possible z is zero. This unit is identically inactive over the full declared input domain, including combinations not encountered on the saved trajectory. All other input features have exact zero coefficients on these paths, so the 550 relevant combinations exhaust its dependence. Its only nonzero output connection is weight 10 to NORTH.

Changing only this bias from -2 to -1 gives

    ReLU(z+1) = I[x=1 AND y<=1 AND fuel<=7 AND passenger=0].

There are sixteen active combinations in the relevant domain. This reconstructs a precise gate for an empty low-fuel vehicle approaching the station at (1,2). The geometric interpretation motivates the candidate; the eventual property probability still requires verification of the complete induced graph.

The retained failing graph contains sixteen critical states with done=0, jobs_done=1, passenger=0, fuel=6, x=1, y=0. Their other destination/location variables differ, but their complete original logits are [0,0,0,0,0,10], in action order DROP, EAST, NORTH, PICK_UP, SOUTH, WEST. At these states I[x=1]=1, the subtracted y/fuel indicators and passenger are zero, and the original gate preactivation z equals zero. Increasing its bias by delta therefore adds exactly 10 ReLU(delta) to NORTH in real arithmetic.

A delta below one leaves NORTH below WEST's ten; delta exactly one creates a tie, won by NORTH because index 2 precedes index 5. The fixed edit delta=1 is therefore the minimum positive real bias increase in this one-coordinate family that changes this particular decision. No claim of global minimality across other weights, arbitrary F32 rounding paths, or all network representations follows. The frozen stored integer candidate receives its own complete binary32 exactness certificate before policy verification.

Decreasing this bias instead, to -3, keeps every preactivation nonpositive. That negative control is provably functionally identical on the complete legal domain and needs no additional model replay. It is a proof-only control and must not be counted as an executed ablation.

With the upstream features fixed and the conventional zero derivative of ReLU at zero, this dead unit has zero incoming data-loss gradients. This observation explains why direct circuit repair can be useful in this specific local configuration; it does not establish that full-network training, upstream motion, regularization or another optimizer could never repair the policy.

The original network has 1,606 F32 words in layer order, weights followed by biases within each layer. The selected bias is flat word 1,402, byte offset 5,608. Its exact little-endian word changes from `000000c0` to `000080bf`. The verifier must consume the entire stored candidate, preserve all other words, certify ordinary binary32 computation using the unchanged exact-bound checker, and enumerate every positive-probability reachable state. On normal completion or a caught verification failure, the inverse must restore all 1,606 words. A killed process cannot execute a Python finally block; any missing terminal rollback receipt prevents acceptance, and the author input file remains untouched. None of these public-case obligations establishes a Hepta model improvement or a training-quality comparison.
