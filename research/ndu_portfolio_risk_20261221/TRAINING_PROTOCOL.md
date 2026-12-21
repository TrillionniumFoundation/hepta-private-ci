# Risk-training bridge qualification, fixed before execution

- Mechanism: retained JointLowCost initial generator/controller from `1103_joint`, not a new backbone, large model or four-modal model.
- Use the first 512 rows of the original 1078-row training file, in original identity order. No development or test targets enter this pilot.
- All nine fits start with exactly the same retained parameters. Seeds 4103, 5207, 6301 vary batch/trajectory RNG, not initialization or independent datasets.
- Paired arms: full-law affine utility; full-law conditional entropic utility with gamma=5; gamma=5 selected-OCE with four independent draws and a leave-one-out score baseline.
- 60 Adam updates per fit, batch32, generator learning rate1e-4, actor3e-4, independent critic1e-3. No validation selection, early stopping, clipping or tuning.
- Critic consumes observed128-dimensional input only. It is independent of the generator encoder and bounded to [-0.07248,1]. Targets occur only in terminal reward, never in the deployed actor or critic input.
- The selected-OCE pilot still enumerates the full graph to draw paths. This isolates estimator/optimization behavior and does NOT qualify sparse execution, compute savings, or an advantage over BP. All three arms use BP.
- Score before/after on the same512 training inputs under stochastic and greedy actors, gamma0 and gamma5; report every fit, adverse tradeoffs, critic gap, steps and parameter identities.
- First attempt uses available HeptaRuntime Colab; allocation/readiness is not execution. Preserve failure and unknown states under their original request identity; no blind retry or account rotation.
- Export all9 generator/actor checkpoints,3 critic checkpoints, update journal and final result. A complete run requires9fits and540 updates; a partial run is reported as partial.
