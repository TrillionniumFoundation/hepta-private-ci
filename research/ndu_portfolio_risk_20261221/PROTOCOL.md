# Frozen conditional-risk reanalysis protocol

Written before inspecting any positive-risk results in this round.

- Source reference: research/ndu-completion-control-20261219-ec2b at 48d0160fee7c567fb0593591873050caa9832ff7.
- Input: the existing joint_low_cost_evaluation_run_20261221 export; all 18 model/policy exports, seeds 1103, 2207, 3301, all 359 development inputs.
- The 18 exports are not 18 independent trained models: there are 12 fitted arms and 6 initial-policy exports.
- Target file SHA-256: dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942.
- Risk-aversion grid: 0, 1, 5, 20, fixed for every policy. Utility is conditional on each observed input, then averaged across inputs.
- Reward: original quality G minus 0.000005 times original leaf MAC accounting. Do not add actor costs twice.
- Evaluate stochastic and greedy actors where exported; static policies retain their fixed execution law. Generator token distributions are unchanged.
- Check independently implemented nested recursion against the complete flat trajectory law, including every input and every risk level.
- Check gamma=0 against frozen affine scores when available. Reject malformed probability laws, identity mismatches and altered source artifacts.
- No training, policy selection, new rollout, target-fed controller, newly held-out validation, external generalization, runtime acceleration or HIA deployment is implied by this reanalysis.
- Report every arm and risk level, including adverse changes. Report paired differences by seed; do not treat three evaluations of the same development input as independent evidence.
- The exponential OCE tests qualify a population identity and a selected-path estimator, not convergence of a neural critic or global optimality of joint training.
