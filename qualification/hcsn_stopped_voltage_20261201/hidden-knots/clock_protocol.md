# Independent iteration-budget comparison

The main run timed the complete optimizer under its convergence criterion.
This follow-up measures the smaller BP cost needed to approach the same quality.
Use four new seeds (67103, 70289, 73961, 79193), only the 1,024-repetition,
two-hidden-bias setting, and a single standard starting point (-0.38,0.38).
Save the parameter trace at each accepted iteration of one L-BFGS run. Evaluate
fixed budgets of 5, 10, 20, 40, and 80 accepted iterations. At a converged
endpoint, reuse the terminal fit for any longer budget. Use a fresh independent
validation set of 256 continuous keys with 128 trials/key per seed. Among the
fixed budgets, select the earliest whose validation NLL is within 0.001 of the
fully converged reference on validation. Score its held-out test once. Report
times for all budgets, validation selection cost separately, and direct fits on
the same new cohorts. Counting the stored reference target as a common evaluator
gives the iterative method a favorable fitting-cost comparison. Differentiation
must traverse both hidden biases and all eight output coefficients.
