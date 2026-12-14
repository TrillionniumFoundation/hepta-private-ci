# Frozen root factor probes

Protocol ID: `frozen-root-factor-probe-v1`. This is a prospective synthetic representation diagnostic, separate from the completed decoder-affine repair and controller experiments. The source and this protocol must be frozen before the first scientific execution. No result in an older experiment is overwritten.

## Question and comparison

Can the original frozen 12-dimensional root state support recovery of the three semantic factors a, b, c? Compare linear and small nonlinear readouts on this state with readouts trained directly on the same 208 noisy input coordinates. A raw-input control is necessary: a failed latent probe alone cannot separate an optimizer/training-budget failure from representation limitations.

There are six distinct frozen base encoders: seeds 11, 23, 37 crossed with hepta and ordinary. Their pretrained weights are bound by the original and residual result/manifests and all checkpoint hashes. Both residual adapter arms, latest and initial_only, are loaded. On every new request, both initial states are actually evaluated, all four root modality states are checked elementwise equal, and the two arms' root states and original decoded outputs are checked elementwise equal. The experiment then retains one z12 per base encoder. The duplicate verification is charged as actual preprocessing work; it does not create twelve independent encoders.

For every latent encoder, train a linear probe and a two-layer ReLU probe under three probe seeds. The raw-input control uses the same two architectures and three probe seeds once, shared as a comparison across base encoders. This is 6×2×3 + 1×2×3 = **42** probes.

Linear: D→12, with bias. MLP: D→32→12, with biases and ReLU. D=12 for z and 208 for raw input. Reshape the 12 logits into three independent four-class distributions. Train the mean of the three factor cross-entropies. Predict a, b, c by three independent argmax operations; combine the factor ID as 16a+4b+c. No 60-class support mask is applied. No OOD support prior, OOD-only class prior, analytic posterior, target label, or analytic renderer is fed into a probe.

## New data, preprocessing, initialization and shuffling

Use the unchanged frozen generator's data law:

| Split | Requests | Seed | Support |
|---|---:|---:|---|
| train | 4096 | 980101 | 60 combinations excluding a=b=3 |
| select | 1024 | 980202 | the same 60 combinations |
| IID test | 1024 | 980303 | the same 60 combinations |
| OOD | 1024 | 980404 | the four excluded a=b=3 combinations |

All probes see the same raw examples and labels. Labels for a,b,c are obtained from the training target factors, not from a model prediction. Each input coordinate is standardized using that feature group's training mean and population variance only. Use float64 CPU moments, standard deviation max(sqrt(variance), 1e-5), and store float32 standardized model inputs plus float64 moments. Selection and heldout examples reuse these training moments unchanged. Normalization is explicit pointwise compute; it is not treated as free or folded silently into the network.

Probe initialization seeds are **981011, 981023, 981037**. Linear-layer index j starts at zero and uses `init_seed + 1000*j` when calling that layer's ordinary PyTorch reset_parameters. This aligns the common-shaped second MLP layer across feature groups. The per-epoch permutation is `np.random.default_rng(init_seed + 100000 + epoch).permutation(4096)`, epoch 1 through 20. Thus a given probe seed has identical request order across raw/z features and both architectures. These mappings are fixed in advance.

Train every probe for 20 complete epochs, batch size 256, with AdamW: learning rate .003, weight decay 1e-4, betas(.9,.999), eps1e-8, foreach=False, no scheduler and no gradient clipping. There are 320 update steps per probe. No hyperparameter grid, test-driven retry, or adaptive extension is allowed. Inputs and all original encoder/refiner weights are detached and frozen. Only the specified factor probe parameters receive gradients.

Candidate checkpoints are epochs **0, 5, 10, 15, 20**. Complete training of all 42 probes before evaluating their select candidates. Choose the smallest mean three-factor CE on select; exact ties choose the earlier epoch. Complete all 42 selections and persist their candidate scores/logits and chosen epoch before generating either heldout split. The heldout data and labels are used only for final assessment. Every architecture and probe seed is reported; no heldout-based selection between linear and MLP is made.

## Measurements and causal limits

Primary measurements are each factor's accuracy, joint a/b/c correctness, and mean factor CE. Store all logits, predicted factor IDs, factor correctness, and per-request losses. Report each base seed, mode, architecture and probe seed. Main latent-versus-raw and MLP-versus-linear summaries pair the **three base seeds** and average the predeclared probe-seed replicates within each base/mode first. Forty-two fitted readouts are not forty-two independent pretrained encoders, and the shared request set is not multiplied by the model count.

On the same select/test/OOD requests, retain and score the original frozen STOP heads. Their decoded 64-template factor IDs, per-modality accuracy, joint correctness/agreement, original losses and original utility provide a strictly paired baseline. Both adapter arms have identical root outputs and must not be counted twice. Do not compare an unmatched old test split as if it were paired.

For an optional explanatory rendering metric, map a probe's chosen factor to the known analytic synthetic templates. Text logits are log(.9×onehot+.1/8); the other modalities are the known clean prototypes. Then compute the original utility and loss definitions. This renderer is privileged structural knowledge of the synthetic task. Shared-factor agreement is imposed by the interface; neither it nor the emitted synthetic media demonstrates learned multimodal alignment, general-purpose generation, or learned OOD rendering. Factor correctness is reported separately and remains the primary representation measurement.

A nonlinear probe outperforming a linear probe supports a readout-function-class limitation. Successful raw controls with weak z probes identify a visible limitation of the fixed representation and the tested probe families/budgets. Failure of these finite probes **does not prove that z contains no information** or that every nonlinear decoder fails. A factor probe outperforming the original STOP heads supports a task/readout mismatch, but this diagnostic changes both the readout family and objective; it does not isolate one as the sole cause. It does not solve global NDU training or dynamic portfolio control.

## Compute and exact dense accounting

Use the frozen original `Generator.initial` graph without a lazy-decoder change. A root evaluation is 10368 Linear MAC and 18 Linear forward calls per request/batch. Both adapter-arm initializations are executed for verification, so extraction and verification cost **2×6×7168×10368 = 891813888** actual Linear MAC and **864** calls over four full split batches. The retained representations still correspond to only six encoders. This explicit duplicate verification adds 445906944 MAC to the preliminary single-arm design; no claim of free equivalence checking is made.

A probe sees 81920 training examples including epochs. The first-layer input is detached. In a linear probe, weight-gradient dense work equals its forward MAC and no input gradient is required. In an MLP, the second layer requires both input and weight gradients. Per-example dense training work, including forward, is:

| Feature and probe | Forward MAC | Forward plus backward MAC | Parameters |
|---|---:|---:|---:|
| z linear | 144 | 288 | 156 |
| z MLP | 768 | 1920 | 812 |
| raw linear | 2496 | 4992 | 2508 |
| raw MLP | 7040 | 14464 | 7084 |

Across 42 probes, complete training costs **8037335040** dense MAC, comprising **3688366080** forward and **4348968960** backward MAC. All five select checkpoints and two heldout evaluations cost **322732032** probe forward MAC. Including both-arm feature verification, total expected dense work is **9251880960** MAC. Training forward hooks: 20160; select/heldout probe hooks: 441; extraction hooks: 864; all forward hooks: 21465.

Use the frozen Meter's actual Linear forward hooks and its input/weight requires_grad flags for the dense training ledger; every counted training forward is followed by exactly one backward and optimizer update, and all trained gradients must exist and be finite. Store forward, total training, derived backward, and call counts separately. These are dense-contraction counts, not hardware throughput or an unconditional count of all floating-point instructions.

Standardization, ReLU and its derivative, CE/log-softmax, biases, AdamW state updates, template rendering/semantic decoding, copies, serialization and memory are separately identified. Their work is included in the measured preprocessing, training, classifier-metric and rendered-metric phases; individual primitives are not claimed to be kernel-timed. There are 14784000 parameter-update entries over the experiment, plus the optimizer's elementwise operations; this is not a claim that every update has one hardware instruction. Inputs, sample counts and optimization steps are matched between architectures; MAC is not matched and the differences are disclosed.

## Evidence, execution and failure

Bind base source SHA256 9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804 and residual source ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e. Bind the unchanged original/residual result and manifest hashes and all six base/twelve adapter checkpoints. Preserve complete input/target data, 64-template dictionary, root features and paired original STOP outputs, standardization moments, all five checkpoint weights, final optimizer states, training order hashes and loss traces, every select score/logit, selected epochs, all heldout logits/semantic metrics and per-request paired evidence. Preserve original model hashes before and after. Every numerical artifact has SHA256 and byte size in the final manifest.

CUDA is required. Record device, torch/NumPy versions, TF32 flags, deterministic-algorithm status, thread count, source/protocol hashes and request ID. Set CUBLAS_WORKSPACE_CONFIG=:4096:8 before importing torch, torch threads=1, deterministic algorithms=True, matmul and cuDNN TF32=False. No AMP. The cooperative scientific source limit is **480 seconds**; setup and transport are separate. Check the bound between batches and phases. A timeout, numerical failure, binding failure or incomplete coverage preserves partial artifacts and a failure receipt. A completed subset is never reported as all-42 success or used for a positive overall conclusion. Do not reduce data, epochs, seeds, or variants after seeing partial results.

An independent replay should verify dataset identities, normalization, all checkpoint and selected-probe affine/ReLU logits, CE/argmax/selection, raw paired metrics, unchanged encoder bindings, and exact dense ledgers. It must retain native-float32 versus float64 disagreements and state whether root encoder forwards and the full optimizer trajectory were independently regenerated. Numerical replay is not a universal floating-point proof.
