# Task-supervised first-layer directions, native recurrent cell, second direct readout

Freeze before fitting or evaluating these new representations. Earlier models
have published results on this research test panel. The 1,000-photo development
fold will remain unused. No tuning on the 1,000-photo test fold.

Input carrier and panel digests, eight-frame decoding, paired train IDs, held
photo IDs, gallery order, loss, temperature and scoring follow linear_cca.py.
Use all 6,000 training photos and 30,000 matched descriptions in each nonimage
modality. In stage one, fit the 16-dimensional regularized multiset CCA using
the full ordered input of each view. These directions and offsets are learned
from true matched training triples. They are the hidden input weights shared
by the four downstream arms. Reshape each learned projection into eight blocks.
Their individual centered contributions, when summed, give exactly the same
16-dimensional raw canonical projection. This residual signal is a common
skip for every recurrent arm. Per seed 1543,1559,1571, rotate all views by the
same deterministic Haar orthogonal matrix from Gaussian QR with positive
diagonal convention. This tests basis sensitivity. The rotations preserve
the underlying linear representation. They do not define independent datasets.

For each canonical coordinate in a view, normalize the rotated per-frame
contribution by its root mean square over training examples and the eight
frames. Feed tanh of this scaled frame contribution into the prespecified
16-unit recurrent native, dormant and smooth cells with the identical update
law and cache from ../flickr-direct-cell. For all three arms the second stage
sees the 16-column canonical skip and the 128 chronological recurrent outputs.
Also fit a control with only the skip and its own second 16-d CCA. Do not modify
the recurrence or price scale based on outcomes. The recurrent feature packet
and the skip are stored/used as float32, and the final regularized CCA fits in
float64. Save all train-only preprocessing, stage-one hidden weights, basis
rotations, and second-stage output weights before evaluating any new holdout.

For every seed and arm, archive complete held pre-readout features f and
normalized final embeddings z, full per-photo scores, exact hashes and fit/
score times. Score the same six retrieval directions, including all five valid
captions per picture. Estimate native minus dormant, native minus smooth and
native minus skip-only with 20,000 paired photo-bootstrap draws, conditional on
the same three basis choices with marginal 95% intervals. Compare with previously
archived full raw CCA, frozen input projections, and the original trained BP
endpoint. Any comparisons to previously frozen raw CCA or BP must distinguish
full endpoint quality from the cost of the present fit. The first layer uses
paired multimodal training targets and finite-dimensional covariance; the
nonlinear recurrent dynamics and native Table I parameters remain frozen.
