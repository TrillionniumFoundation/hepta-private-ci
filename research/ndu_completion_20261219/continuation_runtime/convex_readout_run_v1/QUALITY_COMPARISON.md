# Frozen convex-readout result comparison

All 12 fit arms and 3 controls retained. Evaluation is 8 fixed, historically inspected packets; no new-population claim. Quality columns use existing byte/pixel/sample criteria, not semantic validators. All evaluation exact captions remain 0/8.

| Arm | Text | Image | Audio | Video | Joint CE | Train exact | Eval exact |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| centered_direct_mse | 0.499561110 | 0.939158499 | 0.999585752 | 0.939696332 | 0.659399854 | 8/8 | 0/8 |
| centered_direct_ndu | 0.450970638 | 0.934855907 | 0.999590050 | 0.935204309 | 0.632343598 | 8/8 | 0/8 |
| centered_residual_mse | 0.706457616 | 0.982602898 | 0.999732390 | 0.969296623 | 0.808192833 | 6/8 | 0/8 |
| centered_residual_ndu | 0.706457616 | 0.981702174 | 0.999735401 | 0.967155344 | 0.807826095 | 8/8 | 0/8 |
| constant_direct_mse | 0.333576954 | 0.942104385 | 0.999579363 | 0.942850109 | 0.564326901 | 0/8 | 0/8 |
| constant_direct_ndu | 0.310311280 | 0.938950376 | 0.999585074 | 0.939597978 | 0.551051676 | 0/8 | 0/8 |
| constant_p_gray127_silence | 0.064124925 | 0.918080169 | 0.999594256 | 0.917899012 | 0.394460986 | 0/8 | 0/8 |
| constant_residual_mse | 0.665010124 | 0.983287259 | 0.999727713 | 0.970875231 | 0.783559733 | 0/8 | 0/8 |
| constant_residual_ndu | 0.665010124 | 0.982801196 | 0.999731814 | 0.969239482 | 0.783308183 | 0/8 | 0/8 |
| input_copy | 0.594615139 | 0.977842366 | 0.999738526 | 0.958005480 | 0.738422001 | 0/8 | 0/8 |
| raw_direct_mse | 0.375024447 | 0.941912528 | 0.999580085 | 0.942635609 | 0.588070377 | 0/8 | 0/8 |
| raw_direct_ndu | 0.419978726 | 0.938671697 | 0.999585529 | 0.939299423 | 0.612119932 | 2/8 | 0/8 |
| raw_residual_mse | 0.671260124 | 0.983244753 | 0.999728229 | 0.970765970 | 0.787668064 | 0/8 | 0/8 |
| raw_residual_ndu | 0.688688008 | 0.982727132 | 0.999732159 | 0.969073088 | 0.797733736 | 3/8 | 0/8 |
| wrong_input_cycle | 0.195967903 | 0.896379520 | 0.999450633 | 0.900794660 | 0.471033075 | 0/8 | 0/8 |

The six NDU arms met the fixed floating primal-dual tolerance 1e-7. These gaps concern the fixed quadratic readout objective. They do not certify the discrete decoded media objective or semantic quality. The MSE arms report their gap under the NDU surrogate for comparison; this is not the MSE optimality gap.

| NDU arm | Iterations | Floating gap | Training surrogate primal |
| --- | ---: | ---: | ---: |
| centered_direct_ndu | 101 | 5.65648002e-08 | 0.101306137025 |
| centered_residual_ndu | 176 | 9.48015029e-08 | 0.0546627129635 |
| constant_direct_ndu | 5 | 4.91817692e-08 | 0.251970243915 |
| constant_residual_ndu | 12 | 3.0616816e-10 | 0.123553344899 |
| raw_direct_ndu | 5 | 8.31687406e-08 | 0.217982715574 |
| raw_residual_ndu | 16 | 5.36945072e-11 | 0.107700516308 |
