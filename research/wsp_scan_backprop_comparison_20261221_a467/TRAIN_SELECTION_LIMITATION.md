# Pre-readout observation about the fixed training-CE selector

Recorded during execution, before any candidate final test score was read: the original checkpoint's cross-entropy on the exact65 official experience rows is already `5.234509714568958e-09`. The original NumPy experience predictions match the archived file exactly, and the rebuilt Torch logits pass the upstream CPU parity bound.

Consequently this fitting problem provides extremely little residual supervised signal. The frozen training-CE selector may retain the base or prefer one of several equally saturated fits. This does not establish that a better dev-selected or more broadly supervised training method cannot improve composition. The experiment remains a true backpropagation control with the official support families and grid, but its selector is explicitly different from the upstream dev-oracle selector.

No hyperparameter, family, objective, selector or final test set is changed in response. All32 planned artifacts and losses are retained if the bounded job completes. The published WSP program's grammar knowledge, model-probed auxiliary inputs and historical test-input intersections remain separate information-budget advantages, not hidden assumptions of an equal-information comparison.
