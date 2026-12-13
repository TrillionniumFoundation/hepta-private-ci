# PenDigits ordered trajectory baselines

## Fixed design, 2026-12-10

This is a historical, exploratory regression comparison. The original public split was used by previous studies. It cannot be interpreted as blind. No hyperparameter search, early stopping, held-out model choice or removal of seeds. The four raw files have the same SHA-256 as in the prior label study. The runner checks them before training. Each inputs.bin has a 12-byte header and uint8 coordinates in row-major order.

| Raw path | SHA-256 |
|---|---|
|training/inputs.bin|d4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8|
|training/labels.u8|05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7|
|public_test/inputs.bin|6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81|
|public_test/labels.u8|d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1|

[PenDigits](https://doi.org/10.24432/C5MG6K), E. Alpaydin and F. Alimoglu, UCI 1996, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Input is the project export. Within the 7,494 training-file rows, indices 0,5,10,... are validation. All remaining 5,995 rows are the fit subset, ordered as in the file. Public regression uses 3,498 rows. Input is 8 ordered coordinate pairs x/50−1, float64. No additional features. All readouts use the full observed sequence. This is sequence classification and includes access to future points within the input trajectory.

## Four trainable models

| Model | Structure | Trainable scalars |
|---|---|---:|
|Transformer|2→16 linear embedding, learned absolute positions, one pre-layernorm block with two full attention heads of width 8 and a 16→32→16 SiLU network, final layernorm and flattened linear classifier|3,642|
|LIF|32 recurrent neurons with subtractive reset, hard threshold 1, leak .8, all spike outputs at all eight times form the linear head input|3,690|
|GRU|23 units with update, reset and candidate, one bias per gate, flattened states to linear head|3,644|
|MLP|16→136 tanh→10 using flattened trajectory|3,682|

The LIF recurrent uses s_t=1[m_t≥1] and m_t=.8(m_{t−1}−s_{t−1})+x_t W+s_{t−1}R+b. Backpropagate the reset and learned recurrent synapses with the same surrogate ds/dm=1/(1+π²(m−1)²). No smooth path around the output spike. The preactivations and spikes at t=0 are zero. Layer normalization uses population variance and epsilon 1e−5. GRU retains previous state with weight z and candidate with 1−z. Use the exact seeded initializations in models.py. No sample augmentation.

## Training and timing

- NumPy/SciPy float64. Pin to CPU 6 if available and use a single BLAS thread. Record measured thread count and processor information. The host may be shared.
- Seeds 123,456,789. Independent data-order and parameter generators per model, each NumPy default_rng(seed). Each epoch uses permutation(5995), contiguous batches of 128 including the final 107. Match the batch stream across architectures and compare its digest after 32 epochs. Rotate order by seed with Transformer, LIF, GRU, MLP as the starting order.
- Mean categorical cross-entropy, all weights and biases trainable, global gradient 2-norm capped at 1. Adam β=(.9,.999), epsilon=1e−8 after the square root, bias correction, constant step .003, no weight decay. No model-specific learning-rate tuning. Check finite loss and gradient norms.
- Prespecified checkpoints are the final update of epoch 32 (1,504 updates) and the last fully completed update within 1.000 seconds of cumulative timed training. Train until both criteria have been passed. If the budget finishes before 32 epochs, continue with the actual updated parameters. If 32 epochs finish first, keep the same permutation stream and optimizer. Preserve the previous parameters of the first update to cross the budget. A fresh parameter array is produced by each optimizer step. Record both adjacent timings. Evaluate all models by validation, public and fit scores from the two checkpoints. Only validation is scored during the epoch grid. The public file is evaluated after all training. The original project used the public set previously.
- Four warm-up updates on a fixed batch outside the timed session with disposable parameters. Each timed update includes minibatch indexing, forward, loss, backward and optimizer. Excludes allocation of initial arrays and state, permutation, validation, checkpoint persistence, final evaluation and graph checks. Record cumulative wall and process CPU times, session times including validation, per-epoch train loss over batches and validation loss/accuracy. Differences in array kernels, Python overhead, gradient scale, memory bandwidth and selected model widths limit interpretation. A budget applies only to this host and implementation.
- Keep logits in original row order, parameters, per-update timing and learning curves. Compute top-1 counts, macro F1 and mean categorical cross-entropy. Report all seeds plus mean and population standard deviation. No selected best seed. Record LIF firing fractions. Include counterfactual public accuracy when all eight points are presented in reverse order. This probe changes the input distribution and does not establish temporal causality.

## Independently checked conditions

Before the first fit, hash this protocol and implementation. Require each parameter block of each backward operator to agree with two centered directional finite differences to absolute error below 2e−7 on a deterministic synthetic batch. For LIF, compare with the local smooth extension that fixes the actual hard forward value at the anchor and has the chosen derivative. Never interpret that check as a derivative of the hard threshold. Check training split sizes, parameter counts, output finiteness, matching update roster, wall bracket, logged metrics and archived forward predictions. A separately implemented replay uses independent forward equations for the four trained architectures. Both budgets must retain a complete reproducible record. Any preflight or numerical failures remain separate from subsequent corrected results.
