# Linear-work renewal scan and complete sequence adjoint

## Model and scope

The pinned event stem uses the input-conditioned triangular recurrence

\[
s_t=A_ts_{t-1}+r_t,\quad
A_t=\begin{pmatrix}d^b_t&g_t\\0&d^a_t\end{pmatrix},\quad s_t=(b_t,a_t)^T.
\]

The five coefficients may depend on the current input, earlier layers and
learned matrices. They must be independent of this same layer's previous state.
This existing renewal specialization does not cover a generally nonlinear
recurrence or the three-state moving implicit solver.

## Proposition 1: exact-real evaluation and work

Compose adjacent maps in temporal order and recursively scan the paired maps.
The odd-indexed prefixes are the pair prefixes. Every even-indexed prefix after
the first is its own map composed with the preceding pair prefix. Interleave
the results, retaining an unpaired final map when necessary.

Associativity of affine composition and induction prove that each result is
the original temporal prefix. Counting tuple compositions per batch/coordinate,

\[
C(1)=0,\qquad C(n)=n-1+C(\lfloor n/2\rfloor)<2n.
\]

There are O(log n) parallel stages and O(n) tensor elements across recursion
levels, including interleaving copies. This applies the classical work-efficient
prefix algorithm; it is not a new associative-scan principle. The existing
portable scan performs sum_k(n-2^k) tuple compositions and O(n log n) element
work. Kernel launches, allocator traffic and device utilization remain separate
finite-size costs and may reverse timing comparisons.

## Proposition 2: complete first derivative

For direct downstream state derivatives v_t, the total adjoint is

\[
\lambda_t=v_t+A_{t+1}^{T}\lambda_{t+1},\quad
\lambda_{T-1}=v_{T-1}.
\]

Reverse time and swap the b/a coordinates. The transposed matrix is then upper
triangular, with diagonal (d^a,d^b) and off-diagonal g. Shift the coefficients
one interval, using a zero matrix at the first reversed interval. The same
prefix algorithm computes all adjoints, including every future loss. The
independent coefficient derivatives are

\[
\partial_{d^b_t}L=\lambda^b_tb_{t-1},\quad
\partial_{g_t}L=\lambda^b_ta_{t-1},\quad \partial_{r^b_t}L=\lambda^b_t,
\]
\[
\partial_{d^a_t}L=\lambda^a_ta_{t-1},\quad \partial_{r^a_t}L=\lambda^a_t,
\quad \nabla_{s_{-1}}L=A_0^T\lambda_0.
\]

The chain rule through coefficient preparation supplies input and parameter
gradients. This is reverse-mode BP/BPTT implemented through affine composition,
not a BP-free weight editor. The custom operator supports first derivatives
only. It saves three coefficient tensors, two output state tensors and the two
initial states. Channel preparation, dense layers, outputs and optimizer states
still consume memory; there is no whole-model constant-memory result.

## Finite precision and evidence

Reassociation changes rounding. The frozen protocol checks all states, all
seven independent coefficient/initial-state gradients, physical-channel and
full multi-layer gradients, non-power-of-two lengths, noncontiguous inputs and
streamed continuation. Directional finite differences provide a check that
does not reuse either backward implementation.

The new scan is a distinct execution profile. Existing checkpoint/state
identities and frozen reports are not rebound to it. Every failure and timing
sample is retained. Structural work savings alone do not establish training
speed, semantic quality, autonomous spiking or a full HIA implementation.

## Sources

- Blelloch, *Prefix Sums and Their Applications*, CMU-CS-90-190 (1990):
  https://www.cs.cmu.edu/afs/cs.cmu.edu/project/scandal/public/papers/CMU-CS-90-190.html
- NVIDIA, *GPU Gems 3*, Chapter 39:
  https://developer.nvidia.com/gpugems/gpugems3/part-vi-gpu-computing/chapter-39-parallel-prefix-sum-scan-cuda
- Repository `tools/hcsn/direct_stem_20261227/upstream/model.py`, fixed revision
  `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`.
