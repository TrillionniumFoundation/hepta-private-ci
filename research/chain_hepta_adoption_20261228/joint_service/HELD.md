# Matched actor update and held synthetic evaluation

Bind the portfolio sources to hepta-private-ci b46b15eb8009597e4dda0f06fd6603537869bed5.
Run this script with that tree on PYTHONPATH. The experiment uses only synthetic
signals. The published training regime gives two model seeds, 15 inputs, 25
updates at 0.05, risk parameter 1 and service price 0.07. For each initialization,
repeat all updates, all except the actor, and the actor alone. The frozen actor
still consumes a changing state. This condition freezes its parameters only.
The other condition updates two tensors while retaining the remaining 27.
Retain all measured training costs and the initial and final held per-row costs.

Keep the same projection, generate 300 new latent vectors at fixed seed 285297
and cycle all 15 nonempty masks twenty times. Compare final held root cost,
per-mask cost changes and mean service. Require the all-update training
trajectories to agree with the prior two reference runs to absolute tolerance
1e-9 before comparing arms. Report actor benefit only if the final all-update
held objective is lower than freezing its parameters for both seeds. A favorable
result provides no natural data, independent deployment or production evidence.
