# Managed CPU reproduction of the complete population operator

The first Colab mathematical run has already completed and its returned artifact has been independently verified. This second workload checks the newer implementation on the same managed CPU execution path. It is not a new downstream-quality experiment.

Use the exact `run_population_replay.py` source identified by `PREPARATION.json`. It contains a hash-verified archive of 22 files and no external data or network calls. All scientific code, the 30-update synthetic training protocol and the trajectory-compiler input match the current public source. The embedded population README and its matching manifest are earlier documentation versions; the public README adds the important distinction between the numerical controller input `dt*J_old` and the conservative emitted mass `E`, and the public manifest changes only that README identity. The archive and source have not been changed to conceal this documentation history.

Run these six existing programs without altering parameters or gates:

1. Complete population conservation, positivity, ALE, reset, delay and multistep derivative verification.
2. The already frozen two-cell, 30-update synthetic BP demonstration.
3. The general full-renewal discrete frequency-response check.
4. Both regenerative branches, including the near-resonant frequency and the retained coarse-grid error.
5. The finer rank-one frequency solver, complete age reconstruction and full-JVP residual verification.
6. The exploratory one-shot algebraic controller compiler and complete trajectory replay.

The CPU task ceiling is 600 seconds and the result artifact is `population_replay_results.zip`. Record actual dependency versions, every exit code, program result gate and elapsed time. Require all six to pass, retrieve the original artifact through the managed interface, and verify its full hash before reporting cloud reproduction success.

The synthetic BP result and the exact compiler result retain their original scope: full target trajectories are provided, and the experiment is not audio classification or a general replacement for BP. The refined response remains a consistency check of the numerical linearization, not a nonlinear global-stability proof. A cloud rerun is an independent execution-platform check; it must not be counted as a fresh independent training seed or as new statistical evidence.
