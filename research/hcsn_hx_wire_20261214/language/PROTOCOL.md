# Causal character modelling

The script is pinned by the SHA-256 of the output of `python3 pack.py` (LF), `691054f902e624365314b56ea8e14dd8a7b0c7d60e5b2ee019afef4b1730b07a`. Input is the [Tiny Shakespeare file](https://github.com/karpathy/char-rnn/tree/master/data/tinyshakespeare), downloaded and hashed on the worker. No corpus text is stored here.

Each seed gets the same sequence of training windows across six models. Each window contains 129 consecutive characters, yielding 128 predictions, starting from rest. Train, validation and test are contiguous disjoint 90/5/5 percent segments. No prediction spans a partition boundary. Vocabulary is the sorted training alphabet. The two held-out partitions score consecutive 128-target blocks with shared endpoints and no recurrent carry between blocks. Ignore each final incomplete block. No generation samples enter selection. The last validation minimum is not preferred in a tie.

All models have 128-dimensional token and learned positional embeddings, two pre-normalized residual blocks, a pointwise GELU network of inner width 256 per block and an untied readout. The test is causal next-character prediction with teacher forcing. Residual connections carry the common input representation. Only temporal mixing varies. This test does not require an entire network to communicate solely by boundaries.

| Tag | Temporal mix |
|---|---|
| hx | Two HX layers transmitting the log boundary |
| leak | Same code and dynamics with the two financial forces held at rest |
| front | HX with a fixed two-lag causal filter on each outgoing message |
| front_leak | Same filter and constant forces |
| attn | Two causal self-attention blocks with 3 heads of width 32 |
| hybrid | One filtered HX then one attention block |

All mixers have exactly $3D^2$ learned parameters. The filter is fixed analytically. Writing $s_t=x_t-.32$, $g_t=.8(C-C_0)+R-a$ at the start of step $t$ gives
$$
s_t=.62s_{t-1}+.171v_t-.38g_t,\quad m_t=.35m_{t-1}+2.6s_t.
$$
Eliminating $s$ shows
$$
\frac{m_t-.97m_{t-1}+.217m_{t-2}}{.4446}=v_t-g_t/.45.
$$
Here $v$ is the tanh of the input plus boundary feedback. The filter removes the two constant lags seen by the residual stream. It leaves the recurrent projection of past boundaries and, for HX, the nonlinear forces intact. Compare hx to leak and front to front_leak separately. If filtered leakage suffices, the benefit of the filter cannot be attributed to credit risk.

Minimize validation bits per character over five epochs. Evaluate the saved state once on test, along with a future-token perturbation check. FP32, global gradient clipping at 1, AdamW, 32-step warmup with a cosine factor, batches of 64, 122 batches per epoch, seeds 13, 41, 97. Times include initialization, sampling, optimization and validation, after role-specific warmups. Exclude download, compilation and test. Peak increments use CUDA allocated memory and include evaluation. Report the unweighted mean across seeds, and separately pair 15 contiguous groups of test blocks. Seed and chunk uncertainty address different sources of variation. This is one short literary corpus. A count estimator and a full-width attention sensitivity test are separate follow-ups.
